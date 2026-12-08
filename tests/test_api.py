from fastapi.testclient import TestClient
from mandate.server import create_app


def make_client():
    return TestClient(create_app(precompute=False))


def test_meta_lists_merchants():
    client = make_client()
    r = client.get("/api/meta")
    assert r.status_code == 200
    assert len(r.json()["merchants"]) == 10


def test_create_mandate_and_attempt_transaction():
    client = make_client()
    mandate = client.post("/api/mandate", json={
        "max_total_amount": 2000, "allowed_merchant_ids": [], "allowed_categories": ["groceries"], "valid_for_hours": 12,
    }).json()
    r = client.post(f"/api/mandate/{mandate['mandate_id']}/transaction",
                     json={"merchant_id": "m_green_mart", "amount": 500, "category": "groceries"})
    assert r.status_code == 200
    body = r.json()
    assert body["approved"] is True
    assert len(body["checks"]) == 6


def test_unknown_mandate_transaction_is_404():
    client = make_client()
    r = client.post("/api/mandate/does-not-exist/transaction", json={"merchant_id": "m_green_mart", "amount": 100, "category": "groceries"})
    assert r.status_code == 404


def test_prompt_injection_demo_endpoint():
    client = make_client()
    r = client.get("/api/demo/prompt_injection")
    assert r.status_code == 200
    body = r.json()
    assert body["legitimate_purchase"]["result"]["approved"] is True
    assert body["injected_attempt"]["result"]["approved"] is False
    assert body["chain_valid"]["valid"] is True


def test_audit_endpoint_and_tamper_detection():
    client = make_client()
    client.get("/api/demo/prompt_injection")  # populates the shared audit log with 2 entries
    before = client.get("/api/audit").json()
    assert before["chain_status"]["valid"] is True

    client.post("/api/audit/tamper?entry_id=0&new_amount=999999")
    after = client.get("/api/audit").json()
    assert after["chain_status"]["valid"] is False


def test_sweep_endpoint():
    client = make_client()
    r = client.get("/api/sweep")
    assert r.status_code == 200
    body = r.json()
    assert body["labeled_cases"]["accuracy_pct"] == 100.0
