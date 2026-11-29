# Stage 10: Docker, CI and deployment
# المرحلة 10: الحاويات والتكامل المستمر والنشر

## The idea / الفكرة
"It works on my machine" is not production. **Containers** package the app with its exact
dependencies. **CI** (GitHub Actions) runs lint, tests, eval gates and builds on every pull
request, so quality cannot silently drop. **Deployment** runs the same containers in the cloud.

"يعمل على جهازي" ليس بيئة إنتاج. الحاويات تحزم التطبيق مع اعتمادياته، والتكامل المستمر يشغّل
الفحص والاختبارات وبوابات التقييم عند كل طلب دمج، والنشر يشغّل نفس الحاويات في السحابة.

```
 Pull request ──> GitHub Actions
                   backend: ruff ─> pytest ─> offline eval gates ─> report artifact
                   web:     npm ci ─> build
                   docker:  build api + web images
                   (manual) live evals with the ANTHROPIC_API_KEY secret
 merge ──> images ──> cloud

 docker compose:  web (nginx :8080) ──/api──> api (:8000) ──> postgres, qdrant
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| Image / container | Frozen app + deps / a running copy | صورة وحاوية |
| Layer caching | Install deps before copying code = fast rebuilds | التخزين المؤقت للطبقات |
| Non-root user | Limit damage if the app is compromised | مستخدم بلا صلاحيات جذر |
| Health check | Platform restarts unhealthy containers | فحص الصحة |
| CI gates | Merge blocked if tests or evals fail | بوابات الجودة |
| Secrets | Injected at runtime, never in git or images | الأسرار خارج الكود |
| Offline vs live evals | Free deterministic checks on every PR; paid live run on demand | تقييم مجاني دائم وتقييم حي عند الطلب |

## Try it
```bash
cp .env.example .env
docker compose up --build                       # needs Docker Desktop (WSL integration on)
docker compose run --rm api python -m kyc_aml.seed
# open http://localhost:8080
```
On GitHub: open the **Actions** tab on any pull request. To run live evals, add the secret
`ANTHROPIC_API_KEY` in Settings → Secrets → Actions, then run the workflow manually with
"live_evals" ticked.

Cloud options are in [docs/deploy.md](../deploy.md).

## Practice / تمارين
1. Make a test fail on purpose in a branch and watch CI block the PR.
2. Raise `--min-score` until the offline gate fails. What would you improve first?
3. Build with `--build-arg PRELOAD_EMBEDDINGS=true` and compare image size.
