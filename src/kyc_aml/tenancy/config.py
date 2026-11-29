"""Tenant registry: each bank customer of the SaaS has configs/tenants/<id>/tenant.yaml.

    configs/tenants/<tenant>/
        tenant.yaml                 connector, customers file, rule overrides, LLM settings
        transactions.vN.yaml        approved mappings (latest approved one is used)
        policies/*.md               tenant-specific policies (plus the global ones)

Isolation model here: shared database, every row has tenant_id, every query filters on it
("pool" model). Alternatives: schema-per-tenant or database-per-tenant ("silo") for banks
that demand physical separation.
"""
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

ROOT = Path("configs/tenants")


class TenantConfig(BaseModel):
    tenant_id: str = Field(pattern=r"^[a-z0-9-]+$")
    display_name: str
    connector: dict[str, Any]
    customers_file: str | None = None
    rules: dict[str, float] = Field(default_factory=dict)
    llm: dict[str, str] = Field(default_factory=dict)


@lru_cache
def load_tenants() -> dict[str, TenantConfig]:
    out = {}
    for p in sorted(ROOT.glob("*/tenant.yaml")):
        t = TenantConfig.model_validate(yaml.safe_load(p.read_text()))
        out[t.tenant_id] = t
    return out


def get_tenant(tenant_id: str) -> TenantConfig:
    t = load_tenants().get(tenant_id)
    if t is None:
        raise KeyError(f"unknown tenant {tenant_id!r}")
    return t


def latest_approved_mapping(tenant_id: str) -> Path | None:
    from kyc_aml.mapping.config import load_mapping

    best = None
    for p in (ROOT / tenant_id).glob("transactions.v*.yaml"):
        if p.name.endswith(".draft.yaml"):
            continue
        cfg = load_mapping(p)
        if cfg.status == "approved" and (best is None or cfg.version > best[0]):
            best = (cfg.version, p)
    return best[1] if best else None
