# Architecture

```mermaid
flowchart LR
  UI[Studio Cinema Control UI] --> API[FastAPI / Google Cloud]
  API --> ADK[Google Agent Development Kit]
  ADK --> GEMINI[Gemini Director]
  GEMINI --> N[Narwhal / Identity]
  N --> M[Meerkat / Verification]
  M --> C[CRUSHIA / Permission Decision]
  C -->|DENY| STOP[No Dispatch]
  C -->|PERMIT_WITH_APPROVAL| H[Human Approval Fact]
  H --> C2[Fresh CRUSHIA Decision]
  C2 -->|PERMIT| D[Governed Release Queue]
  C -->|PERMIT| D
  D --> F[Fossil Receipt]
  API --> MCP[Official mcp-clickhouse]
  MCP --> CH[(ClickHouse)]
  C --> MCP
  H --> MCP
  D --> MCP
  F --> MCP
```

## Trust boundary

Gemini is a planner/director. It never grants itself permission. HIOP makes a deterministic server-side decision after the model returns a plan. `PERMIT_WITH_APPROVAL` is non-dispatchable. Human approval is recorded as a bounded fact and re-enters the authority engine for a fresh decision.

## Concrete demo effect

The contest demo dispatches to a governed internal release queue and creates a Fossil receipt. It does **not** post content to a third-party platform. This keeps the demo consequential enough to prove gating while avoiding an uncontrolled external side effect.

## Telemetry

All production telemetry I/O is routed through the official ClickHouse MCP server (`mcp-clickhouse`) using its runtime `run_query` tool. The backend fails startup when ClickHouse is required but unavailable.
