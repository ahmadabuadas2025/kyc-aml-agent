# Stage 5: LangGraph case workflow with human approval
# المرحلة 5: سير عمل الحالات باستخدام LangGraph مع موافقة بشرية

## The idea / الفكرة
An alert must go through fixed, auditable steps, and a human must decide at the end.
A single "do everything" agent is hard to control. **LangGraph** lets us draw the process
as a **graph**: nodes are steps, edges are the order, conditional edges are decisions.
The graph's **state** is saved after every step (a *checkpoint*), so a case can pause for
days waiting for an officer, then continue exactly where it stopped.

التنبيه يجب أن يمر بخطوات ثابتة قابلة للتدقيق، والقرار النهائي لإنسان. LangGraph يرسم العملية كمخطط:
العُقد خطوات، والحواف ترتيب، والحواف الشرطية قرارات. تُحفظ الحالة بعد كل خطوة، فتتوقف الحالة أياماً
بانتظار الموظف ثم تكمل من نفس النقطة.

```
 START -> load_context -> triage --low--------------------┐
                             | medium/high                |
                             v                            v
                         investigate ---------------> policy_check -> draft_report
                                                                          |
                                ┌──── request_changes (comments) ─────────┤
                                v                                         v
                           draft_report                            human_review  ⏸ interrupt()
                                                                          | approve / reject
                                                                          v
                                                                       finalize -> END
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| State | A typed dict every node reads and updates | الحالة: قاموس تقرؤه وتحدثه كل عقدة |
| Node | A Python function: state in, partial update out | العقدة: دالة تأخذ الحالة وتعيد تحديثاً |
| Conditional edge | Pick the next node from the state | حافة شرطية: اختيار الخطوة التالية |
| Reducer | How updates merge (`events` uses add = append) | طريقة دمج التحديثات |
| Checkpointer | Saves state per thread (SQLite / Postgres) | حفظ الحالة لكل حالة |
| interrupt / Command(resume) | Pause for a human, resume with their answer | الإيقاف بانتظار إنسان ثم الاستئناف |
| Thread id | One per case, so cases never mix | معرّف لكل حالة |

## Why a workflow and not one big agent? / لماذا سير عمل؟
- Predictable order, the same every time (auditors like this)
- Each step is testable on its own
- The LLM is used inside steps, where it adds value, not to decide the whole process
- Human approval is built in and cannot be skipped

## Where it is in the code
- `workflow/graph.py`: state, nodes, edges, `interrupt()`, checkpointer factory
- `workflow/report.py`: structured case report (Claude) + offline template writer
- `workflow/service.py`: start / get / decide, one LangGraph thread per case
- API: `GET /alerts`, `POST /cases?alert_id=...`, `GET /cases/{id}`,
  `POST /cases/{id}/decision`, `GET /workflow/graph` (Mermaid)

## Try it
```bash
python -m kyc_aml.seed
uvicorn kyc_aml.api.main:app --reload
# /docs: GET /alerts -> copy an alert_id -> POST /cases -> status "awaiting_review"
# POST /cases/{case_id}/decision {"action":"request_changes","officer":"adass","comment":"add dates"}
# -> the report is rewritten and waits again. Then {"action":"approve","officer":"adass"}
# GET /workflow/graph -> paste into https://mermaid.live to see the graph
```
Stop the server while a case waits, start it again: the case is still there (checkpointer).

## Practice tasks / تمارين
1. Add a node `sanctions_gate` right after `load_context`: if any counterparty has a
   potential sanctions match, skip triage and go straight to `draft_report` with
   "escalate" (policy 03 §4 says sanctions hits are never normal alerts).
2. Add a 4th decision `escalate_to_mlro` and handle it in `finalize`.
3. Print `graph.get_state_history(...)` for a case and look at every checkpoint.
4. Switch `CHECKPOINT_URL` to the Postgres URL and verify cases survive a restart.

## Read more
- LangGraph docs: Graph API, persistence (checkpointers), human-in-the-loop (interrupt)
- LangGraph Academy (free course)
