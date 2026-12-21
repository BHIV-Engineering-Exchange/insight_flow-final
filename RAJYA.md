# RAJYA telemetry

The root Compose service publishes port 8122. Confirm the approved HTTPS
gateway routes to this deployment before sending credentials. The previous
8031 address is unverified. Use GET /health for process health and /docs
for the schema. Health alone does not test persistence.

Set INSIGHTFLOW_TOKEN to a new high-entropy secret and INSIGHT_CLIENT_ID to
text_risk_scoring_service in the INSIGHTFLOW_ENV_FILE deployment secret
and in RAJYA runtime secrets. Never commit the values. A blank token disables
ingestion. Rotate both deployments together and recreate containers.
No automatic expiry or Core login is implemented for this route.

Compose uses a private Bucket with a named volume. To use a shared audit
store instead, configure TELEMETRY_BUCKET_ENDPOINT with its full /audit URL.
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

HTTP 200 returns status ingested, decision_id and audit_id. Operators can
verify the receipt via private Bucket GET /audit/{audit_id}. The event
is in context. Dashboard delivery and trace search are separate concerns.
Correct credentials or client ID on 403 and payload on 422. A 503 means
persistence is unconfirmed. Queue failures and use bounded backoff with
jitter. Retries may create duplicates. No route-specific rate limit is set.
