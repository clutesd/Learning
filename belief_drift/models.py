"""Data models for Belief Drift Lab."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(slots=True)
class User:
    id: int
    display_name: str
    created_at: datetime


@dataclass(slots=True)
class Experiment:
    id: int
    name: str
    description: str
    created_at: datetime
    schedule_days: int
    framing_plan: str
    active: bool


@dataclass(slots=True)
class Claim:
    id: int
    experiment_id: int
    claim_text: str
    topic: str
    created_at: datetime


@dataclass(slots=True)
class Exposure:
    id: int
    claim_id: int
    framing: str
    shown_at: datetime
    user_id: int


@dataclass(slots=True)
class Response:
    id: int
    exposure_id: int
    belief: int
    confidence: int
    note: Optional[str]
    answered_at: datetime
    user_id: int
