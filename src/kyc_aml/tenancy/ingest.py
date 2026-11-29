"""Generic per-tenant ingest: the same code path for every bank.

    python -m kyc_aml.tenancy.ingest demo-bank
    python -m kyc_aml.tenancy.ingest gulf-bank      (needs an APPROVED mapping first)

tenant.yaml -> connector plugin -> latest approved mapping -> canonical Transactions
            -> save with tenant_id -> monitoring rules (tenant thresholds) -> alerts
"""
import argparse
from collections.abc import Callable
from pathlib import Path

from sqlalchemy.orm import Session

from kyc_aml.connectors.registry import build_connector
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows
from kyc_aml.monitoring.rules import run_rules
from kyc_aml.store.db import AlertRow, get_session, load_customers, save_transactions
from kyc_aml.tenancy.config import TenantConfig, get_tenant, latest_approved_mapping


class NotOnboarded(RuntimeError):
    """The tenant has no approved mapping yet: run the mapping agent + approve first."""


def ingest_tenant(tenant: TenantConfig | str, session_factory: Callable[[], Session] = get_session,
                  mapping_path: Path | None = None) -> dict:
    t = get_tenant(tenant) if isinstance(tenant, str) else tenant
    mapping_path = mapping_path or latest_approved_mapping(t.tenant_id)
    if mapping_path is None:
        raise NotOnboarded(f"{t.tenant_id}: no approved mapping. Onboard it first "
                           f"(UI > Onboarding, or python -m kyc_aml.mapping.cli propose ...)")
    cfg = load_mapping(mapping_path)
    if cfg.tenant_id != t.tenant_id:
        raise ValueError(f"mapping {mapping_path} belongs to {cfg.tenant_id}, not {t.tenant_id}")
    res = map_rows(cfg, list(build_connector(t.connector).read()))
    alerts = run_rules(res.transactions, t.rules)
    with session_factory() as s:
        n_cust = load_customers(s, t.customers_file, t.tenant_id) if t.customers_file else 0
        n_txn = save_transactions(s, res.transactions, t.tenant_id)
        for a in alerts:
            s.merge(AlertRow(tenant_id=t.tenant_id, **a.model_dump()))
        s.commit()
    return {"tenant": t.tenant_id, "mapping": f"v{cfg.version}", "customers": n_cust,
            "transactions": n_txn, "rejected_rows": len(res.rejected), "alerts": len(alerts)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("tenant")
    print(ingest_tenant(ap.parse_args().tenant))
