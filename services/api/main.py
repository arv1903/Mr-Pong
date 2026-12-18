"""FastAPI entrypoint for Mr-Pong rally session analysis."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
import os
import sys
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import httpx
from pydantic import ValidationError
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send
import uvicorn

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml", "src")),
)

from mr_pong_ml.calibration import CalibrationError  # noqa: E402
from mr_pong_ml.pipeline import analyze_rally_session  # noqa: E402
from services.api.auth import (  # noqa: E402
    AuthenticatedUser,
    JwtAuthError,
    require_authenticated_user,
    verify_authorization_header,
    verify_supabase_jwt,
)
from services.api.guidelines import (  # noqa: E402
    GuidelineCategory,
    StorageConfigError,
    build_public_media_url,
    get_guideline,
    list_guidelines,
    resolve_storage_base_url,
)
from services.api.home_router import router as home_router  # noqa: E402
from services.api.schemas import (  # noqa: E402
    AnalyzeSessionRequestSchema,
    AnalyzeSessionResponseSchema,
    ErrorResponseSchema,
    GuidelineDetailSchema,
    GuidelineListResponseSchema,
    HealthResponseSchema,
    ProfileResponseSchema,
    UpdateProfileRequestSchema,
    parse_analyze_session_payload,
    serialize_analysis_result,
)

MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024
UPSTREAM_TIMEOUT_S = 10.0

logger = logging.getLogger("mr_pong.api")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Own one pooled httpx client for PostgREST calls."""
    async with httpx.AsyncClient(timeout=UPSTREAM_TIMEOUT_S) as client:
        application.state.http_client = client
        yield


app = FastAPI(
    lifespan=lifespan,
    title="Mr-Pong Analysis API",
    version="0.1.0",
    description=(
        "Hybrid computer vision (4-corner ITTF homography, TrackNet bounce detection, "
        "pose stroke classification) and deterministic biomechanical coaching service."
    ),
)

app.include_router(home_router)


def _payload_too_large_response() -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "error": "payload_too_large",
            "detail": f"Request payload exceeds {MAX_REQUEST_BODY_BYTES} bytes",
        },
    )


class PayloadTooLargeError(StarletteHTTPException):
    """Raised mid-read when a streamed request body exceeds MAX_REQUEST_BODY_BYTES.

    Subclasses Starlette's HTTPException because FastAPI's body reader re-raises those and
    wraps every other exception into a generic 400.
    """

    def __init__(self) -> None:
        super().__init__(
            status_code=413, detail=f"Request payload exceeds {MAX_REQUEST_BODY_BYTES} bytes"
        )


class MaxRequestBodySizeMiddleware:
    """Reject request bodies over max_bytes, by Content-Length or by bytes actually received.

    Counting received bytes also covers chunked uploads, which carry no Content-Length.
    """

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length = Headers(scope=scope).get("content-length")
        if content_length is not None:
            try:
                declared = int(content_length)
            except ValueError:
                declared = None
            if declared is not None and declared > self.max_bytes:
                await _payload_too_large_response()(scope, receive, send)
                return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise PayloadTooLargeError()
            return message

        await self.app(scope, limited_receive, send)


app.add_middleware(MaxRequestBodySizeMiddleware, max_bytes=MAX_REQUEST_BODY_BYTES)


@app.exception_handler(PayloadTooLargeError)
async def handle_payload_too_large(_request: Request, _exc: PayloadTooLargeError) -> JSONResponse:
    """Return HTTP 413 with the standard envelope when a streamed body exceeds the limit."""
    return _payload_too_large_response()


@app.exception_handler(JwtAuthError)
async def handle_jwt_auth_error(_request: Request, exc: JwtAuthError) -> JSONResponse:
    """Return HTTP 401 on missing, expired, or invalid Supabase Bearer JWTs."""
    return JSONResponse(
        status_code=401,
        content={"error": "unauthorized", "detail": exc.detail},
    )


@app.exception_handler(StorageConfigError)
async def handle_storage_config_error(_request: Request, exc: StorageConfigError) -> JSONResponse:
    """Return HTTP 503 when Supabase Storage is not configured for media URLs."""
    return JSONResponse(
        status_code=503,
        content={"error": "storage_unconfigured", "detail": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return HTTP 422 with structured validation_error envelope on invalid payloads."""
    return JSONResponse(
        status_code=422,
        content={"error": "validation_error", "detail": str(exc)},
    )


@app.exception_handler(ValidationError)
@app.exception_handler(CalibrationError)
@app.exception_handler(ValueError)
async def handle_domain_validation_error(_request: Request, exc: Exception) -> JSONResponse:
    """Return HTTP 422 when calibration geometry or domain bounds are violated."""
    return JSONResponse(
        status_code=422,
        content={"error": "validation_error", "detail": str(exc)},
    )


def handle_health() -> tuple[int, dict[str, str]]:
    """Return service readiness status."""
    return 200, {"status": "ok", "service": "mr-pong-api"}


def handle_analyze_session(
    payload: dict[str, Any],
    auth_header: str | None = None,
    *,
    jwt_secret: str | None = None,
) -> tuple[int, dict[str, Any]]:
    """Verify Supabase JWT, validate payload, and execute mr_pong_ml pipeline."""
    token = verify_authorization_header(auth_header)
    if token is None:
        return 401, {
            "error": "unauthorized",
            "detail": "Missing or invalid Bearer token",
        }
    try:
        verify_supabase_jwt(token, jwt_secret=jwt_secret)
    except JwtAuthError as exc:
        return 401, {
            "error": "unauthorized",
            "detail": exc.detail,
        }
    try:
        session_id, calibration, ball_observations, pose_frames = parse_analyze_session_payload(
            payload
        )
        result = analyze_rally_session(
            session_id=session_id,
            calibration=calibration,
            ball_observations=ball_observations,
            pose_frames=pose_frames,
        )
        return 200, serialize_analysis_result(result)
    except (KeyError, TypeError, ValueError, ValidationError) as exc:
        return 422, {"error": "validation_error", "detail": str(exc)}


def _guideline_summary(entry: Any) -> dict[str, Any]:
    return {
        "slug": entry.slug,
        "title": entry.title,
        "category": entry.category,
        "summary": entry.summary,
        "related_rule_ids": list(entry.related_rule_ids),
    }


@app.get("/health", response_model=HealthResponseSchema)
def get_health() -> dict[str, str]:
    """Readiness probe endpoint."""
    _status, body = handle_health()
    return body


@app.post(
    "/api/v1/sessions/analyze",
    response_model=AnalyzeSessionResponseSchema,
    responses={
        401: {"model": ErrorResponseSchema},
        422: {"model": ErrorResponseSchema},
    },
)
def post_analyze_session(
    request: AnalyzeSessionRequestSchema,
    _user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> dict[str, Any]:
    """Run 4-corner ITTF homography, TrackNet bounce detection, pose strokes & coaching."""
    session_id, calibration, ball_observations, pose_frames = request.to_domain()
    result = analyze_rally_session(
        session_id=session_id,
        calibration=calibration,
        ball_observations=ball_observations,
        pose_frames=pose_frames,
    )
    return serialize_analysis_result(result)


def _profile_from_upstream_rows(
    response: httpx.Response, *, operation: str, failure_detail: str
) -> JSONResponse:
    """Map a 200 PostgREST profiles response onto the enforced ProfileResponseSchema."""
    upstream_error = JSONResponse(
        status_code=502,
        content={"error": "upstream_error", "detail": failure_detail},
    )
    try:
        rows = response.json()
    except ValueError:
        logger.error(
            "Supabase profiles %s returned a non-JSON body (content-type %s)",
            operation,
            response.headers.get("content-type"),
        )
        return upstream_error
    if not isinstance(rows, list):
        logger.error(
            "Supabase profiles %s returned %s instead of a row list",
            operation,
            type(rows).__name__,
        )
        return upstream_error
    if not rows:
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "detail": "Profile not found"},
        )
    try:
        profile = ProfileResponseSchema.model_validate(rows[0])
    except ValidationError as exc:
        logger.error(
            "Supabase profiles %s row does not match ProfileResponseSchema: %s",
            operation,
            exc.errors(include_url=False, include_input=False),
        )
        return upstream_error
    return JSONResponse(status_code=200, content=profile.model_dump(mode="json"))


@app.get(
    "/api/v1/profile",
    response_model=ProfileResponseSchema,
    responses={
        401: {"model": ErrorResponseSchema},
        404: {"model": ErrorResponseSchema},
        500: {"model": ErrorResponseSchema},
        502: {"model": ErrorResponseSchema},
    },
)
async def get_profile(
    raw: Request,
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> JSONResponse:
    """Retrieve the authenticated user's profile settings via RLS-protected query."""
    supabase_url = os.environ.get("SUPABASE_URL", "")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "")

    if not supabase_url or not anon_key:
        return JSONResponse(
            status_code=500,
            content={
                "error": "server_configuration_error",
                "detail": "Server configuration missing SUPABASE_URL or SUPABASE_ANON_KEY",
            },
        )

    try:
        response = await raw.app.state.http_client.get(
            f"{supabase_url.rstrip('/')}/rest/v1/profiles",
            headers={
                "apikey": anon_key,
                "Authorization": f"Bearer {user.raw_token}",
            },
            params={"id": f"eq.{user.user_id}", "select": "*"},
        )

        if response.status_code == 200:
            return _profile_from_upstream_rows(
                response, operation="GET", failure_detail="Failed to fetch profile from database"
            )
        elif response.status_code in (401, 403):
            return JSONResponse(
                status_code=401,
                content={"error": "unauthorized", "detail": "Authentication failed"},
            )
        else:
            # Upstream text is logged server-side only
            logger.error("Supabase profiles GET failed: %s %s", response.status_code, response.text)
            return JSONResponse(
                status_code=502,
                content={
                    "error": "upstream_error",
                    "detail": "Failed to fetch profile from database",
                },
            )
    except httpx.RequestError as exc:
        logger.error("Supabase request error: %s", exc)
        return JSONResponse(
            status_code=502,
            content={"error": "upstream_error", "detail": "Database connection failed"},
        )


@app.patch(
    "/api/v1/profile",
    response_model=ProfileResponseSchema,
    responses={
        401: {"model": ErrorResponseSchema},
        404: {"model": ErrorResponseSchema},
        409: {"model": ErrorResponseSchema},
        422: {"model": ErrorResponseSchema},
        500: {"model": ErrorResponseSchema},
        502: {"model": ErrorResponseSchema},
    },
)
async def update_profile(
    request: UpdateProfileRequestSchema,
    raw: Request,
    user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)],
) -> JSONResponse:
    """Update the authenticated user's profile settings via RLS-protected mutation."""
    supabase_url = os.environ.get("SUPABASE_URL", "")
    anon_key = os.environ.get("SUPABASE_ANON_KEY", "")

    if not supabase_url or not anon_key:
        return JSONResponse(
            status_code=500,
            content={
                "error": "server_configuration_error",
                "detail": "Server configuration missing SUPABASE_URL or SUPABASE_ANON_KEY",
            },
        )

    update_fields = request.model_dump(mode="json", exclude_unset=True)
    if not update_fields:
        return JSONResponse(
            status_code=422,
            content={"error": "validation_error", "detail": "No fields provided to update"},
        )

    # Do NOT set updated_at - migration 0004 trigger handles it

    try:
        response = await raw.app.state.http_client.patch(
            f"{supabase_url.rstrip('/')}/rest/v1/profiles",
            headers={
                "apikey": anon_key,
                "Authorization": f"Bearer {user.raw_token}",
                "Content-Type": "application/json",
                "Prefer": "return=representation",
            },
            params={"id": f"eq.{user.user_id}"},
            json=update_fields,
        )

        if response.status_code == 200:
            return _profile_from_upstream_rows(
                response, operation="PATCH", failure_detail="Failed to update profile in database"
            )
        elif response.status_code in (401, 403):
            return JSONResponse(
                status_code=401,
                content={"error": "unauthorized", "detail": "Authentication failed"},
            )
        elif response.status_code == 409:
            return JSONResponse(
                status_code=409,
                content={"error": "conflict", "detail": "Username already taken"},
            )
        elif response.status_code in (400, 422):
            # PostgREST validation error (e.g., CHECK constraint violation)
            logger.error("Supabase profiles PATCH validation failed: %s", response.text)
            return JSONResponse(
                status_code=422,
                content={"error": "validation_error", "detail": "Invalid profile data"},
            )
        else:
            logger.error(
                "Supabase profiles PATCH failed: %s %s", response.status_code, response.text
            )
            return JSONResponse(
                status_code=502,
                content={
                    "error": "upstream_error",
                    "detail": "Failed to update profile in database",
                },
            )
    except httpx.RequestError as exc:
        logger.error("Supabase request error: %s", exc)
        return JSONResponse(
            status_code=502,
            content={"error": "upstream_error", "detail": "Database connection failed"},
        )


@app.get(
    "/api/v1/guidelines",
    response_model=GuidelineListResponseSchema,
    responses={422: {"model": ErrorResponseSchema}},
)
def get_guidelines(category: GuidelineCategory | None = None) -> dict[str, Any]:
    """List public guidelines, optionally filtered by category."""
    return {"items": [_guideline_summary(g) for g in list_guidelines(category)]}


@app.get(
    "/api/v1/guidelines/{slug}",
    response_model=GuidelineDetailSchema,
    responses={404: {"model": ErrorResponseSchema}, 503: {"model": ErrorResponseSchema}},
)
def get_guideline_detail(slug: str) -> Any:
    """Return one guideline with steps and public media URLs."""
    entry = get_guideline(slug)
    if entry is None:
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "detail": f"Guideline '{slug}' not found"},
        )
    base_url = resolve_storage_base_url() if entry.media else ""
    return {
        **_guideline_summary(entry),
        "steps": list(entry.steps),
        "media": [
            {
                "kind": m.kind,
                "url": build_public_media_url(base_url, m.path),
                "alt_text": m.alt_text,
            }
            for m in entry.media
        ],
    }


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
