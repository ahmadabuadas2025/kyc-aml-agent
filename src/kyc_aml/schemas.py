"""Pydantic schemas: the contract for what goes INTO and comes OUT OF the LLM.

Structured output = we give Claude this schema and the API guarantees the reply
matches it, so our code gets a typed object instead of free text to parse.
"""
from enum import Enum

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class TransactionIn(BaseModel):
    """One transaction to triage (simplified; the full canonical model comes in Stage 2)."""

    transaction_id: str
    customer_name: str
    amount: float = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3, description="ISO 4217, e.g. USD")
    origin_country: str = Field(min_length=2, max_length=2, description="ISO 3166 alpha-2")
    destination_country: str = Field(min_length=2, max_length=2)
    channel: str = Field(description="wire, card, cash, ...")
    note: str = ""


class TriageResult(BaseModel):
    """What the LLM must return. Every field is required, so nothing is left vague."""

    risk_level: RiskLevel
    red_flags: list[str] = Field(description="Specific AML red flags seen in this transaction")
    reasoning: str = Field(description="Short explanation an analyst can check")
    recommend_case: bool = Field(description="True if a compliance case should be opened")
