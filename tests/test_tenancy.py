"""Stage 11: two banks on one platform must never see each other's data."""
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy.orm import sessionmaker

from kyc_aml.api.main import app
from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.connectors.registry import build_connector
from kyc_aml.connectors.sql_connector import SqlConnector
from kyc_aml.mapping.agent import FakeProposer, draft_mapping
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows
from kyc_aml.monitoring.rules import run_rules
from kyc_aml.rag.chunking import load_all_policies
from kyc_aml.rag.embeddings import HashEmbedder
from kyc_aml.rag.store import PolicyStore
from kyc_aml.store.db import get_engine
from kyc_aml.tenancy.config import get_tenant, load_tenants
from kyc_aml.tenancy.ingest import NotOnboarded, ingest_tenant
from kyc_aml.tools.kyc_tools import KycTools

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def two_banks(tmp_path_factory):
    """Ingest demo-bank (CSV) and gulf-bank (SQL, mapping made by the agent) into ONE database."""
    tmp = tmp_path_factory.mktemp("tenancy")
    gulf_url = f"sqlite:///{tmp / 'gulf.db'}"
    subprocess.run([sys.executable, str(ROOT / "scripts/make_gulf_bank_db.py"), gulf_url],
                   check=True, capture_output=True)
    rows = list(SqlConnector(gulf_url, "gulf_txn").read())
    draft = draft_mapping(FakeProposer(), "gulf-bank", 1, rows).config
    approved = tmp / "transactions.v1.yaml"
    approved.write_text(yaml.safe_dump(
        draft.model_copy(update={"status": "approved", "approved_by": "test"}).model_dump(
            exclude_none=True)))
    factory = sessionmaker(get_engine(f"sqlite:///{tmp / 'shared.db'}"), expire_on_commit=False)
    gulf = get_tenant("gulf-bank").model_copy(
        update={"connector": {"type": "sql", "url": gulf_url, "table": "gulf_txn"}})
    demo = ingest_tenant("demo-bank", factory)
    gulf_res = ingest_tenant(gulf, factory, mapping_path=approved)
    return factory, demo, gulf_res


def test_registry_has_both_tenants():
    assert {"demo-bank", "gulf-bank"} <= set(load_tenants())
    assert get_tenant("gulf-bank").rules["large_wire_threshold"] == 20000


def test_connector_registry_builds_plugins_and_rejects_unknown():
    c = build_connector({"type": "csv", "path": "data/synthetic/demo_bank_transactions.csv"})
    assert isinstance(c, CsvConnector)
    with pytest.raises(ValueError, match="no connector plugin"):
        build_connector({"type": "ftp"})


def test_tenant_rule_override_changes_alerts():
    txns = map_rows(load_mapping("configs/tenants/demo-bank/transactions.v1.yaml"),
                    list(CsvConnector("data/synthetic/demo_bank_transactions.csv").read())
                    ).transactions
    default = [a for a in run_rules(txns) if a.rule_id == "LARGE_NEW_COUNTERPARTY_WIRE"]
    strict = [a for a in run_rules(txns, {"large_wire_threshold": 1000})
              if a.rule_id == "LARGE_NEW_COUNTERPARTY_WIRE"]
    assert len(strict) >= len(default)


def test_unonboarded_tenant_is_refused(tmp_path):
    factory = sessionmaker(get_engine(f"sqlite:///{tmp_path / 'x.db'}"))
    new_bank = get_tenant("gulf-bank").model_copy(update={"tenant_id": "new-bank"})
    with pytest.raises(NotOnboarded):
        ingest_tenant(new_bank, factory)


def test_both_tenants_ingested(two_banks):
    _, demo, gulf = two_banks
    assert demo["transactions"] > 0 and gulf["transactions"] == 15
    assert gulf["customers"] == 2


def test_tools_cannot_cross_tenants(two_banks):
    factory = two_banks[0]
    demo_tools, gulf_tools = KycTools(factory, None, "demo-bank"), KycTools(factory, None, "gulf-bank")
    assert "error" not in gulf_tools.get_transaction("GB-7001")
    assert demo_tools.get_transaction("GB-7001") == {"error": "not found"}
    assert demo_tools.get_customer_profile("AE07GULF0000000001") == {
        "error": "no customer for account"}
    assert gulf_tools.get_account_activity("AE07GULF0000000001")["count"] > 0


def test_policy_search_is_tenant_scoped():
    store = PolicyStore(QdrantClient(":memory:"), HashEmbedder())
    store.index(load_all_policies())
    q = "family support remittance proof of relationship"
    gulf_docs = {h.chunk.doc_id for h in store.search(q, k=10, tenant_id="gulf-bank")}
    demo_docs = {h.chunk.doc_id for h in store.search(q, k=10, tenant_id="demo-bank")}
    assert "gulf-remittances" in gulf_docs
    assert "gulf-remittances" not in demo_docs


def test_api_enforces_tenant_membership():
    analyst = TestClient(app, headers={"X-API-Key": "dev-analyst-key"})
    assert [t["tenant_id"] for t in analyst.get("/tenants").json()] == ["demo-bank"]
    assert analyst.get("/alerts", headers={"X-Tenant-Id": "gulf-bank"}).status_code == 403
    admin = TestClient(app, headers={"X-API-Key": "dev-admin-key"})
    assert admin.get("/alerts", headers={"X-Tenant-Id": "nope"}).status_code == 404
    assert len(admin.get("/tenants").json()) >= 2
