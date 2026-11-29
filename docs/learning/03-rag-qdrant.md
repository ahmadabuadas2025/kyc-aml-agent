# Stage 3: RAG over AML policies with Qdrant
# المرحلة 3: الاسترجاع المعزز (RAG) لسياسات مكافحة غسل الأموال باستخدام Qdrant

## The idea / الفكرة
An LLM does not know *your bank's* rules, and it may invent a threshold. RAG
(Retrieval-Augmented Generation) fixes this: first **retrieve** the relevant policy text,
then let the model **generate** an answer *only* from that text, with citations.

النموذج لا يعرف سياسات بنكك، وقد يخترع أرقاماً. الحل: نسترجع أولاً النص المناسب من السياسات،
ثم نطلب من النموذج أن يجيب منه فقط مع ذكر المصدر.

```
 INDEX (once)                                  ASK (every question)
 policies/*.md                                 "cash deposits under 10k?"
    | chunk by heading                              | embed
    v                                               v
 chunks --embed--> vectors --> Qdrant  <----- nearest neighbours (cosine)
                                  |                 |
                                  '---- top-k chunks with text + metadata
                                                    v
                                   Claude: answer ONLY from chunks + cite chunk_id
                                                    v
                                   guardrail: drop citations we did not retrieve
```

## Key concepts / المفاهيم الأساسية
| Concept | English | العربية |
|---|---|---|
| Chunking | Split docs into small pieces, one idea each | تقسيم المستند إلى أجزاء صغيرة كل جزء فكرة واحدة |
| Embedding | Text to a vector; close vectors = similar meaning | تحويل النص إلى متجه أرقام؛ المتجهات القريبة = معنى متشابه |
| Vector DB | Stores vectors, finds nearest ones fast | قاعدة بيانات تخزن المتجهات وتجد الأقرب بسرعة |
| Payload / filter | Metadata stored with a vector; narrow search by it | بيانات وصفية مع المتجه للتصفية |
| Grounding | Answer only from retrieved text | الإجابة من النص المسترجع فقط |
| Citation check | Verify the model cites real chunks | التحقق من أن المصادر المذكورة حقيقية |

## Where it is in the code
- `src/kyc_aml/rag/chunking.py`: heading-based chunking with overlap
- `src/kyc_aml/rag/embeddings.py`: `FastEmbedEmbedder` (real local model) and `HashEmbedder` (offline)
- `src/kyc_aml/rag/store.py`: Qdrant collection, upsert with deterministic ids, search with filter
- `src/kyc_aml/rag/answer.py`: grounded answer with citations and the citation guardrail
- API: `POST /policies/search` (retrieval only), `POST /policies/ask` (RAG)
- Policies: `data/policies/*.md` (synthetic)

## Try it
```bash
python -m kyc_aml.rag.index                     # EMBEDDER=fastembed in .env for real semantics
uvicorn kyc_aml.api.main:app --reload
# /docs -> POST /policies/search  {"question": "who decides to file a SAR?"}
# /docs -> POST /policies/ask     same question, now with an answer + citations
```
With Docker: `docker compose up -d qdrant` and set `QDRANT_URL=http://localhost:6333`,
then open the Qdrant dashboard at http://localhost:6333/dashboard.

## Practice tasks / تمارين
1. Compare `EMBEDDER=hash` and `EMBEDDER=fastembed` on the question "smurfing". Why does
   only the real model find "structuring"? (hint: hash = shared words only)
2. Add a policy file `05-pep.md` about politically exposed persons, re-index, and ask about it.
3. Change `max_chars` to 300 and see how answers change. Smaller is not always better.
4. Ask something the policies do not cover ("crypto rules?") and check `insufficient_context`.

## Read more
- Qdrant docs: concepts (collections, points, payload, filtering)
- FastEmbed (Qdrant) for local embeddings
- Anthropic docs: "Reduce hallucinations" and citations
