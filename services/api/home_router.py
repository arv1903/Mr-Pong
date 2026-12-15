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


def _server_configuration_error() -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": "server_configuration_error",
            "detail": "Server configuration missing SUPABASE_URL or SUPABASE_ANON_KEY",
        },
    )


def _summary_from_upstream_rows(response: httpx.Response) -> JSONResponse:
    """Map a 200 PostgREST sessions response onto the HomeSummaryResponseSchema.

    An empty row list is a valid result (a user with zero sessions), yielding a zeroed
    summary rather than a 404. A non-JSON or non-list body is treated as an upstream fault.
    """
    upstream_error = JSONResponse(
        status_code=502,
        content={"error": "upstream_error", "detail": "Failed to fetch sessions from database"},
    )
    try:
        rows = response.json()
    except ValueError:
        logger.error(
            "Supabase sessions GET returned a non-JSON body (content-type %s)",
            response.headers.get("content-type"),
        )
        return upstream_error
    if not isinstance(rows, list):
        logger.error(
            "Supabase sessions GET returned %s instead of a row list", type(rows).__name__
        )
        return upstream_error

    today = datetime.now(UTC).date()
    summary = summarize_sessions(
        (row for row in rows if isinstance(row, dict)), today=today
    )
    body: HomeSummaryResponseSchema = summary_to_response(summary)
    return JSONResponse(status_code=200, content=body.model_dump(mode="json"))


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

    try:
        response: httpx.Response = await raw.app.state.http_client.get(
            f"{supabase_url.rstrip('/')}/rest/v1/sessions",
            headers={
                "apikey": anon_key,
                "Authorization": f"Bearer {user.raw_token}",
            },
            params={"select": "created_at,status", "order": "created_at.asc"},
        )
    except httpx.RequestError as exc:
        logger.error("Supabase request error: %s", exc)
        return JSONResponse(
            status_code=502,
            content={"error": "upstream_error", "detail": "Database connection failed"},
        )

    if response.status_code == 200:
        return _summary_from_upstream_rows(response)
    if response.status_code in (401, 403):
        return JSONResponse(
            status_code=401,
            content={"error": "unauthorized", "detail": "Authentication failed"},
        )
    logger.error("Supabase sessions GET failed: %s %s", response.status_code, response.text)
    return JSONResponse(
        status_code=502,
        content={"error": "upstream_error", "detail": "Failed to fetch sessions from database"},
    )
