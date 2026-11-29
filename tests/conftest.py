import pytest
from qdrant_client import QdrantClient

from kyc_aml.rag.chunking import load_policy_dir
from kyc_aml.rag.embeddings import HashEmbedder
from kyc_aml.rag.store import PolicyStore


@pytest.fixture(scope="session")
def policy_store() -> PolicyStore:
    """In-memory Qdrant + hash embeddings: fast, offline, no files left behind."""
    store = PolicyStore(QdrantClient(":memory:"), HashEmbedder())
    store.index(load_policy_dir("data/policies"))
    return store
