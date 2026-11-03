"""HTTP API entrypoint for Mr-Pong rally session analysis."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import sys
from typing import Any

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml", "src")),
)

from mr_pong_ml.pipeline import analyze_rally_session
from services.api.schemas import parse_analyze_session_payload, serialize_analysis_result


MAX_REQUEST_BODY_BYTES = 2 * 1024 * 1024


def verify_authorization_header(auth_header: str | None) -> str | None:
    """Verify Bearer JWT token presence and structure; return extracted token or None."""
    if not auth_header or not isinstance(auth_header, str):
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return None
    return parts[1].strip()


def handle_health() -> tuple[int, dict[str, str]]:
    """Return service readiness status."""
    return 200, {"status": "ok", "service": "mr-pong-api"}


def handle_analyze_session(
    payload: dict[str, Any],
    auth_header: str | None = "Bearer dev-session-token",
) -> tuple[int, dict[str, Any]]:
    """Verify auth, validate request payload, and execute mr_pong_ml pipeline."""
    if verify_authorization_header(auth_header) is None:
        return 401, {
            "error": "unauthorized",
            "detail": "Missing or invalid Bearer token",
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
    except (KeyError, TypeError, ValueError) as exc:
        return 422, {"error": "validation_error", "detail": str(exc)}

class MrPongRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            status, body = handle_health()
        else:
            status, body = 404, {"error": "not_found"}
        self._write_json(status, body)

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/v1/sessions/analyze":
            self._write_json(404, {"error": "not_found"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_REQUEST_BODY_BYTES:
            self._write_json(413, {"error": "payload_too_large"})
            return
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            self._write_json(400, {"error": "invalid_json", "detail": str(exc)})
            return
        auth_header = self.headers.get("Authorization")
        status, body = handle_analyze_session(payload, auth_header=auth_header)
        self._write_json(status, body)

    def _write_json(self, status: int, body: dict[str, Any]) -> None:
        encoded = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    server = HTTPServer(("127.0.0.1", port), MrPongRequestHandler)
    print(f"Mr-Pong API listening on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
