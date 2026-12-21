from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from bucket import main as bucket
from main import app

EVENT = dict(event_type="enforcement_decision", decision_id="demo-1",
             client_id="text_risk_scoring_service", decision="ALLOW",
             timestamp="2026-12-21T06:04:15.733Z", trace_id="trace-1",
             execution_id="exec-1", risk_score=0.15, confidence=1.0,
             bucket_artifact_id="artifact-1")


@pytest.fixture
def send(monkeypatch):
    monkeypatch.setattr(settings, "INSIGHTFLOW_TOKEN", SecretStr("test-only"))
    monkeypatch.setattr(settings, "INSIGHT_CLIENT_ID", EVENT["client_id"])
    monkeypatch.setattr(settings, "TELEMETRY_BUCKET_ENDPOINT", "http://bucket/audit")
    with TestClient(app) as client:
        def post(token="test-only", **fields):
            return client.post("/telemetry/ingest", json={**EVENT, **fields},
                               headers={"X-Insight-Token": token} if token else {})
        yield post


def test_scope(send, monkeypatch):
    for token in (None, "wrong", "Bearer test-only"):
        assert send(token).status_code == 403
    assert send(client_id="other").status_code == 403
    assert send(timestamp="invalid").status_code == 422
    monkeypatch.setattr(settings, "INSIGHTFLOW_TOKEN", SecretStr(""))
    assert send(None).status_code == 403


def test_bucket_roundtrip(send, tmp_path, monkeypatch):
    monkeypatch.setattr(bucket, "storage", bucket.AuditStorage(str(tmp_path / "audit.db")))
    original = httpx.AsyncClient
    with TestClient(bucket.app) as reader:
        monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(
            transport=httpx.ASGITransport(app=bucket.app), **kw))
        for decision in ("ALLOW", "DENY", "ABSTAIN", "FAILED"):
            response = send(decision=decision)
            assert response.status_code == 200
            receipt = response.json()
            assert receipt["status"] == "ingested"
            assert receipt["decision_id"] == EVENT["decision_id"]
            record = reader.get("/audit/" + receipt["audit_id"]).json()
            context = record["context"]
            assert datetime.fromisoformat(context["timestamp"]) == datetime.fromisoformat(EVENT["timestamp"])
            assert context == {**EVENT, "decision": decision, "timestamp": context["timestamp"]}


@pytest.mark.parametrize("code", [201, 500])
def test_unconfirmed_receipt(send, monkeypatch, code):
    async def reject(*args, **kwargs):
        return httpx.Response(code, request=httpx.Request("POST", "http://bucket/audit"),
                              json={"status": "success", "audit_id": "different"})
    monkeypatch.setattr(httpx.AsyncClient, "post", reject)
    assert send().status_code == 503
