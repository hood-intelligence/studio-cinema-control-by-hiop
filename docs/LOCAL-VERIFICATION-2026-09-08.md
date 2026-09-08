# Local verification — 2026-09-08

`production_certified=false`. This is a local end-to-end proof, not a public Cloud Run proof.

Unique production: `ORBITAL-TAKE-20260908-033517`  
Requested effect: `release-queue-dispatch-cbeb6beb`  
Trace: `947a96bbb2e24755a37e69c28df3c576`

| Step | Result |
|------|--------|
| GET /api/runtime | governor enforcing, gemini-2.5-flash, google_adk true, clickhouse_mcp true, ibm_quantum_execution false, permission_delta 0 |
| GET / | 200 text/html; charset=utf-8; cinematic-stage.png referenced; one stylesheet; no !important |
| GET /assets/cinematic-stage.png | 200 image/png 1856074 bytes |
| POST /api/runs | HTTP 200, PERMIT_WITH_APPROVAL, NO_DISPATCH, Gemini plan received |
| POST /api/approvals | HTTP 200, PERMIT, DISPATCHED, fossil_a6b4a415eff9111acb83 |
| Duplicate approval | HTTP 409 |
| GET /api/telemetry | provider mcp-clickhouse; same-trace events below |

ClickHouse same-trace lifecycle (permission_delta 0 on every row):

1. AUTHORITY_DECISION / PERMIT_WITH_APPROVAL / NO_DISPATCH
2. HUMAN_APPROVAL_FACT / FACT_RECORDED / NO_DISPATCH
3. FRESH_AUTHORITY_DECISION / PERMIT / NO_DISPATCH
4. DISPATCH / PERMIT / DISPATCHED
5. FOSSIL_RECEIPT / PERMIT / DISPATCHED

pytest: 6 passed  
JS: node --check JS_OK
