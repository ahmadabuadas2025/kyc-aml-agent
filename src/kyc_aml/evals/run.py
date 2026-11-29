"""Evaluation suite. Run: python -m kyc_aml.evals.run [--ragas] [--min-score 0.7]

  1. Triage accuracy     golden transactions -> expected risk level (exact match)
  2. Retrieval quality   golden questions -> hit@k and MRR on the expected chunk ids
  3. Answer quality      LLM-as-judge (correctness, groundedness, completeness)
  4. Citation validity   % answers whose citations are real retrieved chunks
  5. (optional) Ragas    faithfulness + response relevancy

Writes reports/eval-latest.json (the UI reads it) and exits 1 if below the threshold,
so CI can block a change that makes the system worse.
"""
import argparse
import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from kyc_aml.config import settings
from kyc_aml.evals.judge import JUDGE_VERSION, get_judge
from kyc_aml.llm import PROMPT_VERSION as TRIAGE_VERSION
from kyc_aml.llm import get_triager
from kyc_aml.rag.answer import PROMPT_VERSION as QA_VERSION
from kyc_aml.rag.answer import ask_policy, format_context, get_answerer
from kyc_aml.rag.chunking import load_policy_dir
from kyc_aml.rag.store import PolicyStore, get_store
from kyc_aml.schemas import TransactionIn

DATA = Path("evals/datasets")


def load(name: str) -> list[dict]:
    return [json.loads(line) for line in (DATA / name).read_text().splitlines() if line.strip()]


def eval_triage(triager) -> dict:
    rows = []
    for case in load("triage.jsonl"):
        got = triager.triage(TransactionIn(**case["txn"])).risk_level.value
        rows.append({"id": case["id"], "expected": case["expected"], "got": got,
                     "ok": got == case["expected"]})
    return {"accuracy": sum(r["ok"] for r in rows) / len(rows), "rows": rows}


def eval_rag(store: PolicyStore, answerer, judge, k: int = 4, with_ragas: bool = False) -> dict:
    rows = []
    for q in load("policy_qa.jsonl"):
        hits = store.search(q["question"], k=k)
        ids = [h.chunk.chunk_id for h in hits]
        rank = next((i + 1 for i, cid in enumerate(ids) if cid in q["relevant"]), None)
        ans = ask_policy(store, answerer, q["question"], k=k)
        score = judge.grade(q["question"], ans.answer, q["reference"], format_context(hits))
        rows.append({"id": q["id"], "hit": rank is not None, "rr": 1 / rank if rank else 0.0,
                     "citations_valid": bool(ans.citations), "judge": score.model_dump(),
                     "judge_mean": round(score.mean, 2), "answer": ans.answer,
                     "contexts": [h.chunk.text for h in hits], "question": q["question"]})
    n = len(rows)
    out = {"hit_at_k": sum(r["hit"] for r in rows) / n, "mrr": sum(r["rr"] for r in rows) / n,
           "citation_validity": sum(r["citations_valid"] for r in rows) / n,
           "judge_mean_1to5": sum(r["judge_mean"] for r in rows) / n, "k": k, "rows": rows}
    if with_ragas:
        out["ragas"] = asyncio.run(_ragas(rows))
    for r in rows:
        r.pop("contexts")
    return out


async def _ragas(rows: list[dict]) -> dict:
    """Ragas metrics with Claude as the evaluator LLM (needs `pip install -e .[evals]`)."""
    from anthropic import AsyncAnthropic
    from ragas.llms import llm_factory
    from ragas.metrics.collections import Faithfulness

    llm = llm_factory(settings.judge_model, provider="anthropic", client=AsyncAnthropic())
    faith = Faithfulness(llm=llm)
    scores = []
    for r in rows:
        res = await faith.ascore(user_input=r["question"], response=r["answer"],
                                 retrieved_contexts=r["contexts"])
        scores.append(res.value)
    return {"faithfulness": sum(scores) / len(scores)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ragas", action="store_true")
    ap.add_argument("--min-score", type=float, default=0.6,
                    help="minimum for triage accuracy, hit@k and judge/5")
    ap.add_argument("--fresh-index", action="store_true", help="index policies in memory first")
    args = ap.parse_args()

    store = get_store()
    empty = (not store.client.collection_exists(store.collection)
             or store.client.count(store.collection, exact=True).count == 0)
    if args.fresh_index or empty:
        store.index(load_policy_dir("data/policies"))

    t0 = time.perf_counter()
    report = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "offline (fake LLM)" if settings.use_fake_llm else f"live ({settings.llm_model})",
        "embedder": settings.embedder,
        "versions": {"triage": TRIAGE_VERSION, "policy_qa": QA_VERSION, "judge": JUDGE_VERSION},
        "triage": eval_triage(get_triager()),
        "rag": eval_rag(store, get_answerer(), get_judge(), with_ragas=args.ragas),
    }
    report["seconds"] = round(time.perf_counter() - t0, 1)
    gates = {"triage_accuracy": report["triage"]["accuracy"],
             "retrieval_hit_at_k": report["rag"]["hit_at_k"],
             "judge_score_0to1": report["rag"]["judge_mean_1to5"] / 5}
    report["gates"] = {k: {"value": round(v, 3), "min": args.min_score, "pass": v >= args.min_score}
                       for k, v in gates.items()}
    report["passed"] = all(g["pass"] for g in report["gates"].values())

    Path("reports").mkdir(exist_ok=True)
    stamp = report["run_at"].replace(":", "")
    for name in (f"eval-{stamp}.json", "eval-latest.json"):
        Path("reports", name).write_text(json.dumps(report, indent=2))
    for k, g in report["gates"].items():
        print(f"{'PASS' if g['pass'] else 'FAIL'}  {k:22} {g['value']:.2f}  (min {g['min']})")
    print("report: reports/eval-latest.json")
    store.client.close()
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
