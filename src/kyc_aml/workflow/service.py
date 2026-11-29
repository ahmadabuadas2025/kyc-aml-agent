"""Case service: start, read, and decide cases. Used by the API and the UI."""
from functools import lru_cache
from typing import Any, Literal

from langgraph.types import Command
from pydantic import BaseModel
from sqlalchemy import select

from kyc_aml.agents.tool_agent import investigate
from kyc_aml.config import settings
from kyc_aml.governance import audit
from kyc_aml.llm import get_triager
from kyc_aml.rag.answer import get_answerer
from kyc_aml.rag.store import get_store
from kyc_aml.store.db import AlertRow, get_session
from kyc_aml.tools.kyc_tools import KycTools
from kyc_aml.tracing import langgraph_callbacks
from kyc_aml.workflow.graph import Deps, build_graph, make_checkpointer
from kyc_aml.workflow.report import get_report_writer


class Decision(BaseModel):
    action: Literal["approve", "reject", "request_changes"]
    officer: str = ""  # filled from the logged-in user by the API
    comment: str = ""


class CaseService:
    def __init__(self, deps: Deps, checkpointer, audit_session=None, tenant_id: str = "demo-bank"):
        self.tenant_id = tenant_id
        self.graph = build_graph(deps).compile(checkpointer=checkpointer)
        self.audit_session = audit_session  # callable -> Session, or None to skip auditing

    def _audit(self, user, action: str, case_id: str, details: dict) -> None:
        if self.audit_session and user is not None:
            with self.audit_session() as s:
                audit.log(s, actor=user.name, role=user.role, action=action, resource=case_id,
                          tenant_id=self.tenant_id, details=details)

    def _cfg(self, case_id: str) -> dict:
        # one LangGraph thread per (tenant, case): two tenants can never share a checkpoint.
        # Langfuse callback traces every node (if enabled).
        thread = f"{self.tenant_id}/{case_id}"
        return {"configurable": {"thread_id": thread}, "callbacks": langgraph_callbacks(),
                "metadata": {"langfuse_session_id": thread, "tenant_id": self.tenant_id}}

    def start(self, alert: dict[str, Any], user=None) -> dict[str, Any]:
        case_id = f"CASE-{alert['alert_id']}"
        if self.graph.get_state(self._cfg(case_id)).values:
            return self.get(case_id)  # idempotent: one case per alert
        started_by = user.name if user else "system"
        self.graph.invoke({"case_id": case_id, "alert": alert, "events": [],
                           "started_by": started_by}, self._cfg(case_id))
        case = self.get(case_id)
        self._audit(user, "case.start", case_id, {
            "alert_id": alert["alert_id"], "recommendation": case.get("report", {}).get("recommendation"),
            "prompt_versions": sorted({e["prompt_version"] for e in case["events"] if e["prompt_version"]}),
            "model": settings.llm_model if not settings.use_fake_llm else "offline"})
        return case

    def get(self, case_id: str) -> dict[str, Any]:
        snap = self.graph.get_state(self._cfg(case_id))
        if not snap.values:
            raise KeyError(case_id)
        return {**snap.values, "next": list(snap.next)}

    def decide(self, case_id: str, decision: Decision, user=None) -> dict[str, Any]:
        state = self.get(case_id)
        if "human_review" not in state["next"]:
            raise ValueError(f"case {case_id} is not awaiting review")
        if user is not None:
            if user.name == state.get("started_by"):
                raise PermissionError("four-eyes rule: you cannot decide a case you started")
            decision = decision.model_copy(update={"officer": user.name})
        self.graph.invoke(Command(resume=decision.model_dump()), self._cfg(case_id))
        case = self.get(case_id)
        self._audit(user, f"case.decision.{decision.action}", case_id,
                    {"comment": decision.comment, "resulting_status": case.get("status")})
        return case

    def list_cases(self, alert_ids: list[str]) -> list[dict[str, Any]]:
        out = []
        for aid in alert_ids:
            snap = self.graph.get_state(self._cfg(f"CASE-{aid}"))
            if snap.values:
                v = snap.values
                out.append({"case_id": v["case_id"], "alert_id": aid, "status": v.get("status"),
                            "risk": (v.get("triage") or {}).get("risk_level"),
                            "recommendation": (v.get("report") or {}).get("recommendation"),
                            "started_by": v.get("started_by"),
                            "account_id": v["alert"]["account_id"], "next": list(snap.next)})
        return out

    def mermaid(self) -> str:
        return self.graph.get_graph().draw_mermaid()


def default_deps(tenant_id: str = "demo-bank", crew=None) -> Deps:
    store = get_store()
    return Deps(tools=KycTools(get_session, store, tenant_id), store=store, triager=get_triager(),
                answerer=get_answerer(), report_writer=get_report_writer(),
                investigator=investigate, crew=crew)


@lru_cache
def _checkpointer():
    return make_checkpointer(settings.checkpoint_url)  # one shared store, threads keyed by tenant


@lru_cache
def get_case_service(tenant_id: str = "demo-bank") -> CaseService:
    """One CaseService per tenant (cached). Tools inside it only ever see that tenant's rows."""
    crew = None
    if settings.use_crew:
        from kyc_aml.agents.crew import run_crew
        crew = run_crew
    return CaseService(default_deps(tenant_id, crew), _checkpointer(),
                       audit_session=get_session, tenant_id=tenant_id)


def list_alerts(tenant_id: str = "demo-bank") -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.scalars(select(AlertRow).where(AlertRow.tenant_id == tenant_id))
        return [{c.name: getattr(r, c.name) for c in AlertRow.__table__.columns} for r in rows]
