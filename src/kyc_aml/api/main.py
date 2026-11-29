"""FastAPI entry point."""
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException

from kyc_aml import __version__
from kyc_aml.config import settings
from kyc_aml.llm import PROMPT_VERSION, Triager, get_triager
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
    return {"triage": PROMPT_VERSION}
