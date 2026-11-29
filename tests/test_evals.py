from kyc_aml.evals.judge import OverlapJudge
from kyc_aml.evals.run import eval_rag, eval_triage
from kyc_aml.llm import FakeTriager
from kyc_aml.rag.answer import FakeAnswerer


def test_triage_eval_runs():
    r = eval_triage(FakeTriager())
    assert 0 <= r["accuracy"] <= 1 and len(r["rows"]) == 6


def test_rag_eval_metrics(policy_store):
    r = eval_rag(policy_store, FakeAnswerer(), OverlapJudge())
    assert r["hit_at_k"] >= 0.5  # even the hash embedder should find most rules
    assert r["citation_validity"] == 1.0


def test_overlap_judge_prefers_correct_answer():
    j = OverlapJudge()
    ctx = "Only the Compliance Officer may file a SAR within 30 calendar days."
    good = j.grade("q", "The Compliance Officer, within 30 calendar days", ctx, ctx)
    bad = j.grade("q", "Any analyst can do it whenever", ctx, ctx)
    assert good.mean > bad.mean
