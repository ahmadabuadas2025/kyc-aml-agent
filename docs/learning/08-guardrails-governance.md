# Stage 8: Guardrails and governance
# المرحلة 8: الضوابط الوقائية والحوكمة

## The idea / الفكرة
A compliance AI must be **safe** (no data leaks, can't be tricked) and **accountable**
(who did what, with which model, and can it be proven). Guardrails are checks around the
model; governance is the rules around the people and the process.

نظام امتثال بالذكاء الاصطناعي يجب أن يكون آمناً (لا تسريب بيانات ولا خداع) وقابلاً للمساءلة
(من فعل ماذا، وبأي نموذج، مع إثبات ذلك). الضوابط فحوص حول النموذج، والحوكمة قواعد حول الأشخاص والعملية.

```
 INPUT guardrails             MODEL                 OUTPUT guardrails            GOVERNANCE
 ─────────────────            ─────                 ─────────────────            ──────────
 PII masking  ───────────>  Claude  ─────────>  Pydantic schema            RBAC (X-API-Key roles)
 (PERSON_1, IBAN_1)         sees tokens,           business rules:            four-eyes rule
 injection screen            never real PII        high risk => red flags     hash-chained audit log
 (flag + neutralize)                               no close on sanctions hit  prompt registry (hash)
 <data> tags + "data, not instructions"            citations must be real     human final decision
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| PII masking | Replace personal data with tokens before the LLM | إخفاء البيانات الشخصية قبل إرسالها للنموذج |
| Prompt injection | Untrusted text trying to give the model orders | نص غير موثوق يحاول إعطاء أوامر للنموذج |
| Defence in depth | Many layers, none trusted alone | دفاع متعدد الطبقات |
| Output validation | Schema + business rules on every answer | التحقق من المخرجات بقالب وقواعد عمل |
| RBAC | Permissions by role | صلاحيات حسب الدور |
| Segregation of duties (four eyes) | The starter cannot be the decider | فصل المهام: من بدأ لا يقرر |
| Tamper-evident audit | Hash chain detects edits/deletes | سجل تدقيق يكشف التلاعب |
| Prompt versioning | Prove which exact prompt made a decision | إثبات النسخة الدقيقة من التعليمات |

## Where it is in the code
- `guardrails/pii.py`: reversible `Masker` (names, emails, IBAN, cards with Luhn, SSN, phone)
- `guardrails/injection.py`: regex screen + `neutralize()`
- `guardrails/output.py`: triage and report business rules (BLOCKING sanctions rule)
- `governance/rbac.py` + `configs/users.yaml`: roles, permissions, dev API keys
- `governance/audit.py`: hash-chained audit log + `verify()`
- `governance/prompts.py`: prompt registry
- Wired into: `llm.py`, `workflow/report.py`, `workflow/graph.py`, `workflow/service.py`, API
- API: `GET /me`, `GET /audit`, `GET /audit/verify`, `GET /governance/prompts`

## Try it
In `/docs` click **Authorize** and paste a key from `configs/users.yaml`.
1. As `dev-analyst-key`: start a case. Then try to decide it: 403 (analyst can't decide).
2. As `dev-officer-key`: decide it. Check `GET /audit` (as admin or auditor).
3. Start the wire case (counterparty is a potential sanctions match) and approve a
   "close": the blocking guardrail escalates it instead.
4. Edit a row in the audit table (sqlite3 data/kyc.db) and call `/audit/verify`.

## Practice tasks / تمارين
1. Add a PII pattern for passport numbers and a test.
2. Write 5 injection attempts that the regex misses. How would a classifier help?
3. Add a role `mlro` who alone can mark a case "SAR filed".
4. Add the model name and prompt hash to every audit `details`.

## Read more
- OWASP Top 10 for LLM Applications (prompt injection, sensitive data disclosure)
- NIST AI Risk Management Framework; EU AI Act basics (high-risk systems, human oversight)
- Anthropic docs: "Mitigate jailbreaks and prompt injections"
