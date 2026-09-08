# Hackathon compliance matrix

This matrix is an engineering gate, not a claim of eligibility or acceptance by the sponsor.

| Requirement | Repository evidence | Final proof still required |
|---|---|---|
| Functional web project | `index.html`, FastAPI root route | Hosted URL tested by a clean browser |
| Gemini runtime | `backend/app/gemini_agent.py` | Successful credentialed Gemini/ADK run |
| Google Agent tooling | `google-adk` dependency + `InMemoryRunner` runtime | Cloud-hosted run and logs |
| ClickHouse partner integration | `backend/app/clickhouse_mcp.py` launches official `mcp-clickhouse` and calls `run_query` | Same trace visible in real ClickHouse telemetry |
| Runtime—not README-only—partner use | MCP client is on request path and startup schema path | Recorded execution evidence |
| Production-ready governance | server-side decision engine, approval binding, replay and duplicate controls | End-to-end fault test |
| Public source | complete source tree in package | Push to public GitHub/GitLab/Bitbucket |
| Open-source license | top-level `LICENSE` | Verify repository UI detects license |
| Hosted URL | Cloud Run starter deployment script | Deploy and test public URL |
| Demo video | `docs/THREE-MINUTE-VIDEO-SCRIPT.md` | Record ≤3:00 video and publish on YouTube/Vimeo |
| No IBM execution in ClickHouse track | env + build metadata explicitly false | Verify final deployment environment |

## Stage-two quality evidence

**Technological implementation:** real ADK/Gemini call, server-side authority state, official MCP transport, ClickHouse lifecycle telemetry, duplicate/replay controls.

**Design:** cinematic production-control interface with visible governor, autonomous take/timecode, permission state, dispatch state, and evidence deck.

**Potential impact:** demonstrates a concrete control problem for increasingly autonomous entertainment-production agents: capability does not automatically grant permission.

**Quality of idea:** separates the AI Director from the Studio Head control plane and makes the approval/fresh-decision boundary visible and auditable.
