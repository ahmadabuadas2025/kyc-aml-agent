# Stage 0: Project skeleton and configuration
# المرحلة 0: هيكل المشروع والإعدادات

## The idea / الفكرة
Before any AI, a project needs a clean layout, settings that come from the environment,
and a first test. This makes the same code run on a laptop, in Docker and in the cloud.

قبل أي ذكاء اصطناعي يحتاج المشروع هيكلاً واضحاً، وإعدادات من متغيرات البيئة، وأول اختبار.
هكذا يعمل نفس الكود على جهازك وفي Docker وفي السحابة.

```
pyproject.toml  -> dependencies           .env  -> secrets & settings (never committed)
src/kyc_aml/    -> the package            tests/ -> pytest
config.py       -> Settings (pydantic-settings): env var -> typed field
api/main.py     -> FastAPI app, GET /health
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| src layout | Code lives in a package, imported the same way everywhere | الكود داخل حزمة |
| 12-factor config | Settings from environment, not hard-coded | الإعدادات من البيئة |
| Editable install | `pip install -e .` so code changes apply immediately | تثبيت قابل للتعديل |
| Smoke test | The smallest test proving the app starts | اختبار دخان بسيط |

## Practice / تمارين
1. Add a setting `APP_NAME` and return it from `/health`.
2. Break the health test on purpose and read pytest's output.
