"""FastAPI entry point."""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from kyc_aml import __version__
from kyc_aml.config import settings
from kyc_aml.llm import PROMPT_VERSION, Triager, get_triager
from kyc_aml.rag.answer import Answerer, PolicyAnswer, ask_policy, get_answerer
from kyc_aml.rag.store import Hit, PolicyStore, get_store
from kyc_aml.schemas import TransactionIn, TriageResult
from kyc_aml.workflow.service import CaseService, Decision, get_case_service, list_alerts

app = FastAPI(title="KYC/AML Agent", version=__version__)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "env": settings.app_env}


@app.post("/triage", response_model=TriageResult)
def triage(txn: TransactionIn, triager: Annotated[Triager, Depends(get_triager)]) -> TriageResult:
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
def policy_search(q: PolicyQuery, store: Annotated[PolicyStore, Depends(get_store)]) -> list[Hit]:
    """Pure retrieval: nearest policy chunks, no LLM."""
    return store.search(q.question, k=q.k)


@app.post("/policies/ask", response_model=PolicyAnswer)
def policy_ask(
    q: PolicyQuery,
    store: Annotated[PolicyStore, Depends(get_store)],
    answerer: Annotated[Answerer, Depends(get_answerer)],
) -> PolicyAnswer:
    """RAG: retrieve, then answer only from the retrieved chunks, with citations."""
    return ask_policy(store, answerer, q.question, k=q.k)


# ---- Stage 5: cases (LangGraph workflow) ----
Cases = Annotated[CaseService, Depends(get_case_service)]


@app.get("/alerts")
def alerts() -> list[dict]:
    return list_alerts()


@app.post("/cases")
def start_case(alert_id: str, cases: Cases) -> dict:
    """Run the workflow for an alert until it pauses for human review."""
    alert = next((a for a in list_alerts() if a["alert_id"] == alert_id), None)
    if alert is None:
        raise HTTPException(404, "alert not found")
    return cases.start(alert)


@app.get("/cases/{case_id}")
def get_case(case_id: str, cases: Cases) -> dict:
    try:
        return cases.get(case_id)
    except KeyError as e:
        raise HTTPException(404, "case not found") from e


@app.post("/cases/{case_id}/decision")
def decide_case(case_id: str, decision: Decision, cases: Cases) -> dict:
    """The officer's decision resumes the paused graph."""
    try:
        return cases.decide(case_id, decision)
    except KeyError as e:
        raise HTTPException(404, "case not found") from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/workflow/graph", response_class=PlainTextResponse)
def workflow_graph(cases: Cases) -> str:
    """Mermaid diagram of the LangGraph workflow (paste into mermaid.live)."""
    return cases.mermaid()


@app.get("/evals/latest")
def evals_latest() -> dict:
    """Latest eval report written by `python -m kyc_aml.evals.run`."""
    import json
    from pathlib import Path

    p = Path("reports/eval-latest.json")
    if not p.exists():
        raise HTTPException(404, "no eval report yet: run python -m kyc_aml.evals.run")
    return json.loads(p.read_text())
