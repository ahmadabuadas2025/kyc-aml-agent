"""CLI: python -m kyc_aml.rag.index [data/policies]   (re-run any time, it overwrites)"""
import sys

from kyc_aml.rag.chunking import load_all_policies, load_policy_dir
from kyc_aml.rag.store import get_store


def main(folder: str | None = None) -> None:
    chunks = load_policy_dir(folder) if folder else load_all_policies()
    store = get_store()
    n = store.index(chunks)
    print(f"indexed {n} chunks into collection {store.collection}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
