# Stage 11: Multi-tenancy (many banks, one platform)
# المرحلة 11: تعدد العملاء (عدة بنوك على منصة واحدة)

## The idea / الفكرة
A SaaS serves many customers (here: banks) from one deployment. Each bank is a **tenant**.
Two rules matter more than anything else:
1. **Isolation**: a Gulf Bank user, agent, tool or search must never see Demo Bank data.
2. **Configuration, not code**: a new bank is onboarded by adding config (connector, mapping,
   thresholds, policies), never by changing Python.

المنصة السحابية تخدم عدة بنوك من نشر واحد، وكل بنك "مستأجر". القاعدتان الأهم:
العزل (لا يرى بنك بيانات بنك آخر أبداً)، والإعداد بدل الكود (إضافة بنك جديد = ملفات إعداد فقط).

```
                    X-API-Key (who)  +  X-Tenant-Id (which bank)
 browser ──────────────────────────────────────────────> API
                                                          │ current_tenant(): tenant exists?
                                                          │ user.in_tenant()? else 403
                                                          ▼
          ┌──────────── CaseService(tenant) ── KycTools(tenant) ── SQL: WHERE tenant_id = ?
          │             LangGraph thread_id = "<tenant>/<case>"
          │             Qdrant filter: tenant_id IN (<tenant>, "global")
          ▼
 configs/tenants/
   demo-bank/  tenant.yaml (csv connector, wire 25k)  transactions.v1.yaml
   gulf-bank/  tenant.yaml (sql connector, wire 20k)  policies/gulf-remittances.md
               (no approved mapping yet → onboarding exercise)
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| Tenant | One customer organisation of the SaaS | المستأجر: عميل مؤسسي واحد |
| Pool model | Shared tables, every row has `tenant_id`, every query filters on it (used here) | جداول مشتركة مع عمود المستأجر |
| Silo model | Separate schema or database per tenant: stronger isolation, more ops work | قاعدة بيانات مستقلة لكل مستأجر |
| Tenant context | Resolved once per request (header/JWT claim), passed down to every layer | سياق المستأجر يُحدَّد مرة لكل طلب |
| Composite key | `(tenant_id, alert_id)`: two banks may reuse the same ids safely | مفتاح مركّب |
| Tenant-scoped RAG | Payload filter so a bank only retrieves its own + global policies | بحث متجهي مقيّد بالمستأجر |
| Plugin connectors | `tenant.yaml` names a connector type; new types come from entry points | موصلات كإضافات |
| Per-tenant config | Thresholds, LLM effort, policies differ per bank | إعدادات خاصة لكل بنك |

## Where it is in the code / أين في الكود
- `src/kyc_aml/tenancy/config.py`: TenantConfig, `load_tenants()`, `latest_approved_mapping()`.
- `src/kyc_aml/tenancy/ingest.py`: one generic pipeline for every bank (connector → mapping → rules).
- `src/kyc_aml/connectors/registry.py`: built-in + entry-point connector plugins.
- `src/kyc_aml/api/main.py`: `current_tenant()` dependency, `GET /tenants`, `POST /tenants/{id}/ingest`.
- `src/kyc_aml/workflow/service.py`: one CaseService per tenant, thread ids prefixed with the tenant.
- `src/kyc_aml/rag/store.py`: `search(..., tenant_id=)` with a `MatchAny` filter.
- `tests/test_tenancy.py`: the isolation proofs. Read these first.

## Try it / جرّب
1. `python -m kyc_aml.seed`: demo-bank loads, gulf-bank is skipped.
2. In the app as **adass**: Bank onboarding → Propose → Approve → Ingest gulf-bank now.
3. Switch the tenant at the top: the dashboard numbers, alerts and policy answers change.
4. Ask the policy assistant "family support remittance" in both tenants: only Gulf Bank cites `gulf-remittances`.
5. Switch the user to **ana.analyst**: only Demo Bank is offered. Try
   `curl -H "X-API-Key: dev-analyst-key" -H "X-Tenant-Id: gulf-bank" localhost:8000/alerts` → 403.

## Practice / تمارين
1. Add a third tenant `nile-bank` with a CSV connector and `large_wire_threshold: 10000`. No Python changes allowed.
2. Write a test proving a case started in gulf-bank returns 404 when read with the demo-bank header.
3. Write a tiny connector plugin package (e.g. JSON lines) and register it with an entry point.
4. Design question: when would you move a bank from the pool model to the silo model? (regulation, data residency, noisy neighbour, contract)

## What to read / ماذا تقرأ
- AWS "SaaS Tenant Isolation Strategies" whitepaper (pool vs silo vs bridge).
- Qdrant docs: "Multitenancy" (payload-based partitioning).
- Python packaging docs: "Creating and discovering plugins" (entry points).
- Microsoft Learn: "Architect multitenant solutions on Azure" (useful for AI-102 too).
