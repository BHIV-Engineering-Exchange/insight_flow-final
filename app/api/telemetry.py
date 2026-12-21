from hmac import compare_digest
from uuid import uuid4

import httpx
from fastapi import APIRouter, Header, HTTPException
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


@router.post("/telemetry/ingest")
async def ingest(event: TelemetryEvent, x_insight_token: str = Header("")):
    secret = settings.INSIGHTFLOW_TOKEN.get_secret_value()
    if (not secret.strip() or not compare_digest(secret.encode(), x_insight_token.encode())
            or not settings.INSIGHT_CLIENT_ID.strip()
            or event.client_id != settings.INSIGHT_CLIENT_ID):
        raise HTTPException(403, "Forbidden: Invalid Ingestion Token")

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
    headers = {}
    if settings.BUCKET_AUTH_TOKEN:
        headers["Authorization"] = f"Bearer {settings.BUCKET_AUTH_TOKEN}"
    try:
        async with httpx.AsyncClient(timeout=settings.BUCKET_TIMEOUT) as client:
            response = await client.post(
                settings.TELEMETRY_BUCKET_ENDPOINT or settings.BUCKET_ENDPOINT,
                json=entry, headers=headers,
            )
        response.raise_for_status()
        receipt = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, "Bucket write unconfirmed") from None
    if (not isinstance(receipt, dict) or receipt.get("status") != "success"
            or receipt.get("audit_id") != audit_id):
        raise HTTPException(503, "Bucket write unconfirmed")
    return {"status": "ingested", "decision_id": event.decision_id, "audit_id": audit_id}
