from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ProcessStatus(str, Enum):
    PENDING_APPROVAL = "pending_approval"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class StepState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=4000)
    requester: str = Field(min_length=1, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProcessStep(BaseModel):
    name: str
    agent: str
    status: StepState = StepState.PENDING
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class Process(BaseModel):
    id: str
    title: str
    description: str
    requester: str
    metadata: dict[str, Any]
    status: ProcessStatus
    risk: RiskLevel
    steps: list[ProcessStep]
    created_at: datetime
    updated_at: datetime
    approval_required: bool = False
    approved_by: str | None = None


class ApprovalRequest(BaseModel):
    approver: str = Field(min_length=1, max_length=200)
    approved: bool
    comment: str = Field(default="", max_length=2000)
