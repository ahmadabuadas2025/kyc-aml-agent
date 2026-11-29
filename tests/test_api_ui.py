from fastapi.testclient import TestClient

from kyc_aml.api.main import app

admin = TestClient(app, headers={"X-API-Key": "dev-admin-key"})


def test_learning_docs_served():
    idx = admin.get("/learning").json()
    assert any(d["slug"].startswith("05") for d in idx)
    assert "LangGraph" in admin.get("/learning/05-langgraph-workflow").text
    assert admin.get("/learning/..%2F..%2Fetc").status_code == 404


def test_mappings_listed():
    paths = [m["path"] for m in admin.get("/mappings").json()]
    assert any("demo-bank" in p for p in paths)


def test_approve_rejects_paths_outside_configs():
    r = admin.post("/mappings/approve", json={"path": "/etc/passwd"})
    assert r.status_code == 400
