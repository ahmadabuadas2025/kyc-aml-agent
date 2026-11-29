"""One command to load all synthetic demo data.

python -m kyc_aml.seed
  1. create tables          2. load customers        3. map + save Demo Bank transactions
  4. index policies (RAG)   5. run monitoring rules and save alerts
"""
from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.mapping.config import load_mapping
from kyc_aml.mapping.mapper import map_rows
from kyc_aml.monitoring.rules import run_rules
from kyc_aml.rag.chunking import load_policy_dir
from kyc_aml.rag.store import get_store
from kyc_aml.store.db import AlertRow, get_session, load_customers, save_transactions


def seed(index_policies: bool = True) -> dict:
    s = get_session()
    n_cust = load_customers(s, "data/reference/customers.csv")
    res = map_rows(load_mapping("configs/tenants/demo-bank/transactions.v1.yaml"),
                   list(CsvConnector("data/synthetic/demo_bank_transactions.csv").read()))
    n_txn = save_transactions(s, res.transactions)
    alerts = run_rules(res.transactions)
    for a in alerts:
        s.merge(AlertRow(**a.model_dump()))
    s.commit()
    n_chunks = get_store().index(load_policy_dir("data/policies")) if index_policies else 0
    return {"customers": n_cust, "transactions": n_txn, "rejected_rows": len(res.rejected),
            "alerts": len(alerts), "policy_chunks": n_chunks}


if __name__ == "__main__":
    print(seed())
