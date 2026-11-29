# Build plan / خطة البناء

**Goal / الهدف:** an AI KYC/AML compliance analyst, built as a SaaS, one small stage at a time.
محلل امتثال KYC/AML بالذكاء الاصطناعي، كمنصة SaaS، نبنيه مرحلة صغيرة في كل مرة.

Every stage follows the same loop / كل مرحلة تتبع نفس الحلقة:

```
 Explain (EN + AR)  ->  Build  ->  Run & test  ->  Summary  ->  You say "next"
 شرح المفهوم        ->  بناء   ->  تشغيل واختبار ->  ملخص     ->  تقول "التالي"
```

## Architecture (target) / المعمارية المستهدفة

```
           Bank data (CSV / Postgres)            AML policies (PDF/MD)
                     |                                    |
            [Connectors + Mapping agent]            [RAG: Qdrant]
                     |                                    |
                     v                                    v
              Canonical data model  <---- tools ---- Agent SDK tool agents
                     |                               (txn lookup, sanctions, MCP)
                     v                                    ^
   FastAPI  ->  LangGraph case workflow  ---------------- |
                 1. detect alert                          |
                 2. investigate  ---> CrewAI team (analyst, risk, report writer)
                 3. draft report
                 4. HUMAN APPROVAL (officer)   <- interrupt + checkpoint
                 5. close / escalate (audit log)
                     |
     Cross-cutting: Langfuse tracing, Ragas + LLM-judge evals,
                    guardrails (PII mask, injection defense, Pydantic),
                    governance (RBAC, audit, prompt versions)
```

## Stages / المراحل

| # | Stage | What you learn / ماذا ستتعلم |
|---|-------|------------------------------|
| 0 | Repo skeleton + plan | Python project layout, config from env, first test / هيكل المشروع والإعدادات وأول اختبار |
| 1 | LLM service in FastAPI | Calling Claude, prompts, structured output / استدعاء النموذج والمخرجات المنظمة |
| 2 | Data model + connectors + mapping agent | Canonical model, Pydantic, schema mapping with human approval / نموذج بيانات موحد وربط الحقول |
| 3 | RAG on Qdrant | Embeddings, chunking, vector search, citations / التضمين والبحث المتجهي |
| 4 | Tools + Agent SDK | Tool calling, MCP servers, agent loop / الأدوات وبروتوكول MCP |
| 5 | LangGraph workflow | State, nodes, edges, checkpoints, human-in-the-loop / سير العمل والموافقة البشرية |
| 6 | CrewAI investigation team | Multi-agent roles and tasks / فريق وكلاء متعدد |
| 7 | Evals + tracing | Ragas, LLM-as-judge, Langfuse / التقييم والتتبع |
| 8 | Guardrails + governance | PII masking, prompt injection, RBAC, audit log / الحماية والحوكمة |
| 9 | Web app + learning mode | React UI, every screen explains which component ran / واجهة ويب مع وضع التعلّم |
| 10 | Docker, CI, deploy | Containers, GitHub Actions running evals, cloud / الحاويات والنشر |
| 11 | Multi-tenancy | Tenant registry, isolation, connectors as plugins / تعدد العملاء والعزل |

Each stage has a learning guide in `docs/learning/` (EN + AR, diagram, what to read, practice).
كل مرحلة لها دليل تعلّم في `docs/learning/`.

**MVP = stages 0 to 8:** one tenant, CSV + Postgres, one workflow
(transaction monitoring -> case report -> officer approval), synthetic data only.
الحد الأدنى للمنتج: عميل واحد، سير عمل واحد، بيانات اصطناعية فقط.
