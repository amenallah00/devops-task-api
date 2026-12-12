import pytest
from fastapi.testclient import TestClient
from opentelemetry import trace
import json
import logging
import app as app_module

client = TestClient(app_module.app)

@pytest.fixture(autouse=True)
def reset_state():
    app_module.items.clear()
    app_module.next_id = 1


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_create_and_list_items():
    r = client.post("/items", json={"name": "Task 1"})
    assert r.status_code == 201
    assert r.json()["id"] == 1
    assert len(client.get("/items").json()) == 1


def test_delete_item():
    client.post("/items", json={"name": "Task 1"})
    assert client.delete("/items/1").status_code == 204
    assert client.get("/items").json() == []


def test_delete_missing_item():
    assert client.delete("/items/99").status_code == 404

def test_metrics_endpoint():
    client.get("/health")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "http_requests_total" in r.text
    assert "http_request_duration_seconds" in r.text

def test_json_log_format():
    record = logging.LogRecord("api", logging.INFO, "", 0, "request", None, None)
    record.fields = {"method": "GET", "path": "/health", "status": 200}
    out = json.loads(app_module.JsonFormatter().format(record))
    assert out["level"] == "INFO"
    assert out["status"] == 200
    assert "timestamp" in out

def test_log_includes_trace_id():
    with trace.get_tracer("test").start_as_current_span("test-span"):
        record = logging.LogRecord("api", logging.INFO, "", 0, "request", None, None)
        out = json.loads(app_module.JsonFormatter().format(record))
    assert len(out["trace_id"]) == 32