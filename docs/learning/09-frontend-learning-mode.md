# Stage 9: Web frontend with learning mode
# المرحلة 9: واجهة الويب مع وضع التعلّم

## The idea / الفكرة
Compliance officers do not use Swagger. The web app gives each role the screens it needs,
and **learning mode** explains, next to every screen, which part of the system ran,
with the trace, prompt versions and a link to the guide.

موظفو الامتثال لا يستخدمون Swagger. الواجهة تعطي كل دور الشاشات التي يحتاجها، ووضع التعلّم يشرح
بجانب كل شاشة أي جزء من النظام عمل، مع التتبع وإصدارات التعليمات ورابط للدليل.

```
Browser (React + Vite + Tailwind)  ── /api/* ──> Vite proxy ──> FastAPI :8000
  Dashboard        GET /stats
  Transactions     GET /transactions
  Alerts & cases   GET /alerts, GET /cases, POST /cases?alert_id=
  Case review      GET /cases/{id}  (events = learning-mode trace), POST /cases/{id}/decision
  Bank onboarding  GET /mappings, POST /mappings/propose, POST /mappings/approve
  Policy assistant POST /policies/search + /policies/ask
  Evals            GET /evals/latest
  Audit log        GET /audit, GET /audit/verify
  Learn            GET /learning, GET /learning/{slug}, GET /workflow/graph (Mermaid)
User picker -> X-API-Key header -> RBAC decides what each role may do
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| SPA | One page app, data via JSON API | تطبيق صفحة واحدة |
| Dev proxy | UI and API on one origin in dev, no CORS pain | وسيط التطوير |
| Explainability UI | Show the trace, not just the answer | واجهة قابلة للتفسير |
| Role-aware UI | Same app, different powers per role | واجهة حسب الدور |

## Run it
```bash
# terminal 1 (backend)
python -m kyc_aml.seed && uvicorn kyc_aml.api.main:app --reload
# terminal 2 (frontend, needs Node 20+)
cd web && npm install && npm run dev      # open http://localhost:5173
```
Walkthrough: as **ana.analyst** start a case from *Alerts & cases*; switch to
**omar.officer** and decide it; as **adass (admin)** onboard Gulf Bank; as
**aya.auditor** verify the audit chain. Toggle learning mode at the top right.

## Practice / تمارين
1. Add a "Customers" page using a new `GET /customers` endpoint.
2. In the case page, show `findings.tool_calls` inputs when you hover a tool chip.
3. Add a dark theme using the `@theme` tokens in `src/index.css`.
