"""Shared pydantic models: Evidence, RoleOutput, QueueItem, QueueResult, IngestReport, Rejection (Task 1). ARCHITECTURE.md §6."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RoleName = Literal["temporal", "hydraulic", "reports", "impact"]


class Evidence(BaseModel):
    label: str
    value: float | str | None
    baseline: float | None = None
    unit: str = ""
    ts: str | None = None
    source: str
    field: str


class RoleOutput(BaseModel):
    role: RoleName
    dma_id: str
    score: float
    confidence: float
    patterns: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    status: Literal["ok", "degraded", "down"] = "ok"
    notes: list[str] = Field(default_factory=list)
    frozen_since: str | None = None


class QueueItem(BaseModel):
    rank: int
    dma_id: str
    dma_name: str
    priority: float
    confidence: float
    confidence_band: Literal["low", "medium", "high"]
    review_required: bool
    patterns: list[str] = Field(default_factory=list)
    factors: dict[str, float] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    rules_fired: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    alternatives: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    next_step: str = ""
    crew_plan: str | None = None
    human_decides: list[str] = Field(default_factory=list)
    data_as_of: dict[str, str] = Field(default_factory=dict)
    frozen_since: str | None = None
    roles: dict[str, RoleOutput] = Field(default_factory=dict)
    policy_version: str
    model_version: str
    fallback: bool = False


class QueueResult(BaseModel):
    as_of: str
    global_ingest_status: str
    policy_version: str
    model_version: str
    fallback: bool
    read_only: bool = False
    items: list[QueueItem]
    crew_plan: list[str] = Field(default_factory=list)


class Rejection(BaseModel):
    entity: str
    row_number: int
    reason: str
    field: str | None = None


class IngestReport(BaseModel):
    entity: str
    accepted: int
    rejected: int
    rejections: list[Rejection] = Field(default_factory=list)
