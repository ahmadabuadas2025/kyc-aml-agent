# Stage 2b: SQL connector and the schema-mapping agent
# المرحلة 2ب: موصل قواعد البيانات ووكيل ربط المخطط

## The idea / الفكرة
Writing a mapping for every new bank by hand is slow. An LLM is good at guessing that
`dc_flag=DEBIT` means outbound, but a wrong guess can hide money laundering. So the agent
only **proposes**; the proposal is validated, dry-run, and a human **approves** it.

كتابة خريطة لكل بنك يدوياً بطيئة. النموذج يخمّن جيداً لكن الخطأ مكلف، لذلك الوكيل يقترح فقط،
ثم يُتحقق من الاقتراح ويُجرّب، ثم يوافق عليه إنسان.

```
SQL table ─ SqlConnector ─> columns + samples ─> Claude (MappingProposal: field, confidence,
                                                           reason, open questions)
   ─> MappingConfig(draft)  check 1: schema (required fields)
   ─> dry run on all rows   check 2: how many map / reject
   ─> *.draft.yaml  ─ human approve ─> *.yaml (status: approved, approved_by, proposed_by)
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| SQLAlchemy | One API for Postgres, SQLite, ... | واجهة واحدة لقواعد البيانات |
| SQL injection | Never paste untrusted names into SQL | حقن SQL |
| Proposal, not action | Agent output needs checks and approval | الاقتراح وليس التنفيذ |
| Dry run | Test a change safely before using it | تجربة آمنة |
| Human in the loop | A person signs off | إنسان في الحلقة |

## Where it is
`connectors/sql_connector.py`, `mapping/agent.py`, `mapping/cli.py`, UI page "Bank onboarding".

## Practice / تمارين
1. Run `propose` with the real Claude and compare with the fake proposer.
2. Make a third synthetic bank with dates like `20261103` and see if the agent gets the format.
