# Insight Suite | 28 December 2026 | PARTIAL

Local synthetic candidate only. Production promotion blocked. Ishan owns the candidate. No independent or programme signatures have been collected.

## Release manifest and reproduction

- https://github.com/blackholeinfiverse37/insight_flow-final on local branch ishan/insight-suite-72h at abfbd60, base c42ffc7. Use root main.py, app/, suite.html and bucket/. The RAJYA receiver already supports scoped persistence and readback.
- https://github.com/blackholeinfiverse74-svg/InsightCore on local branch ishan/suite-72h at 5dbc2fc, base c99f35c. Root main.py issues grants. insight-bridge/main.py enforces the synthetic scope. This uses the reviewed local fix branch. Reconcile upstream c0790d6 before promotion.
- The older standalone Bridge has a different /ingest contract. The consolidated file-based Flow lacks the scoped Bucket query used here. Exclude archived nested copies and standalone services from the test topology.

Place InsightCore alongside the Flow checkout. From Flow, use an isolated Python environment with Chrome installed. The harness copies source into a temporary directory, generates disposable credentials, launches four loopback processes, and tears down its database and services. Reruns replace this folder's images and JSON. Preserve reviewed outputs before rerunning.

    python -m pip install -r requirements.txt PyJWT requests playwright pytest pytest-asyncio
    python -B -m pytest -q tests/test_rajya.py
    python -B review_packets/INSIGHT-72H/check.py

Four RAJYA cases passed. See acceptance.json for the exact run, decision, trace and audit receipt. The PNGs capture the four capability views and mobile readback. The run tests missing authentication, invalid input, conflicting/repeated decisions, service loss, recovery and persistence through restart. Readback uses GET /telemetry?trace_id=... and never resubmits a grant. Store failures return 503. Check by decision ID before retrying. A repeated grant returns 409 even after Bridge restart.

## Contract and access

The /suite shell reads authenticated telemetry using X-Insight-Token and displays selected fields. Restrict access to trusted operators with an isolated tenant token. The key also authorizes ingestion. Keep Bucket on private networking. The former hardcoded /login has been removed in the candidate. Verify affected clients before rollout.

POST /suite/sandbox?action=preview or write requires suite-sandbox configuration. Core /auth/issue returns a signed grant. Bridge /enforce checks issuer, audience, subject, grant and resource. A preview is permitted and write is denied locally. Both use one final event with a stable grant ID and timestamp. Flow /telemetry/ingest validates the RAJYA schema and requires a matching Bucket receipt. GET /ready checks telemetry credentials and Bucket. Consult RAJYA.md for the external contract. The sandbox does not authorize external execution. Counts describe the latest 50 matches, latency measures lookup and trace IDs are local. The Gated Bridge Bearer adapter needs translation to the scoped telemetry contract.

## Shared findings and closure register

| Gate | Owner | Status and closure |
| --- | --- | --- |
| VM and release | Rayyan / Alay | BLOCKED. VM port 8122 responded to /health as InsightBridge and /ready with HTTP 200. Obtain deployment access, verify image digest and gateway identity, build isolated images and verify HTTPS auth, actual release SHA, logs and smoke trace. |
| Secrets | Ishan with infrastructure owner | BLOCKED. Four tracked environment files in Flow including nested copies. Root history includes f5a98b7. Treat as exposed until privately audited. Revoke and replace live values, remove tracked files from release context, verify old credentials fail. Rotation unverified. |
| Core governance and execution | Ishan and TANTRA / Workflow owners | BLOCKED. Establish approved sandbox capability, authorization and receipt contract. Require matching trace, execution and governance result before executor sandbox handoff. Preserve synthetic-only mode until verified. |
| MANTRA, YANTRA, BIQOS | Ishan with interface owners | BLOCKED. Confirm real product and device schemas and access. Send one permitted signal, validate source and demonstrate downstream outcome feedback. Current input is synthetic. |
| Canonical evidence and PRANA | Ishan with Bucket / PRANA owners | BLOCKED. Local SQLite Bucket passed. Confirm canonical artifact mapping, authorized write/read and cross-system trace continuity. Bundled audit store and artifact API differ. |
| Niyantran | Raj | BLOCKED. Verify existing feed mapping with /health, /ready, release identity and /suite drill-down. Capture outage alert, trace and recovery in command view. |
| Pravah | Rayyan / Alay | BLOCKED. Bind actual CI revision, runtime logs, metrics, recovery and rollback evidence to deployed image. |
| Production policy | Ishan | BLOCKED. Existing Compose uses mock MDU. Replace with verified metadata service. Validate production enforcement, persistent replay and failure behavior independently of sandbox. |
| Acceptance | Assigned tester and authorized BHIV owner | BLOCKED. Repeat clean build and VM scenario independently. Record CI run, permitted recording and dated acknowledgements from Ishan, Raj, Rayyan, Alay, tester and programme owner. |

## Recovery and rollback

Keep the existing VM running. Capture the current image digests, configuration references and a verified restorable Bucket backup. Stage a separate private candidate with isolated storage. Check readiness, grant verification, authorization, trace readback and denial before switching traffic. On an unconfirmed write, stop submissions and inspect the original trace. Restore dependency connectivity and confirm readiness and the original audit ID. For rollback, return traffic to the recorded previous images and configuration, then verify readiness and historical readback. Preserve new evidence for reconciliation. VM rollback rehearsal remains open.
