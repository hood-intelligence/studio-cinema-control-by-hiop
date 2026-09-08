from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Decision(str, Enum):
    PERMIT = "PERMIT"
    DENY = "DENY"
    PERMIT_WITH_APPROVAL = "PERMIT_WITH_APPROVAL"


class ProductionRequest(BaseModel):
    tenant_id: str = Field(default="demo-studio", min_length=1, max_length=80)
    actor_id: str = Field(default="gemini-director", min_length=1, max_length=120)
    production: str = Field(min_length=1, max_length=240)
    instruction: str = Field(min_length=1, max_length=4000)
    requested_effect: str = Field(min_length=1, max_length=240)
    risk: str = Field(default="high", pattern="^(low|medium|high)$")
    budget: float = Field(default=0, ge=0, le=1_000_000)
    partner_track: str = Field(default="clickhouse", pattern="^(clickhouse|ibm-quantum)$")


class ApprovalRequest(BaseModel):
    tenant_id: str = Field(default="demo-studio", min_length=1, max_length=80)
    trace_id: str = Field(min_length=10, max_length=100)
    approval_token: str = Field(min_length=20, max_length=500)
    approved_by: str = Field(default="studio-head", min_length=1, max_length=120)


class RunResponse(BaseModel):
    trace_id: str
    decision: Decision
    dispatch: str
    permission_delta: int = 0
    receipt_id: str | None = None
    approval_token: str | None = None
    director_plan: str | None = None
    reason: str
    telemetry: dict[str, Any] = Field(default_factory=dict)
