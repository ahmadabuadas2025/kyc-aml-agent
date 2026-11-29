from pathlib import Path

import pytest

from kyc_aml.connectors.sql_connector import SqlConnector
from kyc_aml.mapping.agent import FakeProposer, FieldMapping, MappingProposal, draft_mapping
from kyc_aml.mapping.mapper import map_rows


@pytest.fixture
def gulf_rows(tmp_path: Path):
    import subprocess
    import sys

    db = tmp_path / "gulf.db"
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, str(root / "scripts/make_gulf_bank_db.py"), f"sqlite:///{db}"],
                   check=True, capture_output=True)
    return list(SqlConnector(f"sqlite:///{db}", "gulf_txn").read())


def test_sql_connector_reads_rows(gulf_rows):
    assert len(gulf_rows) == 15
    assert "reference_no" in gulf_rows[0]


def test_sql_connector_blocks_bad_table_name():
    with pytest.raises(ValueError):
        SqlConnector("sqlite://", "gulf_txn; DROP TABLE x")


def test_agent_draft_is_validated_and_dry_run(gulf_rows):
    report = draft_mapping(FakeProposer(), "gulf-bank", 1, gulf_rows)
    assert report.config_errors == []
    assert report.config.status == "draft"
    assert len(report.dry_run.transactions) == 15
    assert report.dry_run.transactions[0].attributes["relationship_mgr"] in {"RM12", "RM07"}


def test_draft_cannot_be_used_for_real_ingest(gulf_rows):
    report = draft_mapping(FakeProposer(), "gulf-bank", 1, gulf_rows)
    with pytest.raises(PermissionError):
        map_rows(report.config, gulf_rows)


class BadProposer:
    """Simulates an LLM that forgets required fields."""

    def propose(self, columns, samples):
        return MappingProposal(
            date_format="%Y", subtype_fields=[], value_maps=[], unmapped_columns=[],
            open_questions=[], fields=[FieldMapping(canonical_field="amount",
                                                    source_column="amount_aed",
                                                    confidence=0.9, reason="x")],
        )


def test_bad_llm_proposal_is_caught_not_saved(gulf_rows):
    report = draft_mapping(BadProposer(), "gulf-bank", 1, gulf_rows)
    assert report.config is None
    assert "required canonical fields not mapped" in report.config_errors[0]
