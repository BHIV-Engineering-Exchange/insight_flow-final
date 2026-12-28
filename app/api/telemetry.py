from hmac import compare_digest
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import APIKeyHeader
from pydantic import AwareDatetime, BaseModel, Field

from app.core.config import settings

router = APIRouter()


class TelemetryEvent(BaseModel):
    event_type: str = Field(min_length=1)
    decision_id: str = Field(min_length=1)
    client_id: str = Field(min_length=1)
    decision: str = Field(min_length=1)
    timestamp: AwareDatetime
    reason: str | None = None
    enforcer: str | None = None
    risk_score: float | None = None
    confidence: float | None = None
    trace_id: str | None = None
    execution_id: str | None = None
    bucket_artifact_id: str | None = None


token_header = APIKeyHeader(name="X-Insight-Token", auto_error=False)


def authenticate(token: str | None = Depends(token_header)):
    secret = settings.INSIGHTFLOW_TOKEN.get_secret_value()
    if (not secret.strip() or not settings.INSIGHT_CLIENT_ID.strip()
            or not compare_digest(secret.encode(), (token or "").encode())):
        raise HTTPException(403, "Forbidden: Invalid Ingestion Token")


async def bucket(method, path, **kwargs):
    endpoint = settings.TELEMETRY_BUCKET_ENDPOINT or settings.BUCKET_ENDPOINT
    url = endpoint.rstrip("/").rsplit("/", 1)[0] + "/" + path
    headers = {}
    if settings.BUCKET_AUTH_TOKEN:
        headers["Authorization"] = f"Bearer {settings.BUCKET_AUTH_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=settings.BUCKET_TIMEOUT) as client:
            response = await client.request(method, url, headers=headers, **kwargs)
        if response.status_code == 409 and method == "POST":
            raise HTTPException(409, "Decision ID already used with different payload")
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict):
            return data
    except (httpx.HTTPError, ValueError):
        pass
    raise HTTPException(503, "Bucket unavailable or persistence unconfirmed")


@router.get("/ready")
async def ready():
    if not settings.INSIGHTFLOW_TOKEN.get_secret_value().strip() or not settings.INSIGHT_CLIENT_ID.strip():
        raise HTTPException(503, "Telemetry authentication unavailable")
    if (await bucket("GET", "health")).get("status") != "healthy":
        raise HTTPException(503, "Bucket unavailable")
    return {"status": "ready"}


@router.get("/telemetry", dependencies=[Depends(authenticate)])
async def lookup(client_id: str | None = None, audit_id: str | None = None,
                 decision_id: str | None = None, execution_id: str | None = None,
                 trace_id: str | None = None, limit: int = Query(50, ge=1, le=100),
                 offset: int = Query(0, ge=0)):
    if client_id is not None and client_id != settings.INSIGHT_CLIENT_ID:
        raise HTTPException(403, "Client mismatch")
    params = dict(client_id=settings.INSIGHT_CLIENT_ID, audit_id=audit_id,
                  execution_id=execution_id, decision_id=decision_id, trace_id=trace_id,
                  limit=limit, offset=offset)
    data = await bucket("GET", "telemetry", params={k: v for k, v in params.items() if v is not None})
    events = data.get("events")
    if not isinstance(events, list) or any(
        not isinstance(row, dict) or row.get("client_id") != settings.INSIGHT_CLIENT_ID
        for row in events
    ):
        raise HTTPException(503, "Invalid Bucket response")
    return {"events": events}


class Receipt(BaseModel):
    status: str
    decision_id: str
    audit_id: str


@router.post("/telemetry/ingest", dependencies=[Depends(authenticate)], response_model=Receipt,
             responses={403: {"description": "Invalid token or client"},
                        409: {"description": "Conflicting decision"},
                        503: {"description": "Persistence unconfirmed"}})
async def ingest(event: TelemetryEvent, response: Response):
    if event.client_id != settings.INSIGHT_CLIENT_ID:
        raise HTTPException(403, "Client mismatch")
    audit_id = str(uuid4())
    entry = {
        "audit_id": audit_id,
        "action": event.event_type,
        "identity": event.client_id,
        "decision": event.decision,
        "timestamp": event.timestamp.timestamp(),
        "reason": event.reason,
        "context": event.model_dump(mode="json", exclude_none=True),
    }
    receipt = await bucket("POST", "telemetry", json=entry)
    if (receipt.get("status") != "success" or not receipt.get("audit_id")
            or not isinstance(receipt["audit_id"], str)
            or receipt.get("client_id") != event.client_id
            or receipt.get("decision_id") != event.decision_id
            or (receipt.get("replayed") is not True and receipt["audit_id"] != audit_id)):
        raise HTTPException(503, "Bucket write unconfirmed")
    response.headers["X-Insight-Replayed"] = "true" if receipt.get("replayed") else "false"
    return {"status": "ingested", "decision_id": event.decision_id, "audit_id": receipt["audit_id"]}
