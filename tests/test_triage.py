from fastapi.testclient import TestClient

from kyc_aml.api.main import app
from kyc_aml.llm import FakeTriager, get_triager

# Dependency override: swap the real Claude triager for the fake one. No API key, no cost.
app.dependency_overrides[get_triager] = FakeTriager
client = TestClient(app, headers={"X-API-Key": "dev-analyst-key"})

BASE = {
    "transaction_id": "T-1",
    "customer_name": "Test Customer",
    "amount": 9500,
    "currency": "USD",
    "origin_country": "US",
    "destination_country": "AE",
    "channel": "wire",
}


def test_structuring_cross_border_is_high():
    r = client.post("/triage", json=BASE)
    assert r.status_code == 200
    body = r.json()
    assert body["risk_level"] == "high"
    assert body["recommend_case"] is True


def test_small_domestic_is_low():
    r = client.post("/triage", json={**BASE, "amount": 50, "destination_country": "US"})
    assert r.json()["risk_level"] == "low"


def test_bad_input_rejected():
    # Pydantic validation: negative amount and a 4-letter currency are refused before any LLM call
    r = client.post("/triage", json={**BASE, "amount": -5, "currency": "USDX"})
    assert r.status_code == 422


def test_triage_requires_api_key():
    assert TestClient(app).post("/triage", json=BASE).status_code == 401
