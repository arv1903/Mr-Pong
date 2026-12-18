"""Pydantic v2 response schemas for the Mr-Pong home summary endpoint (GET /api/v1/home/summary).

Kept separate from `services.api.schemas` to honor the additive-only constraint for SCRUM-59.
The error envelope is the shared `ErrorResponseSchema` already defined there.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from services.api.streak import ActivitySummary


class StreakSummarySchema(BaseModel):
    """Consecutive-day training streak metrics derived from session activity (UTC dates)."""

    model_config = ConfigDict(extra="forbid")

    current_days: int = Field(ge=0)
    longest_days: int = Field(ge=0)
    is_active: bool


class SessionTotalsSchema(BaseModel):
    """Aggregate session counts for the authenticated user."""

    model_config = ConfigDict(extra="forbid")

    total: int = Field(ge=0)
    completed: int = Field(ge=0)
    active_days: int = Field(ge=0)


class HomeSummaryResponseSchema(BaseModel):
    """Home dashboard summary for GET /api/v1/home/summary."""

    model_config = ConfigDict(extra="forbid")

    streak: StreakSummarySchema
    sessions: SessionTotalsSchema
    last_activity_date: date | None


def summary_to_response(summary: ActivitySummary) -> HomeSummaryResponseSchema:
    """Map the pure ActivitySummary onto the validated API response schema."""
    return HomeSummaryResponseSchema(
        streak=StreakSummarySchema(
            current_days=summary.current_streak_days,
            longest_days=summary.longest_streak_days,
            is_active=summary.streak_is_active,
        ),
        sessions=SessionTotalsSchema(
            total=summary.total_sessions,
            completed=summary.completed_sessions,
            active_days=summary.active_days,
        ),
        last_activity_date=summary.last_activity_date,
    )
