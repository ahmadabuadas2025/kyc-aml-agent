# KYC/AML Agent

Learning capstone: an AI compliance analyst for KYC/AML, built step by step.
See [docs/PLAN.md](docs/PLAN.md). **Synthetic data only.**

Status: Stages 0, 1, 2a and 2b done (skeleton, Claude triage, canonical model + CSV mapping, SQL connector + mapping agent).

## Run locally / التشغيل على جهازك

### 1. Prerequisites / المتطلبات
- Python **3.11 or newer** (`python --version`)
- Git
- An Anthropic API key from https://console.anthropic.com (optional: you can run without one using the fake LLM)

### 2. Get the code
On Windows/WSL, clone inside the Linux file system (e.g. `~/code`), not under `/mnt/c`: it is much faster
and avoids line-ending (CRLF) problems. The repo's `.gitattributes` keeps files as LF.
```bash
git clone https://github.com/ahmadabuadas2025/kyc-aml-agent.git
cd kyc-aml-agent
```

### 3. Create a virtual environment and install
macOS / Linux:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```
Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 4. Configure `.env`
```bash
cp .env.example .env        # Windows: copy .env.example .env
```
Then edit `.env`:
- With a key: set `ANTHROPIC_API_KEY=sk-ant-...` and keep `USE_FAKE_LLM=false`
- Without a key: set `USE_FAKE_LLM=true` (simple rules instead of Claude, free)

`.env` is in `.gitignore`. Never commit your key.

### 5. Run the tests
```bash
pytest -v
ruff check .
```
Tests always use the fake LLM, so they cost nothing.

### 6. Start the API
```bash
uvicorn kyc_aml.api.main:app --reload
```
Open http://127.0.0.1:8000/docs for the interactive Swagger page, then try `POST /triage` with:
```json
{
  "transaction_id": "T-1",
  "customer_name": "Test Customer",
  "amount": 9500,
  "currency": "USD",
  "origin_country": "US",
  "destination_country": "AE",
  "channel": "wire",
  "note": "consulting fee"
}
```
Or from a terminal:
```bash
curl -X POST http://127.0.0.1:8000/triage -H "Content-Type: application/json" \
  -d '{"transaction_id":"T-1","customer_name":"Test Customer","amount":9500,"currency":"USD","origin_country":"US","destination_country":"AE","channel":"wire"}'
```

### 7. Map a bank file into the standard model (Stage 2a)
```bash
python scripts/make_synthetic_data.py      # makes data/synthetic/demo_bank_transactions.csv
python -m kyc_aml.ingest data/synthetic/demo_bank_transactions.csv configs/tenants/demo-bank/transactions.v1.yaml
```
You should see `24 ok, 2 rejected`. The 2 rejected rows are deliberate.

### 8. Let the mapping agent onboard a new bank (Stage 2b)
"Gulf Bank" uses different columns and codes. The agent drafts the mapping, you approve it.
```bash
# Option A, no database needed: SQLite file
python scripts/make_gulf_bank_db.py
python -m kyc_aml.mapping.cli propose gulf-bank sqlite:///data/synthetic/gulf_bank.db gulf_txn

# Option B, real Postgres (needs Docker Desktop with WSL integration on)
docker compose up -d
python scripts/make_gulf_bank_db.py postgresql+psycopg://kyc:kyc@localhost:5432/kyc
python -m kyc_aml.mapping.cli propose gulf-bank postgresql+psycopg://kyc:kyc@localhost:5432/kyc gulf_txn

# Then read the draft YAML, edit it if needed, and approve:
python -m kyc_aml.mapping.cli approve configs/tenants/gulf-bank/transactions.v1.draft.yaml --by <your name>
```
With `USE_FAKE_LLM=true` a simple keyword matcher drafts the mapping. With an API key, Claude does it
and also maps the wire/card detail columns.

### 9. The web app (Stage 9)
```bash
python -m kyc_aml.seed                          # demo data, alerts, policy index
uvicorn kyc_aml.api.main:app --reload           # terminal 1
cd web && npm install && npm run dev            # terminal 2 (Node 20+), open http://localhost:5173
```
Pick a user at the top right (analyst, officer, admin, auditor) and toggle **Learning mode**.
Guides for every stage are in `docs/learning/` and inside the app under **Learn**.

### 10. Everything in Docker (Stage 10)
```bash
docker compose up --build
docker compose run --rm api python -m kyc_aml.seed     # first time only
```
Open http://localhost:8080. CI runs on every pull request (`.github/workflows/ci.yml`).
Cloud deployment options: [docs/deploy.md](docs/deploy.md).

### 11. Two banks on one platform (Stage 11, multi-tenancy)
Each bank is a **tenant** with its own folder `configs/tenants/<id>/` (tenant.yaml, mappings,
policies). Demo Bank is ready; Gulf Bank starts un-onboarded on purpose:
```bash
python -m kyc_aml.seed                      # loads demo-bank, says "onboard gulf-bank first"
# In the app as adass (admin): Bank onboarding > Propose mapping > Approve > Ingest gulf-bank now
# or in a terminal:
python -m kyc_aml.mapping.cli propose gulf-bank sqlite:///data/synthetic/gulf_bank.db gulf_txn
python -m kyc_aml.mapping.cli approve configs/tenants/gulf-bank/transactions.v1.draft.yaml --by adass
python -m kyc_aml.tenancy.ingest gulf-bank
```
Then switch the tenant at the top of the app. Log in as `ana.analyst`: she only belongs to
demo-bank, so Gulf Bank is not offered and the API answers 403.
Upgrading from an earlier stage? Delete `data/kyc.db`, `data/checkpoints.db` and `data/qdrant`
once and re-run the seed (the tables gained a tenant column).

### 12. Get updates later
```bash
git pull
pip install -e ".[dev]"   # in case new packages were added
```

## Layout
```
src/kyc_aml/
  config.py     settings from .env
  schemas.py    Pydantic input/output contracts
  llm.py        Claude triager + fake triager
  domain/       canonical model + reference code sets
  connectors/   read raw rows (CSV, SQL: Postgres/SQLite)
  mapping/      per-bank mapping config, mapper, mapping agent, approve CLI
  ingest.py     CLI: file -> canonical transactions
configs/tenants/  one folder per bank, versioned YAML mappings
scripts/        synthetic data generator
  api/main.py   FastAPI endpoints
tests/          pytest
docs/PLAN.md    stages and architecture
```
