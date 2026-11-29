"""CLI: read a bank file, map it, print what happened.

Run: python -m kyc_aml.ingest data/synthetic/demo_bank_transactions.csv \
        configs/tenants/demo-bank/transactions.v1.yaml
"""
import sys

from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows


def main(csv_path: str, mapping_path: str) -> None:
    cfg = load_mapping(mapping_path)
    result = map_rows(cfg, list(CsvConnector(csv_path).read()))
    print(f"mapping v{result.mapping_version}: {len(result.transactions)} ok, "
          f"{len(result.rejected)} rejected")
    for t in result.transactions[-4:]:
        print(" ", t.transaction_id, t.channel.value, t.amount, t.currency,
              t.origin_country, "->", t.destination_country, t.wire or t.card or "")
    for r in result.rejected:
        print("  REJECTED row", r.row_number, r.source_id, r.errors)


if __name__ == "__main__":
    main(*sys.argv[1:3])
