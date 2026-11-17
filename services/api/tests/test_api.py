"""Contract, FastAPI endpoint, Pydantic schema, and Supabase JWT auth tests for services.api."""

from __future__ import annotations

import os
import sys
import time
from typing import Any
import unittest
from unittest.mock import MagicMock, patch

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
import jwt

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml", "src")),
)
sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")),
)

from services.api.auth import JwtAuthError, verify_supabase_jwt  # noqa: E402
from services.api.main import app, handle_analyze_session, handle_health  # noqa: E402


def _valid_rally_payload() -> dict[str, Any]:
    return {
        "session_id": "api-sess-101",
        "calibration": {
            "camera_preset": "end_line",
            "top_left": {"u": 300.0, "v": 200.0},
            "top_right": {"u": 980.0, "v": 200.0},
            "bottom_right": {"u": 1120.0, "v": 720.0},
            "bottom_left": {"u": 160.0, "v": 720.0},
        },
        "ball_observations": [
            {
                "frame_index": 1,
                "timestamp_ms": 16.6,
                "u": 640.0,
                "v": 260.0,
                "confidence": 0.91,
            },
            {
                "frame_index": 2,
                "timestamp_ms": 33.3,
                "u": 640.0,
                "v": 285.0,
                "confidence": 0.95,
            },
            {
                "frame_index": 3,
                "timestamp_ms": 50.0,
                "u": 640.0,
                "v": 255.0,
                "confidence": 0.93,
            },
        ],
        "pose_frames": [],
    }


class TestMrPongApi(unittest.TestCase):
    def setUp(self) -> None:
        self._signing_key = os.urandom(32).hex()
        self._prev_env = os.environ.get("SUPABASE_JWT_SECRET")
        os.environ["SUPABASE_JWT_SECRET"] = self._signing_key
        self.client = TestClient(app)

    def tearDown(self) -> None:
        if self._prev_env is None:
            os.environ.pop("SUPABASE_JWT_SECRET", None)
        else:
            os.environ["SUPABASE_JWT_SECRET"] = self._prev_env

    def _mint_hs256_jwt(
        self,
        *,
        sub: str = "00000000-0000-0000-0000-0000000000a1",
        aud: str = "authenticated",
        exp_offset_s: int = 3600,
        signing_key: str | None = None,
    ) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "sub": sub,
            "aud": aud,
            "role": "authenticated",
            "email": "tenant-a@mr-pong.local",
            "iat": now,
            "exp": now + exp_offset_s,
        }
        key = signing_key if signing_key is not None else self._signing_key
        return jwt.encode(claims, key, algorithm="HS256")

    def test_health_endpoint_contract(self) -> None:
        status, body = handle_health()
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok", "service": "mr-pong-api"})

        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "mr-pong-api"})

    def test_openapi_schema_exposes_health_and_analyze_contracts(self) -> None:
        response = self.client.get("/openapi.json")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertIn("/health", schema["paths"])
        self.assertIn("/api/v1/sessions/analyze", schema["paths"])
        self.assertIn("AnalyzeSessionRequestSchema", schema["components"]["schemas"])
        self.assertIn("AnalyzeSessionResponseSchema", schema["components"]["schemas"])

    def test_analyze_session_returns_200_for_valid_rally(self) -> None:
        token = self._mint_hs256_jwt()
        payload = _valid_rally_payload()
        status, body = handle_analyze_session(payload, auth_header=f"Bearer {token}")
        self.assertEqual(status, 200)
        self.assertEqual(body["session_id"], "api-sess-101")
        self.assertEqual(body["camera_preset"], "end_line")
        self.assertEqual(len(body["bounces"]), 1)
        self.assertEqual(body["bounces"][0]["depth_zone"], "deep")

        http_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(http_res.status_code, 200)
        http_body = http_res.json()
        self.assertEqual(http_body["session_id"], "api-sess-101")
        self.assertEqual(len(http_body["bounces"]), 1)
        self.assertEqual(http_body["bounces"][0]["depth_zone"], "deep")

    def test_analyze_session_rejects_invalid_camera_preset(self) -> None:
        token = self._mint_hs256_jwt()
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
        status, body = handle_analyze_session(payload, auth_header=f"Bearer {token}")
        self.assertEqual(status, 422)
        self.assertEqual(body["error"], "validation_error")

        http_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(http_res.status_code, 422)
        self.assertEqual(http_res.json()["error"], "validation_error")

    def test_analyze_session_rejects_collinear_calibration_quad(self) -> None:
        token = self._mint_hs256_jwt()
        payload = {
            "session_id": "api-sess-collinear",
            "calibration": {
                "camera_preset": "side_diagonal",
                "top_left": {"u": 100.0, "v": 100.0},
                "top_right": {"u": 200.0, "v": 100.0},
                "bottom_right": {"u": 300.0, "v": 100.0},
                "bottom_left": {"u": 400.0, "v": 100.0},
            },
        }
        http_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(http_res.status_code, 422)
        self.assertEqual(http_res.json()["error"], "validation_error")

    def test_analyze_session_rejects_missing_bearer_token(self) -> None:
        status, body = handle_analyze_session({"session_id": "s1"}, auth_header=None)
        self.assertEqual(status, 401)
        self.assertEqual(body["error"], "unauthorized")

        http_res = self.client.post("/api/v1/sessions/analyze", json=_valid_rally_payload())
        self.assertEqual(http_res.status_code, 401)
        self.assertEqual(http_res.json()["error"], "unauthorized")

    def test_analyze_session_rejects_expired_wrong_audience_and_bad_signature_jwt(self) -> None:
        payload = _valid_rally_payload()

        expired_token = self._mint_hs256_jwt(exp_offset_s=-120)
        expired_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        self.assertEqual(expired_res.status_code, 401)
        self.assertIn("expired", expired_res.json()["detail"].lower())

        wrong_aud_token = self._mint_hs256_jwt(aud="anon")
        wrong_aud_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {wrong_aud_token}"},
        )
        self.assertEqual(wrong_aud_res.status_code, 401)
        self.assertIn("audience", wrong_aud_res.json()["detail"].lower())

        wrong_sig_token = self._mint_hs256_jwt(signing_key=os.urandom(32).hex())
        wrong_sig_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {wrong_sig_token}"},
        )
        self.assertEqual(wrong_sig_res.status_code, 401)
        self.assertEqual(wrong_sig_res.json()["error"], "unauthorized")

        empty_sub_token = self._mint_hs256_jwt(sub="   ")
        empty_sub_res = self.client.post(
            "/api/v1/sessions/analyze",
            json=payload,
            headers={"Authorization": f"Bearer {empty_sub_token}"},
        )
        self.assertEqual(empty_sub_res.status_code, 401)

    def test_verify_supabase_jwt_supports_asymmetric_es256_jwks(self) -> None:
        private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = private_key.public_key()
        other_private_key = ec.generate_private_key(ec.SECP256R1())

        now = int(time.time())
        claims = {
            "sub": "00000000-0000-0000-0000-0000000000b2",
            "aud": "authenticated",
            "role": "authenticated",
            "email": "tenant-b@mr-pong.local",
            "iat": now,
            "exp": now + 3600,
        }
        valid_es256 = jwt.encode(
            claims, private_key, algorithm="ES256", headers={"kid": "sb-key-1"}
        )
        wrong_es256 = jwt.encode(
            claims, other_private_key, algorithm="ES256", headers={"kid": "sb-key-1"}
        )

        fake_signing_key = MagicMock()
        fake_signing_key.key = public_key
        fake_jwk_client = MagicMock()
        fake_jwk_client.get_signing_key_from_jwt.return_value = fake_signing_key

        with patch("services.api.auth._get_jwk_client", return_value=fake_jwk_client):
            user = verify_supabase_jwt(
                valid_es256,
                supabase_url="https://example.supabase.co",
            )
            self.assertEqual(user.user_id, "00000000-0000-0000-0000-0000000000b2")
            self.assertEqual(user.email, "tenant-b@mr-pong.local")

            with self.assertRaises(JwtAuthError):
                verify_supabase_jwt(
                    wrong_es256,
                    supabase_url="https://example.supabase.co",
                )


if __name__ == "__main__":
    unittest.main()
