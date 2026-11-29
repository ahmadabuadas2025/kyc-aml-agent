"""Per-tenant mapping config: HOW one bank's columns turn into our canonical model.

It is data, not code: a new bank needs a new YAML file, not a code change.
It is versioned: every mapped record remembers which version produced it (audit).
In Stage 2b an LLM agent will PROPOSE these files and a human will approve them.
"""
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, model_validator

from kyc_aml.domain.models import Transaction

CANONICAL_TXN_FIELDS = set(Transaction.model_fields) - {"wire", "card", "attributes"}


class MappingConfig(BaseModel):
    tenant_id: str
    entity: str = Field(pattern="^transaction$")  # only transactions in Stage 2a
    version: int = Field(ge=1)
    status: str = Field(pattern="^(draft|approved)$")
    proposed_by: str | None = None  # e.g. mapping-agent/mapping-v1 or a person
    approved_by: str | None = None
    date_format: str = "%Y-%m-%d"
    # canonical field -> source column
    fields: dict[str, str]
    # "wire.counterparty_name" -> source column
    subtype_fields: dict[str, str] = Field(default_factory=dict)
    # canonical field -> {bank code: standard code}
    value_maps: dict[str, dict[str, str]] = Field(default_factory=dict)
    # canonical field -> constant value when the source file has no column for it
    defaults: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self) -> "MappingConfig":
        unknown = set(self.fields) - CANONICAL_TXN_FIELDS
        if unknown:
            raise ValueError(f"unknown canonical fields: {sorted(unknown)}")
        required = {
            n for n, f in Transaction.model_fields.items()
            if f.is_required() and n in CANONICAL_TXN_FIELDS
        }
        missing = required - set(self.fields) - set(self.defaults)
        if missing:
            raise ValueError(f"required canonical fields not mapped: {sorted(missing)}")
        if self.status == "approved" and not self.approved_by:
            raise ValueError("an approved mapping must say who approved it")
        return self


def load_mapping(path: str | Path) -> MappingConfig:
    with open(path, encoding="utf-8") as f:
        return MappingConfig.model_validate(yaml.safe_load(f))
