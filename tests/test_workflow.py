import pytest
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.orm import sessionmaker

from kyc_aml.agents.tool_agent import investigate_scripted
from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.llm import FakeTriager
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows
from kyc_aml.monitoring.rules import run_rules
from kyc_aml.rag.answer import FakeAnswerer
from kyc_aml.store.db import get_engine, load_customers, save_transactions
from kyc_aml.tools.kyc_tools import KycTools
from kyc_aml.workflow.graph import Deps
from kyc_aml.workflow.report import TemplateReportWriter
from kyc_aml.workflow.service import CaseService, Decision


@pytest.fixture(scope="module")
def env(policy_store, tmp_path_factory):
    txns = map_rows(load_mapping("configs/tenants/demo-bank/transactions.v1.yaml"),
                    list(CsvConnector("data/synthetic/demo_bank_transactions.csv").read())
                    ).transactions
    db = tmp_path_factory.mktemp("wf") / "t.db"
    factory = sessionmaker(get_engine(f"sqlite:///{db}"), expire_on_commit=False)
    with factory() as s:
        load_customers(s, "data/reference/customers.csv")
        save_transactions(s, txns)
    alerts = {a.rule_id: a.model_dump() for a in run_rules(txns)}
    deps = Deps(tools=KycTools(factory, policy_store), store=policy_store, triager=FakeTriager(),
                answerer=FakeAnswerer(), report_writer=TemplateReportWriter(),
                investigator=investigate_scripted)
    return deps, alerts


def svc(env) -> CaseService:
    return CaseService(env[0], InMemorySaver())


def test_case_pauses_for_human_review(env):
    case = svc(env).start(env[1]["LARGE_NEW_COUNTERPARTY_WIRE"])
    assert case["status"] == "awaiting_review"
    assert case["next"] == ["human_review"]
    nodes = [e["node"] for e in case["events"]]
    assert nodes == ["load_context", "triage", "investigate", "policy_check", "draft_report"]


def test_approve_escalates(env):
    s = svc(env)
    c = s.start(env[1]["LARGE_NEW_COUNTERPARTY_WIRE"])
    c = s.decide(c["case_id"], Decision(action="approve", officer="officer.a"))
    assert c["status"] == "escalated" and c["next"] == []


def test_request_changes_loops_back_to_report(env):
    s = svc(env)
    c = s.start(env[1]["STRUCTURING"])
    c = s.decide(c["case_id"], Decision(action="request_changes", officer="officer.a",
                                        comment="add the deposit dates"))
    assert c["next"] == ["human_review"] and c["revisions"] == 1
    assert "add the deposit dates" in c["report"]["rationale"]


def test_cannot_decide_twice(env):
    s = svc(env)
    c = s.start(env[1]["STRUCTURING"])
    s.decide(c["case_id"], Decision(action="reject", officer="o"))
    with pytest.raises(ValueError):
        s.decide(c["case_id"], Decision(action="approve", officer="o"))


def test_start_is_idempotent(env):
    s = svc(env)
    a = s.start(env[1]["STRUCTURING"])
    b = s.start(env[1]["STRUCTURING"])
    assert len(a["events"]) == len(b["events"])


def test_graph_diagram(env):
    assert "human_review" in svc(env).mermaid()


def test_crew_runs_inside_investigate_node(env):
    from kyc_aml.agents.crew import heuristic_verdict

    deps = env[0]
    crew_deps = Deps(**{**deps.__dict__, "crew": lambda p: heuristic_verdict(p).model_dump()})
    c = CaseService(crew_deps, InMemorySaver()).start(env[1]["LARGE_NEW_COUNTERPARTY_WIRE"])
    assert "crew" in c and any("CrewAI" in e["component"] for e in c["events"])
