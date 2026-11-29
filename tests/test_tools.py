import pytest
from sqlalchemy.orm import sessionmaker

from kyc_aml.agents.tool_agent import build_sdk_server, investigate_scripted
from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows
from kyc_aml.monitoring.rules import run_rules
from kyc_aml.store.db import get_engine, load_customers, save_transactions
from kyc_aml.tools.kyc_tools import KycTools, normalize_name


@pytest.fixture(scope="module")
def txns():
    return map_rows(load_mapping("configs/tenants/demo-bank/transactions.v1.yaml"),
                    list(CsvConnector("data/synthetic/demo_bank_transactions.csv").read())
                    ).transactions


@pytest.fixture(scope="module")
def tools(txns, policy_store, tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "t.db"
    factory = sessionmaker(get_engine(f"sqlite:///{db}"), expire_on_commit=False)
    with factory() as s:
        load_customers(s, "data/reference/customers.csv")
        save_transactions(s, txns)
    return KycTools(factory, policy_store)


def test_rules_find_the_planted_patterns(txns):
    rules = {a.rule_id for a in run_rules(txns)}
    assert {"STRUCTURING", "LARGE_NEW_COUNTERPARTY_WIRE"} <= rules


def test_sanctions_fuzzy_match(tools):
    r = tools.screen_sanctions("Falcon Trading FZE")
    assert r["potential_matches"] and r["potential_matches"][0]["list_id"] == "SYN-0001"
    assert tools.screen_sanctions("Grocer")["potential_matches"] == []


def test_normalize_name():
    assert normalize_name("Falkon Trading F.Z.E.") == "falkon trading"


def test_activity_and_profile(tools):
    act = tools.get_account_activity("ACC-002")
    assert act["count"] > 0 and "cash" in act["by_channel"]
    assert tools.get_customer_profile("ACC-002")["risk_rating"] == "medium"


def test_scripted_investigation_uses_tools(tools, txns):
    alert = next(a for a in run_rules(txns) if a.rule_id == "LARGE_NEW_COUNTERPARTY_WIRE")
    f = investigate_scripted(tools, alert.model_dump())
    used = [c.tool for c in f.tool_calls]
    assert "screen_sanctions" in used and "search_policy" in used
    assert "potential sanctions match" in f.summary


def test_agent_sdk_server_builds(tools):
    server = build_sdk_server(tools)
    assert server["name"] == "kyc"
