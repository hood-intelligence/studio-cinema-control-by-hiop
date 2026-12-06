from __future__ import annotations

import json
import os
import shutil
from typing import Any


def _sql_string(value: Any) -> str:
    s = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{s}'"


class ClickHouseMCP:
    """Official mcp-clickhouse client. All telemetry I/O goes through MCP."""

    def _server_params(self):
        from mcp import StdioServerParameters

        command = os.getenv("MCP_CLICKHOUSE_COMMAND", "mcp-clickhouse")
        if not shutil.which(command) and command == "mcp-clickhouse":
            raise RuntimeError("mcp-clickhouse executable not found in PATH. Install project dependencies first.")
        env = {**os.environ}
        env.update({
            "CLICKHOUSE_HOST": os.getenv("CLICKHOUSE_HOST", "127.0.0.1"),
            "CLICKHOUSE_PORT": os.getenv("CLICKHOUSE_PORT", "8123"),
            "CLICKHOUSE_USER": os.getenv("CLICKHOUSE_USER", "default"),
            "CLICKHOUSE_PASSWORD": os.getenv("CLICKHOUSE_PASSWORD", ""),
            "CLICKHOUSE_DATABASE": os.getenv("CLICKHOUSE_DATABASE", "default"),
            "CLICKHOUSE_SECURE": os.getenv("CLICKHOUSE_SECURE", "false"),
            "CLICKHOUSE_VERIFY": os.getenv("CLICKHOUSE_VERIFY", "true"),
            "CLICKHOUSE_ALLOW_WRITE_ACCESS": "true",
            "CLICKHOUSE_WRITE_ACCESS": "true",
            "CLICKHOUSE_ALLOW_DROP": "false",
        })
        return StdioServerParameters(command=command, args=[], env=env)

    async def _call(self, query: str) -> str:
        from mcp import ClientSession
        from mcp.client.stdio import stdio_client

        text = None
        try:
            async with (
                stdio_client(self._server_params()) as (read, write),
                ClientSession(read, write) as session,
            ):
                    await session.initialize()
                    tools = await session.list_tools()
                    names = {t.name for t in tools.tools}
                    if "run_query" not in names:
                        raise RuntimeError(f"Official mcp-clickhouse run_query tool unavailable; tools={sorted(names)}")
                    result = await session.call_tool("run_query", arguments={"query": query})
                    texts = [getattr(c, "text", "") for c in result.content]
                    text = "\n".join(t for t in texts if t)
                    return text
        except BaseException as exc:
            if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                raise
            if text is not None:
                return text
            raise RuntimeError(f"mcp-clickhouse failed: {type(exc).__name__}") from exc

    async def ensure_schema(self) -> None:
        await self._call(
            """CREATE TABLE IF NOT EXISTS hiop_studio_events (
            ts DateTime64(3) DEFAULT now64(3),
            trace_id String,
            tenant_id String,
            event_type LowCardinality(String),
            decision String,
            dispatch String,
            actor String,
            production String,
            requested_effect String,
            permission_delta Int8,
            payload_json String
            ) ENGINE = MergeTree ORDER BY (tenant_id, trace_id, ts)"""
        )

    async def emit(self, *, trace_id: str, tenant_id: str, event_type: str, decision: str,
                   dispatch: str, actor: str, production: str, requested_effect: str,
                   payload: dict[str, Any]) -> None:
        payload_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        q = (
            "INSERT INTO hiop_studio_events "
            "(trace_id,tenant_id,event_type,decision,dispatch,actor,production,requested_effect,permission_delta,payload_json) VALUES ("
            + ",".join([
                _sql_string(trace_id), _sql_string(tenant_id), _sql_string(event_type), _sql_string(decision),
                _sql_string(dispatch), _sql_string(actor), _sql_string(production), _sql_string(requested_effect),
                "0", _sql_string(payload_json),
            ]) + ")"
        )
        await self._call(q)

    async def recent(self, tenant_id: str, limit: int = 20) -> str:
        limit = max(1, min(int(limit), 100))
        return await self._call(
            "SELECT ts,trace_id,event_type,decision,dispatch,actor,production,requested_effect,permission_delta "
            f"FROM hiop_studio_events WHERE tenant_id={_sql_string(tenant_id)} ORDER BY ts DESC LIMIT {limit}"
        )
