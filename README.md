# KYC/AML Agent

Learning capstone: an AI compliance analyst for KYC/AML, built step by step.
See [docs/PLAN.md](docs/PLAN.md). **Synthetic data only.**

Status: Stage 0 (skeleton) and Stage 1 (Claude triage service) done.

## Run locally / التشغيل على جهازك

### 1. Prerequisites / المتطلبات
- Python **3.11 or newer** (`python --version`)
- Git
- An Anthropic API key from https://console.anthropic.com (optional: you can run without one using the fake LLM)

### 2. Get the code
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

### 7. Get updates later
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
  api/main.py   FastAPI endpoints
tests/          pytest
docs/PLAN.md    stages and architecture
```
