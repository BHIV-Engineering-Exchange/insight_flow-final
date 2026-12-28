# RAJYA telemetry

The root Compose service publishes port 8122. Confirm the approved HTTPS
gateway routes to this deployment before sending credentials. The previous
8031 address is unverified. Use GET /health for process health and /docs
for the schema. Health alone does not test persistence.

Set the dedicated INSIGHTFLOW_TOKEN Actions secret and the matching RAJYA
runtime secret. Deployment sets INSIGHT_CLIENT_ID=text_risk_scoring_service.
Use this same client ID in RAJYA. Keep both out of INSIGHTFLOW_ENV_FILE. Never commit the values. A blank token disables
ingestion. Rotate both deployments together and recreate containers.
No automatic expiry or Core login is implemented for this route.

Compose uses a private Bucket with a named volume. The bundled Bucket implements
GET /health and GET and POST /telemetry alongside /audit. The configured
audit URL provides the base path for these sibling routes. An external
artifact-only Bucket is incompatible. Port 8012 is not used.
Only set BUCKET_AUTH_TOKEN for a trusted destination. Keep the bundled
Bucket private because its API has no authentication. Outside Compose the
default destination is BUCKET_ENDPOINT.

## Staging check

Use an authorized staging environment and Bash with tracing disabled.

```bash
printf 'X-Insight-Token: %s\n' "${INSIGHTFLOW_TOKEN:?}" |
  curl --proto '=https' --fail-with-body --max-time 10 --header @- \
    -H 'Content-Type: application/json' \
    -d '{"event_type":"enforcement_decision","decision_id":"demo-1","client_id":"text_risk_scoring_service","decision":"ALLOW","timestamp":"2026-12-21T06:04:15.733Z","trace_id":"trace-1","risk_score":0.15,"confidence":1.0}' \
    "${INSIGHTFLOW_URL:?}/telemetry/ingest"
```

Required fields are event_type, decision_id, client_id, decision and a
timezone-aware timestamp. Optional fields include reason, enforcer,
risk_score, confidence, trace_id, execution_id and bucket_artifact_id.
Event type and decision are nonempty strings. ALLOW, DENY, ABSTAIN and
FAILED are covered by tests.

## Receipts and retries

HTTP 200 follows a committed write or identical replay. Example response

```json
{"status":"ingested","decision_id":"demo-1","audit_id":"97a52c58-871e-4007-8e26-9c8c43e0cb33"}
```

Preserve every field including timestamp across retries. The private Bucket
serializes writes by SQLite transaction. The same client_id and decision_id
return the first stored audit_id. A changed event under that key returns
409. Use distinct decision IDs for different outcomes. Old duplicate rows
are retained. Retry timeouts and 503 with bounded exponential backoff and
jitter. Correct 403 credentials or client mismatch and 422 validation errors
before retrying. Errors use JSON detail, with an array for validation.
No route-specific rate limit is set.

## Niyantran server-side lookup

Use GET /telemetry with the raw X-Insight-Token header from a trusted
backend. Keep the token out of browser code. Optional filters audit_id,
execution_id, decision_id, trace_id and client_id are exact and combined.
Results are restricted to the configured client and returned as an events
array with audit_id and the stored event fields. No match returns an empty
array. Use limit (1 to 100, default 50) and offset (default 0).

```bash
printf 'X-Insight-Token: %s\n' "${INSIGHTFLOW_TOKEN:?}" |
  curl --proto '=https' --fail-with-body --max-time 10 --header @- \
    --get --data-urlencode 'decision_id=demo-1' "${INSIGHTFLOW_URL:?}/telemetry"
```

GET /ready checks authentication configuration and private Bucket health.
GET /health checks the process. Swagger UI is at /docs and the machine
schema at /openapi.json. Port 8122 maps to 8000. Do not send credentials
over public HTTP or to the unrelated unverified 8031 address.
