"""FastAPI entry point. Every endpoint except /health needs an X-API-Key (RBAC, Stage 8)."""
import json
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from kyc_aml import __version__
from kyc_aml.config import settings
from kyc_aml.governance import audit
from kyc_aml.governance.prompts import registry
from kyc_aml.governance.rbac import User, current_user, require
from kyc_aml.guardrails.injection import check_text
from kyc_aml.llm import PROMPT_VERSION, Triager, get_triager
from kyc_aml.rag.answer import Answerer, PolicyAnswer, ask_policy, get_answerer
from kyc_aml.rag.store import Hit, PolicyStore, get_store
from kyc_aml.schemas import TransactionIn, TriageResult
from kyc_aml.store.db import get_session
from kyc_aml.tenancy.config import load_tenants
from kyc_aml.workflow.service import CaseService, Decision, get_case_service, list_alerts

app = FastAPI(title="KYC/AML Agent", version=__version__)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","),
                   allow_methods=["*"], allow_headers=["*"])


def perm(p: str):
    return Annotated[User, Depends(require(p))]


# ---- Stage 11: multi-tenancy. Every data endpoint is scoped to ONE tenant. ----
def current_tenant(user: Annotated[User, Depends(current_user)],
                   x_tenant_id: Annotated[str, Header()] = "demo-bank") -> str:
    """Tenant comes from the X-Tenant-Id header; the user must be a member of it."""
    if x_tenant_id not in load_tenants():
        raise HTTPException(404, f"unknown tenant {x_tenant_id!r}")
    if not user.in_tenant(x_tenant_id):
        raise HTTPException(403, f"{user.name} has no access to tenant {x_tenant_id!r}")
    return x_tenant_id


Tenant = Annotated[str, Depends(current_tenant)]


@app.get("/tenants")
def tenants(user: Annotated[User, Depends(current_user)]) -> list[dict]:
    """Tenants the logged-in user can switch to (drives the UI tenant switcher)."""
    return [{"tenant_id": t.tenant_id, "display_name": t.display_name}
            for t in load_tenants().values() if user.in_tenant(t.tenant_id)]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "env": settings.app_env,
            "llm": "offline" if settings.use_fake_llm else settings.llm_model}


@app.get("/me")
def me(user: Annotated[User, Depends(current_user)]) -> User:
    return user


@app.post("/triage", response_model=TriageResult)
def triage(txn: TransactionIn, triager: Annotated[Triager, Depends(get_triager)],
           _: perm("triage")) -> TriageResult:
    """Ask the LLM to assess one transaction. Input and output are both validated by Pydantic."""
    try:
        return triager.triage(txn)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/prompt-version")
def prompt_version() -> dict:
    from kyc_aml.rag.answer import PROMPT_VERSION as QA_VERSION

    return {"triage": PROMPT_VERSION, "policy_qa": QA_VERSION}


class PolicyQuery(BaseModel):
    question: str
    k: int = 4


@app.post("/policies/search", response_model=list[Hit])
def policy_search(q: PolicyQuery, store: Annotated[PolicyStore, Depends(get_store)],
                  _: perm("policy:read"), tenant: Tenant) -> list[Hit]:
    """Pure retrieval: nearest policy chunks (global + this tenant's), no LLM."""
    return store.search(q.question, k=q.k, tenant_id=tenant)


@app.post("/policies/ask", response_model=PolicyAnswer)
def policy_ask(q: PolicyQuery, store: Annotated[PolicyStore, Depends(get_store)],
               answerer: Annotated[Answerer, Depends(get_answerer)],
               _: perm("policy:read"), tenant: Tenant) -> PolicyAnswer:
    """RAG: retrieve, then answer only from the retrieved chunks, with citations."""
    if check_text(q.question).suspicious:
        raise HTTPException(400, "question looks like a prompt-injection attempt")
    return ask_policy(store, answerer, q.question, k=q.k, tenant_id=tenant)


# ---- Stage 5: cases (LangGraph workflow) ----
def tenant_cases(tenant: Tenant) -> CaseService:
    return get_case_service(tenant)


Cases = Annotated[CaseService, Depends(tenant_cases)]


@app.get("/alerts")
def alerts(_: perm("alert:read"), tenant: Tenant) -> list[dict]:
    return list_alerts(tenant)


@app.post("/cases")
def start_case(alert_id: str, cases: Cases, user: perm("case:start"), tenant: Tenant) -> dict:
    """Run the workflow for an alert until it pauses for human review."""
    alert = next((a for a in list_alerts(tenant) if a["alert_id"] == alert_id), None)
    if alert is None:
        raise HTTPException(404, "alert not found")
    return cases.start(alert, user)


@app.get("/cases")
def list_cases(cases: Cases, _: perm("case:read"), tenant: Tenant) -> list[dict]:
    return cases.list_cases([a["alert_id"] for a in list_alerts(tenant)])


@app.get("/cases/{case_id}")
def get_case(case_id: str, cases: Cases, _: perm("case:read")) -> dict:
    try:
        return cases.get(case_id)
    except KeyError as e:
        raise HTTPException(404, "case not found") from e


@app.post("/cases/{case_id}/decision")
def decide_case(case_id: str, decision: Decision, cases: Cases,
                user: perm("case:decide")) -> dict:
    """The officer's decision resumes the paused graph. Officer = logged-in user."""
    try:
        return cases.decide(case_id, decision, user)
    except KeyError as e:
        raise HTTPException(404, "case not found") from e
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/workflow/graph", response_class=PlainTextResponse)
def workflow_graph() -> str:
    """Mermaid diagram of the LangGraph workflow (paste into mermaid.live)."""
    return get_case_service().mermaid()


# ---- Stage 7: evals ----
@app.get("/evals/latest")
def evals_latest(_: perm("eval:read")) -> dict:
    """Latest eval report written by `python -m kyc_aml.evals.run`."""
    p = Path("reports/eval-latest.json")
    if not p.exists():
        raise HTTPException(404, "no eval report yet: run python -m kyc_aml.evals.run")
    return json.loads(p.read_text())


# ---- Stage 8: governance ----
@app.get("/audit")
def audit_log(_: perm("audit:read"), tenant: Tenant, limit: int = 200,
              all_tenants: bool = False) -> list[dict]:
    with get_session() as s:
        return audit.entries(s, tenant_id=None if all_tenants else tenant, limit=limit)


@app.get("/audit/verify")
def audit_verify(_: perm("audit:read")) -> dict:
    """Recompute the hash chain: proves nobody edited or deleted audit entries."""
    with get_session() as s:
        return audit.verify(s)


@app.get("/governance/prompts")
def prompts(_: perm("policy:read")) -> list[dict]:
    return registry()


# ---- Stage 9: endpoints for the web UI ----
@app.get("/transactions")
def transactions(_: perm("alert:read"), tenant: Tenant, account_id: str | None = None,
                 limit: int = 200) -> list[dict]:
    from sqlalchemy import select

    from kyc_aml.store.db import TransactionRow

    with get_session() as s:
        q = (select(TransactionRow).where(TransactionRow.tenant_id == tenant)
             .order_by(TransactionRow.booked_at.desc()).limit(limit))
        if account_id:
            q = q.where(TransactionRow.account_id == account_id)
        return [r.to_model().model_dump(mode="json") | {"tenant_id": r.tenant_id}
                for r in s.scalars(q)]


@app.get("/stats")
def stats(cases: Cases, _: perm("alert:read"), tenant: Tenant) -> dict:
    from sqlalchemy import func, select

    from kyc_aml.store.db import CustomerRow, TransactionRow

    with get_session() as s:
        n_txn = s.scalar(select(func.count()).select_from(TransactionRow)
                         .where(TransactionRow.tenant_id == tenant))
        n_cust = s.scalar(select(func.count()).select_from(CustomerRow)
                          .where(CustomerRow.tenant_id == tenant))
        by_channel = dict(s.execute(select(TransactionRow.channel, func.count())
                                    .where(TransactionRow.tenant_id == tenant)
                                    .group_by(TransactionRow.channel)).all())
    al = list_alerts(tenant)
    cs = cases.list_cases([a["alert_id"] for a in al])
    by_status: dict[str, int] = {}
    for c in cs:
        by_status[c["status"]] = by_status.get(c["status"], 0) + 1
    return {"tenant_id": tenant, "transactions": n_txn, "customers": n_cust, "alerts": len(al),
            "alerts_without_case": len(al) - len(cs), "cases_by_status": by_status,
            "transactions_by_channel": by_channel,
            "alerts_by_rule": {r: sum(1 for a in al if a["rule_id"] == r)
                               for r in sorted({a["rule_id"] for a in al})}}


class ProposeRequest(BaseModel):
    tenant_id: str
    source: str  # CSV path or SQLAlchemy URL
    table: str | None = None


@app.get("/mappings")
def mappings(user: perm("alert:read")) -> list[dict]:
    """All mapping versions of the tenants this user belongs to (admins: all)."""
    from kyc_aml.mapping.config import load_mapping

    out = []
    for p in sorted(Path("configs/tenants").glob("*/transactions.v*.yaml")):
        if not user.in_tenant(p.parent.name):
            continue
        cfg = load_mapping(p)
        out.append({"path": str(p), **cfg.model_dump()})
    return out


@app.post("/mappings/propose")
def mapping_propose(req: ProposeRequest, user: perm("mapping:approve")) -> dict:
    if req.tenant_id not in load_tenants():
        raise HTTPException(404, "unknown tenant: add configs/tenants/<id>/tenant.yaml first")
    if not user.in_tenant(req.tenant_id):
        raise HTTPException(403, "no access to that tenant")
    import yaml

    from kyc_aml.connectors.csv_connector import CsvConnector
    from kyc_aml.connectors.sql_connector import SqlConnector
    from kyc_aml.mapping.agent import PROMPT_VERSION as MAP_VERSION
    from kyc_aml.mapping.agent import draft_mapping, get_proposer

    conn = (CsvConnector(req.source) if req.source.endswith(".csv")
            else SqlConnector(req.source, req.table or ""))
    rows = list(conn.read())
    folder = Path("configs/tenants") / req.tenant_id
    folder.mkdir(parents=True, exist_ok=True)
    version = len(list(folder.glob("transactions.v*.yaml"))) + 1
    report = draft_mapping(get_proposer(), req.tenant_id, version, rows)
    result = {"proposal": report.proposal.model_dump(), "config_errors": report.config_errors,
              "dry_run": None, "draft_path": None}
    if report.config:
        cfg = report.config.model_copy(update={"proposed_by": f"mapping-agent/{MAP_VERSION}"})
        out = folder / f"transactions.v{version}.draft.yaml"
        out.write_text(yaml.safe_dump(cfg.model_dump(exclude_none=True), sort_keys=False))
        d = report.dry_run
        result["dry_run"] = {"ok": len(d.transactions), "rejected": [r.model_dump() for r in d.rejected]}
        result["draft_path"] = str(out)
    with get_session() as s:
        audit.log(s, actor=user.name, role=user.role, action="mapping.propose",
                  resource=str(result["draft_path"]), tenant_id=req.tenant_id,
                  details={"errors": report.config_errors})
    return result


class ApproveRequest(BaseModel):
    path: str


@app.post("/mappings/approve")
def mapping_approve(req: ApproveRequest, user: perm("mapping:approve")) -> dict:
    import yaml

    from kyc_aml.mapping.config import MappingConfig, load_mapping

    p = Path(req.path).resolve()
    root = Path("configs/tenants").resolve()
    if root not in p.parents or not p.name.endswith(".draft.yaml") or not p.exists():
        raise HTTPException(400, "not a draft mapping under configs/tenants")
    draft = load_mapping(p)
    if not user.in_tenant(draft.tenant_id):
        raise HTTPException(403, "no access to that tenant")
    cfg = MappingConfig.model_validate(draft.model_dump()
                                       | {"status": "approved", "approved_by": user.name})
    final = p.with_name(p.name.replace(".draft", ""))
    final.write_text(yaml.safe_dump(cfg.model_dump(exclude_none=True), sort_keys=False))
    p.unlink()
    with get_session() as s:
        audit.log(s, actor=user.name, role=user.role, action="mapping.approve",
                  resource=str(final.relative_to(root.parent.parent)), tenant_id=cfg.tenant_id,
                  details={"version": cfg.version, "proposed_by": cfg.proposed_by})
    return {"approved": str(final.relative_to(root.parent.parent)), "by": user.name}


@app.post("/tenants/{tenant_id}/ingest")
def tenant_ingest(tenant_id: str, user: perm("mapping:approve")) -> dict:
    """Pull the tenant's source data through its latest APPROVED mapping, then run rules."""
    from kyc_aml.tenancy.ingest import NotOnboarded, ingest_tenant

    if tenant_id not in load_tenants() or not user.in_tenant(tenant_id):
        raise HTTPException(404, "unknown tenant")
    try:
        result = ingest_tenant(tenant_id)
    except NotOnboarded as e:
        raise HTTPException(409, str(e)) from e
    with get_session() as s:
        audit.log(s, actor=user.name, role=user.role, action="tenant.ingest",
                  resource=tenant_id, tenant_id=tenant_id, details=result)
    return result


@app.get("/learning")
def learning_index() -> list[dict]:
    out = []
    for p in sorted(Path("docs/learning").glob("*.md")):
        first = p.read_text(encoding="utf-8").splitlines()[0].lstrip("# ")
        out.append({"slug": p.stem, "title": first})
    return out


@app.get("/learning/{slug}", response_class=PlainTextResponse)
def learning_doc(slug: str) -> str:
    p = Path("docs/learning") / f"{slug}.md"
    if not slug.replace("-", "").isalnum() or not p.exists():
        raise HTTPException(404, "guide not found")
    return p.read_text(encoding="utf-8")
