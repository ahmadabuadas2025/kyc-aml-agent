# Stage 1: An LLM as a service with structured output
# المرحلة 1: النموذج اللغوي كخدمة بمخرجات منظمة

## The idea / الفكرة
Free text from an LLM is hard for code to use. With **structured output** we give Claude a
Pydantic schema and the API guarantees the reply matches it. The app talks to a small
**interface** (`Triager`), so tests can swap in a fake with no cost or network.

النص الحر صعب على الكود. مع المخرجات المنظمة نعطي Claude قالب Pydantic ويلتزم الرد به.
والتطبيق يتعامل مع واجهة صغيرة، فنستبدلها بنسخة وهمية في الاختبارات.

```
POST /triage {txn} -> Pydantic validates input (422 if bad, no LLM cost)
                   -> Triager ── ClaudeTriager: messages.parse(output_format=TriageResult)
                              └─ FakeTriager: simple rules
                   -> {risk_level, red_flags, reasoning, recommend_case}
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| System prompt | Standing instructions for the model's role | تعليمات النظام |
| Structured output | Reply forced into a JSON schema | مخرجات بقالب JSON |
| Dependency injection | Swap implementations without changing callers | حقن الاعتماديات |
| Effort | How hard the model thinks (low/medium/high) | مستوى التفكير |
| Prompt version | A label to trace which prompt produced a result | إصدار التعليمات |

## Where it is
`schemas.py`, `llm.py`, `api/main.py` (`POST /triage`). Model: `claude-opus-5-5` (`LLM_MODEL`).

## Practice / تمارين
1. Add a FakeTriager rule for cash above 5,000 and a test.
2. Add a field `confidence: float` to `TriageResult` and see it appear in the reply.
