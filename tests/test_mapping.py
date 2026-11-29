from pathlib import Path

import pytest
from pydantic import ValidationError

from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.mapping.config import MappingConfig, load_mapping
from kyc_aml.mapping.mapper import map_rows

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "configs/tenants/demo-bank/transactions.v1.yaml"
CSV = ROOT / "data/synthetic/demo_bank_transactions.csv"


@pytest.fixture
def result():
    return map_rows(load_mapping(CFG), list(CsvConnector(CSV).read()))


def test_good_rows_map_and_bad_rows_are_reported(result):
    assert len(result.transactions) == 24
    assert {r.source_id for r in result.rejected} == {"DB00031", "DB00032"}


def test_codes_resolve_to_standard(result):
    wire = next(t for t in result.transactions if t.transaction_id == "DB00030")
    assert wire.channel.value == "wire" and wire.direction.value == "outbound"
    assert wire.wire.counterparty_name == "Falcon Trading FZE"
    assert wire.card is None


def test_unmapped_columns_kept_in_attributes(result):
    t = result.transactions[0]
    assert t.attributes["BRANCH_CD"] in {"NY1", "NJ2"}
    assert t.attributes["_mapping_version"] == 1


def test_draft_mapping_cannot_be_used():
    cfg = load_mapping(CFG).model_copy(update={"status": "draft"})
    with pytest.raises(PermissionError):
        map_rows(cfg, [])


def test_config_missing_required_field_is_invalid():
    with pytest.raises(ValidationError):
        MappingConfig(tenant_id="x", entity="transaction", version=1, status="draft",
                      fields={"transaction_id": "ID"})
