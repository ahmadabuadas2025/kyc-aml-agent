from fastapi.testclient import TestClient

from kyc_aml.api.main import app
from kyc_aml.rag.answer import Citation, FakeAnswerer, PolicyAnswer, ask_policy, get_answerer
from kyc_aml.rag.chunking import chunk_markdown
from kyc_aml.rag.store import get_store


def test_chunking_keeps_sections_and_ids():
    md = "# T\n\n## A\nalpha text\n\n## B\n" + "beta " * 400
    chunks = chunk_markdown("doc", md, max_chars=500, overlap=50)
    assert chunks[0].section == "A" and chunks[0].doc_title == "T"
    assert len({c.chunk_id for c in chunks}) == len(chunks)
    assert len(chunks) > 2  # long section B was split


def test_structuring_question_finds_threshold_rule(policy_store):
    hits = policy_store.search("cash deposits just under 10,000 structuring alert", k=3)
    assert any("Transaction monitoring" in h.chunk.section for h in hits)


def test_filter_by_document(policy_store):
    hits = policy_store.search("purpose of payment", k=5, doc_id="02-wire-transfers")
    assert hits and all(h.chunk.doc_id == "02-wire-transfers" for h in hits)


def test_reindex_does_not_duplicate(policy_store):
    before = policy_store.client.count(policy_store.collection).count
    from kyc_aml.rag.chunking import load_policy_dir
    policy_store.index(load_policy_dir("data/policies"))
    assert policy_store.client.count(policy_store.collection).count == before


class HallucinatingAnswerer:
    def answer(self, question, hits):
        return PolicyAnswer(answer="x", citations=[Citation(chunk_id="made-up#9", quote="q")],
                            insufficient_context=False)


def test_fake_citations_are_removed(policy_store):
    r = ask_policy(policy_store, HallucinatingAnswerer(), "who can file a SAR?")
    assert r.citations == [] and r.insufficient_context is True


def test_api_ask(policy_store):
    app.dependency_overrides[get_store] = lambda: policy_store
    app.dependency_overrides[get_answerer] = FakeAnswerer
    r = TestClient(app, headers={"X-API-Key": "dev-analyst-key"}).post("/policies/ask", json={"question": "Who may decide to file a SAR?"})
    app.dependency_overrides.pop(get_store)
    app.dependency_overrides.pop(get_answerer)
    assert r.status_code == 200 and r.json()["citations"]
