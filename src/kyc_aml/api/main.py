"""FastAPI entry point."""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from kyc_aml import __version__
from kyc_aml.config import settings
from kyc_aml.llm import PROMPT_VERSION, Triager, get_triager
from kyc_aml.rag.answer import Answerer, PolicyAnswer, ask_policy, get_answerer
from kyc_aml.rag.store import Hit, PolicyStore, get_store
from kyc_aml.schemas import TransactionIn, TriageResult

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
