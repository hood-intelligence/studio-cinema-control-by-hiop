# Studio Cinema Control by HIOP

**Governed production control for autonomous AI agents.**

This repository is the company-standard production candidate for the Google Cloud Agentic Cinema ClickHouse track. The accepted cinematic UI is now backed by a real server-side execution path:

- **Gemini + Google Agent Development Kit (ADK)** — autonomous Director/planner.
- **HIOP Governor** — deterministic server-side permission gate.
- **CRUSHIA policy** — `PERMIT`, `DENY`, or `PERMIT_WITH_APPROVAL`.
- **Human approval fact** — bounded to tenant + trace + effect and never dispatches directly.
- **Fresh decision** — approval must re-enter HIOP and return `PERMIT` before execution.
- **Fossil receipt** — generated only after governed dispatch.
- **Official `mcp-clickhouse`** — runtime production telemetry into ClickHouse.
- **Permission Δ = 0** — additional model capability/context does not expand authority.

## Contest submission

- **Hackathon:** Agentic Cinema — ClickHouse track
- **Hosted project:** https://studio-cinema-control-hiop-483518734142.us-central1.run.app
- **License:** Apache-2.0 (`LICENSE` at repo root)
- **Patents pending**
- **Contact:** Kenneth Wyche · founder@hoodintelligence.ai · https://hoodintelligence.ai

## Important status

Build **RC5**. UI is frozen from `index.before-layout-repair.html` (see `docs/UI-BASELINE-FREEZE.md`). Local Gemini + HIOP + ClickHouse + Fossil path was re-verified on 2026-09-08 (`docs/LOCAL-VERIFICATION-2026-09-08.md`). IBM Quantum execution remains **disabled**. `production_certified` remains `false`.

The hackathon requires a functional Gemini/Google Cloud agent, runtime use of the official ClickHouse MCP server (`mcp-clickhouse`), a public repository with a detectable open-source license, a hosted URL, and a demonstration video. This repository is the source for that ClickHouse-track submission.

## Architecture

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

The runtime chain is:

`Browser → FastAPI → Google ADK/Gemini → HIOP Authority → approval fact when required → fresh HIOP decision → governed release queue → Fossil receipt`

In parallel, governance lifecycle events are written through:

`Backend → official mcp-clickhouse → ClickHouse`

## Local prerequisites

1. Python 3.12.
2. Google Cloud CLI authenticated with Application Default Credentials.
3. A Google Cloud project with the required Gemini/Vertex AI APIs enabled.
4. ClickHouse reachable over its HTTP interface (8123 local or 8443 ClickHouse Cloud).
5. Windows PowerShell for the included scripts, or equivalent shell commands.

## Configure

```powershell
Copy-Item .env.example .env
notepad .env
```

At minimum set:

- `GOOGLE_CLOUD_PROJECT`
- `GOOGLE_CLOUD_LOCATION`
- `HIOP_APPROVAL_SECRET`
- ClickHouse host/user/password values

Then authenticate Google Cloud:

```powershell
gcloud auth application-default login
```

## Run

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run-local.ps1
```

Open:

`http://127.0.0.1:8080`

The static Python `http.server` path used by earlier RCs is intentionally no longer the submission runtime. The UI now fails visibly instead of simulating a governed run when the backend is unavailable.

## Verify

In a second PowerShell window:

```powershell
.\scripts\verify-local.ps1
```

Then perform the high-risk demo in the UI:

1. `RUN STUDIO PRODUCTION`
2. Verify `PERMIT_WITH_APPROVAL`
3. Verify `NO DISPATCH`
4. `RECORD HUMAN APPROVAL FACT`
5. Verify a fresh `PERMIT`
6. Verify `DISPATCHED`
7. Verify `FOSSIL RECEIPT`
8. Copy the trace ID
9. Query `http://127.0.0.1:8080/api/telemetry?tenant_id=demo-studio&limit=20`
10. Confirm ClickHouse shows the same trace and the authority/approval/dispatch lifecycle.

## Tests

```powershell
pytest -q
```

The included tests cover:

- high-risk actions cannot dispatch without approval;
- approval requires a fresh permission decision;
- the budget ceiling still denies after approval;
- approval tokens are bound to tenant/trace/effect;
- duplicate effects are blocked;
- cross-tenant state lookup fails closed.

## Cloud Run

A starter deployment script is included at `scripts/deploy-cloud-run.ps1`. Before judging, inject the HIOP approval secret and ClickHouse credentials through Google Secret Manager instead of committing them to the repository.

## Demo effect boundary

The concrete consequential effect in this contest build is dispatch to a **governed internal release queue**. It does not publish to YouTube, Vimeo, social media, or another third-party platform. The UI label can describe the requested intent (“Publish trailer”), but the evidence receipt truthfully records the actual governed dispatch target.

## Contest submission gate

Use [`docs/SUBMISSION-CHECKLIST.md`](docs/SUBMISSION-CHECKLIST.md). Do not submit or record the final video until the credentialed end-to-end run passes.

## Video

The official rules state that only the first **3 minutes** are evaluated. Use [`docs/THREE-MINUTE-VIDEO-SCRIPT.md`](docs/THREE-MINUTE-VIDEO-SCRIPT.md), not the older four-minute script.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
