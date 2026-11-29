# Stage 7: Evaluating agents + tracing with Langfuse
# المرحلة 7: تقييم الوكلاء والتتبع باستخدام Langfuse

## The idea / الفكرة
"It looked fine when I tried it" is not evidence. LLM output changes when you edit a
prompt, swap a model or change chunking. **Evals** are automatic tests for AI quality:
a fixed golden dataset, metrics, and pass/fail gates that run in CI. **Tracing** records
what actually happened inside each run, so when an eval fails you can see why.

"جرّبته وبدا جيداً" ليس دليلاً. التقييمات اختبارات آلية لجودة الذكاء الاصطناعي: بيانات ذهبية ثابتة،
ومقاييس، وبوابات نجاح/فشل في CI. والتتبع يسجل ما حدث فعلاً داخل كل تشغيل لنعرف سبب الفشل.

```
 golden datasets (evals/datasets/*.jsonl)
   triage.jsonl     txn -> expected risk                  -> accuracy
   policy_qa.jsonl  question -> relevant chunk ids        -> hit@k, MRR      (retrieval)
                             -> reference answer          -> LLM judge 1-5   (generation)
                                                          -> citation validity
                                                          -> Ragas faithfulness (optional)
        |
        v
 python -m kyc_aml.evals.run  -> reports/eval-latest.json -> gates -> exit 0 / 1 (CI)

 Tracing (Langfuse):  request ─┬─ span llm.triage (prompt, output, tokens, ms)
                               ├─ span rag.ask_policy (retrieved chunks)
                               └─ LangGraph nodes via callback, grouped by case id
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| Golden dataset | Inputs with known good outputs, kept under version control | بيانات ذهبية بنتائج صحيحة معروفة |
| Retrieval metrics | hit@k: right chunk in top k; MRR: how high it ranks | مقاييس الاسترجاع |
| LLM-as-judge | A model grades output with a rubric + reference | نموذج يقيّم بمعايير ومرجع |
| Faithfulness | Is every claim supported by the retrieved context? | الأمانة للسياق المسترجع |
| Gates | Minimum scores; CI fails below them | حدود دنيا تمنع الدمج إذا انخفضت الجودة |
| Trace / span | One request / one step inside it | تتبع الطلب وخطواته |
| Versions in reports | Which prompt/judge versions produced the scores | الإصدارات المرتبطة بالنتائج |

## Where it is in the code
- `evals/datasets/`: golden data (add cases whenever you find a bug!)
- `src/kyc_aml/evals/run.py`: the suite + gates + report
- `src/kyc_aml/evals/judge.py`: Claude judge with rubric, offline overlap judge
- `src/kyc_aml/tracing.py`: `@traced` decorator and LangGraph callback (no keys = no-op)
- API: `GET /evals/latest` (the UI's Evals page reads it)

## Try it
```bash
USE_FAKE_LLM=true python -m kyc_aml.evals.run          # free, deterministic baseline
python -m kyc_aml.evals.run                             # live: Claude triage + answers + judge
pip install -e ".[evals]" && python -m kyc_aml.evals.run --ragas
```
Tracing: create a free project at cloud.langfuse.com (or self-host with Docker), put the
keys in `.env`, run a case, open the Langfuse UI and click the trace.

## Practice tasks / تمارين
1. Run live evals, change `SYSTEM_PROMPT` in `llm.py` (make it sloppy), bump
   `PROMPT_VERSION` and run again. Did the gate catch it?
2. Add 4 more triage cases, including tricky ones (large but normal payroll).
3. Compare `EMBEDDER=hash` vs `fastembed` on hit@k and MRR.
4. Grade 5 answers yourself, then compare with the judge. Where do they disagree?

## Read more
- Anthropic docs: "Define success criteria" and "Create strong empirical evaluations"
- Ragas docs: metrics (faithfulness, context precision/recall)
- Langfuse docs: Python SDK, LangChain/LangGraph integration
