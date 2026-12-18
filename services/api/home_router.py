"""FastAPI router for the Mr-Pong home summary & streak endpoint (GET /api/v1/home/summary).

Standalone APIRouter so it can be mounted from main.py with a single include_router call,
without editing the existing route handlers. Session rows are fetched from PostgREST through
the application's shared httpx client, forwarding the caller's Supabase JWT so the
`sessions_owner_policy` RLS policy scopes the result to the authenticated user. Error mapping
mirrors the profile routes: upstream bodies are logged server-side only, never returned.
"""

from __future__ import annotations

from datetime import UTC, datetime
import logging
import os
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
import httpx

from services.api.auth import AuthenticatedUser, require_authenticated_user
from services.api.home_schemas import HomeSummaryResponseSchema, summary_to_response
from services.api.schemas import ErrorResponseSchema
from services.api.streak import summarize_sessions

logger = logging.getLogger("mr_pong.api")

router = APIRouter()

# PostgREST caps a single response at `max_rows` (supabase/config.toml sets 1000). To avoid
# silently truncating users with more than one page of sessions, rows are fetched in Range-paged
# requests of this size until a short page signals the end. The page size matches the server cap
# so a full page costs the fewest round trips; a safety cap bounds worst-case pagination.
SESSIONS_PAGE_SIZE = 1000
MAX_SESSION_PAGES = 1000


def _server_configuration_error() -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": "server_configuration_error",
            "detail": "Server configuration missing SUPABASE_URL or SUPABASE_ANON_KEY",
        },
    )


def _summary_from_rows(rows: list[dict]) -> JSONResponse:
    """Map collected PostgREST session rows onto the HomeSummaryResponseSchema.

    An empty row list is a valid result (a user with zero sessions), yielding a zeroed
    summary rather than a 404.
    """
    today = datetime.now(UTC).date()
    summary = summarize_sessions(rows, today=today)
    body: HomeSummaryResponseSchema = summary_to_response(summary)
    return JSONResponse(status_code=200, content=body.model_dump(mode="json"))


def _decode_rows(response: httpx.Response) -> list[dict] | None:
    """Return the dict rows from a PostgREST page, or None if the body is not a JSON list.

    Non-dict items inside the list are dropped so a malformed element cannot crash aggregation;
    a non-JSON or non-list body is treated as an upstream fault by returning None.
    """
    try:
        payload = response.json()
    except ValueError:
        logger.error(
            "Supabase sessions GET returned a non-JSON body (content-type %s)",
            response.headers.get("content-type"),
        )
        return None
    if not isinstance(payload, list):
        logger.error(
            "Supabase sessions GET returned %s instead of a row list", type(payload).__name__
        )
        return None
    return [row for row in payload if isinstance(row, dict)]


@router.get(
    "/api/v1/home/summary",
    response_model=HomeSummaryResponseSchema,
    responses={
        401: {"model": ErrorResponseSchema},
        500: {"model": ErrorResponseSchema},
        502: {"model": ErrorResponseSchema},
    },
)
async def get_home_summary(
    raw: Request,
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> JSONResponse:
    """Return the authenticated user's streak and session totals for the home dashboard."""
    supabase_url = os.environ.get("SUPABASE_URL", "")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "")

    if not supabase_url or not anon_key:
        return _server_configuration_error()

    sessions_url = f"{supabase_url.rstrip('/')}/rest/v1/sessions"
    base_headers = {
        "apikey": anon_key,
        "Authorization": f"Bearer {user.raw_token}",
        # `Prefer: count=exact` makes PostgREST return the true 206-vs-200 Range semantics this
        # pager relies on: a truncated page (more rows remain) comes back as HTTP 206, and the
        # final/complete page as HTTP 200. Without it, PostgREST answers a satisfiable Range with
        # HTTP 200 and `Content-Range: 0-999/*`, so page 0 looks complete and users with more than
        # `max_rows` sessions are silently truncated (QA: SCRUM-59).
        "Prefer": "count=exact",
    }
    upstream_error = JSONResponse(
        status_code=502,
        content={"error": "upstream_error", "detail": "Failed to fetch sessions from database"},
    )

    collected: list[dict] = []
    # Walk PostgREST pages via the Range header until a short page ends the result set, so users
    # with more than `max_rows` sessions are not silently truncated (QA: SCRUM-59).
    for page in range(MAX_SESSION_PAGES):
        start = page * SESSIONS_PAGE_SIZE
        end = start + SESSIONS_PAGE_SIZE - 1
        try:
            response: httpx.Response = await raw.app.state.http_client.get(
                sessions_url,
                headers={
                    **base_headers,
                    "Range-Unit": "items",
                    "Range": f"{start}-{end}",
                },
                params={"select": "created_at,status", "order": "created_at.asc"},
            )
        except httpx.RequestError as exc:
            logger.error("Supabase request error: %s", exc)
            return JSONResponse(
                status_code=502,
                content={"error": "upstream_error", "detail": "Database connection failed"},
            )

        if response.status_code in (401, 403):
            return JSONResponse(
                status_code=401,
                content={"error": "unauthorized", "detail": "Authentication failed"},
            )
        if response.status_code not in (200, 206):
            logger.error(
                "Supabase sessions GET failed: %s %s", response.status_code, response.text
            )
            return upstream_error

        rows = _decode_rows(response)
        if rows is None:
            return upstream_error

        collected.extend(rows)
        # A page shorter than the requested size (including an empty page) is the last one.
        # PostgREST signals the full set with HTTP 200; a truncated page uses 206.
        if len(rows) < SESSIONS_PAGE_SIZE or response.status_code == 200:
            break
    else:
        logger.error(
            "Supabase sessions pagination exceeded %s pages for a single user", MAX_SESSION_PAGES
        )
        return upstream_error

    return _summary_from_rows(collected)
