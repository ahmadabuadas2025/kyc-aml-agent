"""Human-in-the-loop CLI for mappings.

  # 1. agent drafts a mapping from a SQL table (or CSV), writes *.draft.yaml + shows a report
  python -m kyc_aml.mapping.cli propose gulf-bank sqlite:///data/synthetic/gulf_bank.db gulf_txn
  # 2. a human reads the YAML, edits if needed, then approves it
  python -m kyc_aml.mapping.cli approve configs/tenants/gulf-bank/transactions.v1.draft.yaml --by adass
"""
import argparse
from pathlib import Path

import yaml

from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.connectors.sql_connector import SqlConnector
from kyc_aml.mapping.agent import PROMPT_VERSION, draft_mapping, get_proposer
from kyc_aml.mapping.config import MappingConfig, load_mapping

ROOT = Path("configs/tenants")


def propose(tenant: str, source: str, table: str | None) -> None:
    conn = CsvConnector(source) if source.endswith(".csv") else SqlConnector(source, table)
    rows = list(conn.read())
    folder = ROOT / tenant
    folder.mkdir(parents=True, exist_ok=True)
    version = len(list(folder.glob("transactions.v*.yaml"))) + 1
    report = draft_mapping(get_proposer(), tenant, version, rows)

    print(f"Agent ({PROMPT_VERSION}) proposed {len(report.proposal.fields)} field mappings:")
    for f in report.proposal.fields:
        print(f"  {f.canonical_field:20} <- {f.source_column:18} conf={f.confidence:.2f}  {f.reason}")
    for q in report.proposal.open_questions:
        print("  ? ", q)
    if report.config_errors:
        print("INVALID proposal, not saved:", *report.config_errors, sep="\n  ")
        return
    d = report.dry_run
    print(f"Dry run: {len(d.transactions)} ok, {len(d.rejected)} rejected")
    for r in d.rejected[:5]:
        print("  REJECTED", r.source_id, r.errors)
    out = folder / f"transactions.v{version}.draft.yaml"
    cfg = report.config.model_copy(update={"proposed_by": f"mapping-agent/{PROMPT_VERSION}"})
    out.write_text(yaml.safe_dump(cfg.model_dump(exclude_none=True), sort_keys=False))
    print(f"Draft saved: {out}  -> review it, then run: approve {out} --by <your name>")


def approve(path: str, by: str) -> None:
    p = Path(path)
    # Re-validate from data so the approved file passes every MappingConfig check
    data = load_mapping(p).model_dump() | {"status": "approved", "approved_by": by}
    cfg = MappingConfig.model_validate(data)
    final = p.with_name(p.name.replace(".draft", ""))
    final.write_text(yaml.safe_dump(cfg.model_dump(exclude_none=True), sort_keys=False))
    p.unlink()
    from kyc_aml.governance import audit
    from kyc_aml.store.db import get_session

    with get_session() as s:
        audit.log(s, actor=by, role="admin", action="mapping.approve", resource=str(final),
                  tenant_id=cfg.tenant_id, details={"version": cfg.version,
                                                    "proposed_by": cfg.proposed_by})
    print(f"Approved by {by}: {final}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("propose")
    a.add_argument("tenant")
    a.add_argument("source", help="CSV path or SQLAlchemy URL")
    a.add_argument("table", nargs="?")
    b = sub.add_parser("approve")
    b.add_argument("path")
    b.add_argument("--by", required=True)
    args = ap.parse_args()
    propose(args.tenant, args.source, args.table) if args.cmd == "propose" else approve(args.path, args.by)
