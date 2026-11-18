"""FastAPI entrypoint for Mr-Pong rally session analysis."""

from __future__ import annotations

import os
import sys
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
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
from services.api.schemas import (  # noqa: E402
    AnalyzeSessionRequestSchema,
    AnalyzeSessionResponseSchema,
    ErrorResponseSchema,
    HealthResponseSchema,
    parse_analyze_session_payload,
    serialize_analysis_result,
)

MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024

app = FastAPI(
    title="Mr-Pong Analysis API",
    version="0.1.0",
    description=(
        "Hybrid computer vision (4-corner ITTF homography, TrackNet bounce detection, "
        "pose stroke classification) and deterministic biomechanical coaching service."
    ),
)


@app.middleware("http")
async def enforce_max_request_body_size(request: Request, call_next: Any) -> Any:
    """Reject oversized HTTP request bodies exceeding MAX_REQUEST_BODY_BYTES with 413."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > MAX_REQUEST_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": "payload_too_large",
                        "detail": f"Request payload exceeds {MAX_REQUEST_BODY_BYTES} bytes",
                    },
                )
        except ValueError:
            pass
    return await call_next(request)


@app.exception_handler(JwtAuthError)
async def handle_jwt_auth_error(_request: Request, exc: JwtAuthError) -> JSONResponse:
    """Return HTTP 401 on missing, expired, or invalid Supabase Bearer JWTs."""
    return JSONResponse(
        status_code=401,
        content={"error": "unauthorized", "detail": exc.detail},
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
        session_id, calibration, ball_observations, pose_frames = (
            parse_analyze_session_payload(payload)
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


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
