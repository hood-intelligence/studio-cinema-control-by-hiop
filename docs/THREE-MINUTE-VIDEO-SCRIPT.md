# 3-minute video script — Studio Cinema Control by HIOP

**0:00–0:20 — Problem**
“As AI agents become capable of running real production workflows, intelligence alone is not enough. Someone still has to decide what an agent is actually allowed to do or access. This is Studio Cinema Control by HIOP.”

**0:20–0:40 — Roles**
“Gemini is the Director. It plans the production using Google’s Agent Development Kit. HIOP is the Studio Head. It governs identity, verification, permissions, approvals, dispatch, and evidence. ClickHouse is the production telemetry layer, connected through the official ClickHouse MCP server.”

**0:40–1:15 — Real request**
Show the ORBITAL ALPHA request and click **RUN STUDIO PRODUCTION**.
“Gemini creates the production plan. But Gemini cannot authorize its own consequential effect. The request moves through HIOP’s governor.”

**1:15–1:45 — Approval hold**
Show `PERMIT_WITH_APPROVAL` and `NO DISPATCH`.
“This is the key control. A high-risk action requires approval, so HIOP does not dispatch it. Capability is not permission.”

**1:45–2:15 — Fresh decision**
Click **RECORD HUMAN APPROVAL FACT**.
“My approval is only a new fact. It does not execute anything. HIOP runs a fresh permission decision. Only after that fresh decision returns PERMIT can the release-queue action dispatch.”

**2:15–2:40 — Evidence + telemetry**
Show `DISPATCHED`, Fossil receipt, trace ID, and `/api/telemetry` or ClickHouse query for that trace.
“Fossil produces the evidence receipt, and the lifecycle telemetry is recorded in ClickHouse through MCP: decision, approval fact, fresh decision, dispatch, and receipt — all under one trace.”

**2:40–3:00 — Close**
“Today this governs an autonomous film production. The larger HIOP principle is simple: more capable AI does not automatically receive more permission. Gemini directs. HIOP governs. ClickHouse remembers the production telemetry.”
