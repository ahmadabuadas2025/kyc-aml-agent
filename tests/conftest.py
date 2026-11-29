import pytest
from qdrant_client import QdrantClient
from sqlalchemy.orm import sessionmaker

from kyc_aml.agents.tool_agent import investigate_scripted
from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.llm import FakeTriager
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows
from kyc_aml.monitoring.rules import run_rules
from kyc_aml.rag.answer import FakeAnswerer
from kyc_aml.rag.chunking import load_policy_dir
from kyc_aml.rag.embeddings import HashEmbedder
from kyc_aml.rag.store import PolicyStore
from kyc_aml.store.db import get_engine, load_customers, save_transactions
from kyc_aml.tools.kyc_tools import KycTools
from kyc_aml.workflow.graph import Deps
from kyc_aml.workflow.report import TemplateReportWriter


@pytest.fixture(scope="session")
def policy_store() -> PolicyStore:
    """In-memory Qdrant + hash embeddings: fast, offline, no files left behind."""
    store = PolicyStore(QdrantClient(":memory:"), HashEmbedder())
    store.index(load_policy_dir("data/policies"))
    return store


@pytest.fixture(scope="session")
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


