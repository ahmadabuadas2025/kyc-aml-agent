"""Case service: start, read, and decide cases. Used by the API and the UI."""
from functools import lru_cache
from typing import Any, Literal

from langgraph.types import Command
from pydantic import BaseModel
from sqlalchemy import select

from kyc_aml.agents.tool_agent import investigate
from kyc_aml.config import settings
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
    officer: str
    comment: str = ""


class CaseService:
    def __init__(self, deps: Deps, checkpointer):
        self.graph = build_graph(deps).compile(checkpointer=checkpointer)

    @staticmethod
    def _cfg(case_id: str) -> dict:
        # one LangGraph thread per case; Langfuse callback traces every node (if enabled)
        return {"configurable": {"thread_id": case_id}, "callbacks": langgraph_callbacks(),
                "metadata": {"langfuse_session_id": case_id}}

    def start(self, alert: dict[str, Any]) -> dict[str, Any]:
        case_id = f"CASE-{alert['alert_id']}"
        if self.graph.get_state(self._cfg(case_id)).values:
            return self.get(case_id)  # idempotent: one case per alert
        self.graph.invoke({"case_id": case_id, "alert": alert, "events": []}, self._cfg(case_id))
        return self.get(case_id)

    def get(self, case_id: str) -> dict[str, Any]:
        snap = self.graph.get_state(self._cfg(case_id))
        if not snap.values:
            raise KeyError(case_id)
        return {**snap.values, "next": list(snap.next)}

    def decide(self, case_id: str, decision: Decision) -> dict[str, Any]:
        state = self.get(case_id)
        if "human_review" not in state["next"]:
            raise ValueError(f"case {case_id} is not awaiting review")
        self.graph.invoke(Command(resume=decision.model_dump()), self._cfg(case_id))
        return self.get(case_id)

    def mermaid(self) -> str:
        return self.graph.get_graph().draw_mermaid()


def default_deps(crew=None) -> Deps:
    store = get_store()
    return Deps(tools=KycTools(get_session, store), store=store, triager=get_triager(),
                answerer=get_answerer(), report_writer=get_report_writer(),
                investigator=investigate, crew=crew)


@lru_cache
def get_case_service() -> CaseService:
    crew = None
    if settings.use_crew:
        from kyc_aml.agents.crew import run_crew
        crew = run_crew
    return CaseService(default_deps(crew), make_checkpointer(settings.checkpoint_url))


def list_alerts(tenant_id: str = "demo-bank") -> list[dict[str, Any]]:
    with get_session() as s:
        rows = s.scalars(select(AlertRow).where(AlertRow.tenant_id == tenant_id))
        return [{c.name: getattr(r, c.name) for c in AlertRow.__table__.columns} for r in rows]
