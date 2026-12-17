"""Pure streak and activity-summary computation for the Mr-Pong home summary endpoint.

All date reasoning happens on UTC calendar dates. Supabase stores `sessions.created_at`
with a `CURRENT_TIMESTAMP` default, which Postgres emits in UTC, so every timestamp is
normalized to a UTC `date` before streaks are counted. This keeps day boundaries stable
regardless of the caller's local timezone.

A streak is a run of consecutive UTC calendar days on which the user created at least one
session. The *current* streak is only "alive" if its most recent day is today or yesterday
(UTC): a user who trained yesterday has not yet broken their streak today, but one whose last
activity was two or more days ago has. This module has no FastAPI, Pydantic, or network
dependencies so the logic can be unit tested in isolation.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any


@dataclass(frozen=True)
class ActivitySummary:
    """Computed home-summary metrics for a single authenticated user."""

    current_streak_days: int
    longest_streak_days: int
    streak_is_active: bool
    total_sessions: int
    completed_sessions: int
    active_days: int
    last_activity_date: date | None


def parse_utc_date(value: Any) -> date | None:
    """Return the UTC calendar date of an ISO-8601 / Postgres timestamp, or None if unparseable.

    Accepts the shapes Postgres and PostgREST emit for a `TEXT` timestamp column: a trailing
    `Z`, an explicit offset, a space separator between date and time, or a bare date. A naive
    timestamp (no offset) is treated as UTC, matching `CURRENT_TIMESTAMP`.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        return value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        normalized = text.replace(" ", "T", 1) if "T" not in text else text
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(normalized)
        except ValueError:
            # Fall back to a bare date (e.g. "2026-11-01").
            try:
                return date.fromisoformat(text[:10])
            except ValueError:
                return None
    else:
        return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).date()


def _longest_consecutive_run(sorted_days: list[date]) -> int:
    """Length of the longest run of consecutive calendar days in an ascending unique list."""
    if not sorted_days:
        return 0
    longest = 1
    run = 1
    for previous, current in zip(sorted_days, sorted_days[1:], strict=False):
        if (current - previous).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1
    return longest


def _current_streak(sorted_days: list[date], today: date) -> tuple[int, bool]:
    """Current streak length and whether it is still active as of `today` (UTC).

    The streak is active when the most recent activity day is today or yesterday. From that
    anchor, walk backward counting consecutive days. Future-dated days (ahead of `today`) are
    ignored so a clock skew in stored data cannot inflate the streak.
    """
    days_at_or_before_today = [d for d in sorted_days if d <= today]
    if not days_at_or_before_today:
        return 0, False

    most_recent = days_at_or_before_today[-1]
    gap_from_today = (today - most_recent).days
    if gap_from_today > 1:
        return 0, False

    streak = 1
    expected = most_recent
    for day in reversed(days_at_or_before_today[:-1]):
        expected = expected.fromordinal(expected.toordinal() - 1)
        if day == expected:
            streak += 1
        else:
            break
    return streak, True


def compute_streak(activity_dates: Iterable[date], today: date) -> tuple[int, int, bool]:
    """Return (current_streak, longest_streak, is_active) for a set of activity dates.

    Edge cases handled:
      - No activity -> (0, 0, False).
      - Last activity today or yesterday -> active current streak.
      - Last activity two or more days ago -> current streak 0, not active, longest preserved.
    """
    unique_sorted = sorted(set(activity_dates))
    if not unique_sorted:
        return 0, 0, False
    longest = _longest_consecutive_run(unique_sorted)
    current, is_active = _current_streak(unique_sorted, today)
    return current, longest, is_active


def summarize_sessions(
    session_rows: Iterable[dict[str, Any]],
    *,
    today: date,
    completed_status: str = "completed",
) -> ActivitySummary:
    """Aggregate raw session rows into an ActivitySummary.

    Each row is expected to carry at least `created_at`; `status` is optional and only used to
    count completed sessions. Rows with an unparseable `created_at`, or one dated after `today`
    (UTC), still count toward `total_sessions` and `completed_sessions` but contribute no
    activity date, so streaks, active days, and last-activity never reflect future timestamps.
    """
    total = 0
    completed = 0
    activity_dates: list[date] = []
    for row in session_rows:
        total += 1
        if str(row.get("status")) == completed_status:
            completed += 1
        parsed = parse_utc_date(row.get("created_at"))
        # Ignore future-dated activity (clock skew in stored rows) consistently across every
        # derived metric, matching how _current_streak already discards days after today.
        if parsed is not None and parsed <= today:
            activity_dates.append(parsed)

    current, longest, is_active = compute_streak(activity_dates, today)
    last_activity = max(activity_dates) if activity_dates else None
    return ActivitySummary(
        current_streak_days=current,
        longest_streak_days=longest,
        streak_is_active=is_active,
        total_sessions=total,
        completed_sessions=completed,
        active_days=len(set(activity_dates)),
        last_activity_date=last_activity,
    )
