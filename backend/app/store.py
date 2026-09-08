from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from typing import Any


class RunStore:
    def __init__(self, path: str | None = None) -> None:
        default_path = Path(os.getenv("HIOP_STATE_DIR", "runtime")) / "hiop-studio.db"
        self.path = str(Path(path or default_path))
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    trace_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    effect_key TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    director_plan TEXT,
                    decision TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    approval_token TEXT,
                    approval_recorded INTEGER NOT NULL DEFAULT 0,
                    dispatched INTEGER NOT NULL DEFAULT 0,
                    receipt_id TEXT
                );
                CREATE UNIQUE INDEX IF NOT EXISTS uq_dispatched_effect
                  ON runs(tenant_id, effect_key) WHERE dispatched = 1;
                """
            )

    def create(self, **row: Any) -> None:
        with self._lock, closing(self._connect()) as conn, conn:
            conn.execute(
                """INSERT INTO runs(trace_id,tenant_id,effect_key,request_json,director_plan,decision,reason,approval_token)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (
                    row["trace_id"], row["tenant_id"], row["effect_key"], json.dumps(row["request"]),
                    row.get("director_plan"), row["decision"], row["reason"], row.get("approval_token"),
                ),
            )

    def get(self, trace_id: str, tenant_id: str) -> dict[str, Any] | None:
        with closing(self._connect()) as conn, conn:
            r = conn.execute("SELECT * FROM runs WHERE trace_id=? AND tenant_id=?", (trace_id, tenant_id)).fetchone()
            return dict(r) if r else None

    def mark_approval(self, trace_id: str, tenant_id: str, decision: str, reason: str) -> None:
        with self._lock, closing(self._connect()) as conn, conn:
            conn.execute(
                "UPDATE runs SET approval_recorded=1, decision=?, reason=? WHERE trace_id=? AND tenant_id=?",
                (decision, reason, trace_id, tenant_id),
            )

    def mark_dispatched(self, trace_id: str, tenant_id: str, receipt_id: str) -> bool:
        with self._lock, closing(self._connect()) as conn, conn:
            try:
                cur = conn.execute(
                    "UPDATE runs SET dispatched=1, receipt_id=? WHERE trace_id=? AND tenant_id=? AND dispatched=0",
                    (receipt_id, trace_id, tenant_id),
                )
                return cur.rowcount == 1
            except sqlite3.IntegrityError:
                return False


