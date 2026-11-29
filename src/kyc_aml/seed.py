"""One command to load all synthetic demo data.

python -m kyc_aml.seed
  1. create tables
  2. for every tenant in configs/tenants/*/tenant.yaml that has an APPROVED mapping:
     connector -> mapping -> save transactions + customers -> rules -> alerts
     (gulf-bank starts un-onboarded on purpose: approve its mapping in the UI, then re-run)
  3. index global + tenant policies (RAG)
"""
import subprocess
import sys
from pathlib import Path

from kyc_aml.rag.chunking import load_all_policies
from kyc_aml.rag.store import get_store
from kyc_aml.tenancy.config import load_tenants
from kyc_aml.tenancy.ingest import NotOnboarded, ingest_tenant

GULF_DB = Path("data/synthetic/gulf_bank.db")


def seed(index_policies: bool = True) -> dict:
    if not GULF_DB.exists():  # the second bank's source system (a SQL table)
        subprocess.run([sys.executable, "scripts/make_gulf_bank_db.py"], check=True)
    out: dict = {"tenants": {}}
    for tid, t in load_tenants().items():
        try:
            out["tenants"][tid] = ingest_tenant(t)
        except NotOnboarded as e:
            out["tenants"][tid] = {"skipped": str(e)}
    if index_policies:
        store = get_store()
        out["policy_chunks"] = store.index(load_all_policies())
        store.client.close()  # release the embedded Qdrant folder lock cleanly
    return out


if __name__ == "__main__":
    import json

    print(json.dumps(seed(), indent=2))
