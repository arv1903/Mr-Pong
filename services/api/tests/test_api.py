"""Contract and endpoint tests for services.api."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml", "src")),
)
sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")),
)

from services.api.main import handle_analyze_session, handle_health


class TestMrPongApi(unittest.TestCase):
    def test_health_endpoint_contract(self) -> None:
        status, body = handle_health()
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok", "service": "mr-pong-api"})

    def test_analyze_session_returns_200_for_valid_rally(self) -> None:
        payload = {
            "session_id": "api-sess-101",
            "calibration": {
                "camera_preset": "end_line",
                "top_left": {"u": 300.0, "v": 200.0},
                "top_right": {"u": 980.0, "v": 200.0},
                "bottom_right": {"u": 1120.0, "v": 720.0},
                "bottom_left": {"u": 160.0, "v": 720.0},
            },
            "ball_observations": [
                {"frame_index": 1, "timestamp_ms": 16.6, "u": 640.0, "v": 260.0, "confidence": 0.91},
                {"frame_index": 2, "timestamp_ms": 33.3, "u": 640.0, "v": 285.0, "confidence": 0.95},
                {"frame_index": 3, "timestamp_ms": 50.0, "u": 640.0, "v": 255.0, "confidence": 0.93},
            ],
            "pose_frames": [],
        }
        status, body = handle_analyze_session(payload)
        self.assertEqual(status, 200)
        self.assertEqual(body["session_id"], "api-sess-101")
        self.assertEqual(body["camera_preset"], "end_line")
        self.assertEqual(len(body["bounces"]), 1)
        self.assertEqual(body["bounces"][0]["depth_zone"], "deep")

    def test_analyze_session_rejects_invalid_camera_preset(self) -> None:
        payload = {
            "session_id": "api-sess-bad",
            "calibration": {
                "camera_preset": "overhead_drone",
                "top_left": {"u": 100.0, "v": 100.0},
                "top_right": {"u": 500.0, "v": 100.0},
                "bottom_right": {"u": 500.0, "v": 400.0},
                "bottom_left": {"u": 100.0, "v": 400.0},
            },
        }
        status, body = handle_analyze_session(payload)
        self.assertEqual(status, 422)
        self.assertEqual(body["error"], "validation_error")

    def test_analyze_session_rejects_missing_bearer_token(self) -> None:
        status, body = handle_analyze_session({"session_id": "s1"}, auth_header=None)
        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "unauthorized")


if __name__ == "__main__":
    unittest.main()
