# Production candidate audit — 2026-09-07

## Verified in this package

- Product name is **Studio Cinema Control by HIOP** in the visible UI and page title.
- Accepted cinematic visual scene is preserved.
- Static browser-only authority simulation has been removed from the submission path.
- UI calls the governed backend endpoints `/api/runs` and `/api/approvals`.
- Gemini is invoked at runtime through Google Agent Development Kit.
- ClickHouse telemetry is written/read through the official `mcp-clickhouse` MCP server and `run_query` tool.
- High-risk requests return `PERMIT_WITH_APPROVAL` and do not dispatch.
- Human approval is a bounded fact and requires a fresh authority decision.
- Budget > $50,000 fails closed.
- Permission delta remains 0.
- Duplicate-effect prevention and cross-tenant state isolation are implemented.
- IBM Quantum execution is disabled.
- Top-level Apache-2.0 license is included.
- CI, security notes, architecture, submission checklist, Devpost draft, and <=3-minute video script are included.
- Python compilation completed successfully.
- Local deterministic unit tests: **6 passed**.
- Front-end JavaScript syntax check completed successfully.
- Basic secret-pattern scan completed without detecting embedded API keys/private keys.

## Not yet verified — requires Kenny's live credentials/infrastructure

- Successful Gemini call against the entrant's Google Cloud project.
- Successful `mcp-clickhouse` connection to the entrant's ClickHouse instance.
- End-to-end same-trace lifecycle written to ClickHouse.
- Cloud Run deployment and public hosted URL.
- Secret Manager injection in the hosted environment.
- Clean-clone install/run on the final public repository.
- Final <=3:00 video capture.
- Final Devpost submission.

`production_certified` therefore remains `false` until the live preflight and end-to-end run pass.
