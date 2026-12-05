"""API tests using FastAPI TestClient."""

from fastapi.testclient import TestClient


def test_healthz_endpoint(client: TestClient) -> None:
    res = client.get("/healthz")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["documents_count"] > 0
    assert data["chunks_count"] > 0
    assert "SAMPLE" in data["sample_data_notice"]


def test_list_docs_endpoint(client: TestClient) -> None:
    res = client.get("/api/kb/docs")
    assert res.status_code == 200
    data = res.json()
    assert len(data["documents"]) > 0
    assert data["total_chunks"] > 0


def test_ask_endpoint_grounded(client: TestClient) -> None:
    res = client.post("/api/ask", json={"question": "What is the standard tolerance?"})
    assert res.status_code == 200
    data = res.json()
    assert len(data["answer"]) > 0
    assert len(data["citations"]) > 0
    assert data["confidence"] in ("high", "medium")


def test_ask_endpoint_unfindable(client: TestClient) -> None:
    # Query for something completely absent from factory CNC knowledge base
    res = client.post(
        "/api/ask",
        json={"question": "What are your chocolate chip cookie baking temperatures and recipes?"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "could not find this in the knowledge base" in data["answer"].lower()
    assert data["confidence"] == "low"


def test_order_check_endpoint(client: TestClient) -> None:
    order_text = (
        "Please machine 10 units of an electronics mounting flange. "
        "Material: Aluminium 6061-T6. Dimensions: 120mm x 80mm x 15mm with tolerance ±0.125mm. "
        "Finish: Bead blasting. Delivery needed in 14 business days."
    )
    res = client.post("/api/orders/check", json={"description": order_text})
    assert res.status_code == 200
    data = res.json()
    assert data["overall_status"] == "ok"
    assert data["order_id"].startswith("ord_")
    assert "customer_view" in data
    assert "engineer_view" in data
    assert len(data["checks"]) == 6

    # Test GET stored result
    order_id = data["order_id"]
    get_res = client.get(f"/api/orders/{order_id}")
    assert get_res.status_code == 200
    assert get_res.json()["order_id"] == order_id


def test_order_check_validation_error(client: TestClient) -> None:
    res = client.post("/api/orders/check", json={"description": "tiny"})
    assert res.status_code == 400 or res.status_code == 422
