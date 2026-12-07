"""Contract, FastAPI endpoint, Pydantic schema, and Supabase JWT auth tests for services.api."""

from __future__ import annotations

from collections.abc import Iterator
import json
import os
import sys
import time
from typing import Any
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
import httpx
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
from services.api.main import (  # noqa: E402
    MAX_REQUEST_BODY_BYTES,
    app,
    handle_analyze_session,
    handle_health,
)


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

    # ---- profile endpoints (httpx mocked; asserts what is sent upstream) ----

    _USER_ID = "00000000-0000-0000-0000-0000000000a1"

    def _profile_row(self, **overrides: Any) -> dict[str, Any]:
        row: dict[str, Any] = {
            "id": self._USER_ID,
            "email": "tenant-a@mr-pong.local",
            "display_name": "Player Tenant A",
            "username": "tenant_a",
            "bio": "Bio text",
            "club": "ITTF Club Jakarta",
            "height_cm": 175.0,
            "dominant_hand": "right",
            "grip_type": "shakehand",
            "playing_style": "offensive",
            "preferred_camera_preset": "side_diagonal",
            "avatar_url": None,
            "created_at": "2026-11-01T00:00:00Z",
            "updated_at": "2026-11-01T00:00:00Z",
        }
        row.update(overrides)
        return row

    def _upstream(
        self,
        method: str,
        *,
        status: int = 200,
        json_body: Any = None,
        text: str = "",
        content: bytes | None = None,
        side_effect: Exception | None = None,
    ) -> AsyncMock:
        """Install a fake shared PostgREST client and return the mocked method."""
        env = patch.dict(
            os.environ,
            {"SUPABASE_URL": "https://test.supabase.co", "SUPABASE_ANON_KEY": "test-anon-key"},
        )
        env.start()
        self.addCleanup(env.stop)
        if content is not None:
            response = httpx.Response(status, content=content)
        elif json_body is not None:
            response = httpx.Response(status, json=json_body)
        else:
            response = httpx.Response(status, text=text)
        mocked = AsyncMock(return_value=response, side_effect=side_effect)
        client = MagicMock()
        setattr(client, method, mocked)
        app.state.http_client = client
        self.addCleanup(lambda: app.state._state.pop("http_client", None))
        return mocked

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._mint_hs256_jwt()}"}

    def test_get_profile_sends_callers_jwt_and_id_filter(self) -> None:
        token = self._mint_hs256_jwt()
        get = self._upstream("get", json_body=[self._profile_row()])

        response = self.client.get("/api/v1/profile", headers={"Authorization": f"Bearer {token}"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), self._profile_row())
        sent = get.call_args
        self.assertEqual(sent.args[0], "https://test.supabase.co/rest/v1/profiles")
        self.assertEqual(
            sent.kwargs["headers"],
            {"apikey": "test-anon-key", "Authorization": f"Bearer {token}"},
        )
        self.assertEqual(sent.kwargs["params"], {"id": f"eq.{self._USER_ID}", "select": "*"})

    def test_get_profile_returns_401_without_bearer_token(self) -> None:
        response = self.client.get("/api/v1/profile")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "unauthorized")

    def test_get_profile_returns_404_when_rls_hides_row(self) -> None:
        self._upstream("get", json_body=[])
        response = self.client.get("/api/v1/profile", headers=self._auth())
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"error": "not_found", "detail": "Profile not found"})

    def test_get_profile_maps_upstream_errors_without_leaking_body(self) -> None:
        for upstream_status, expected in ((401, 401), (403, 401), (500, 502), (503, 502)):
            with self.subTest(upstream_status=upstream_status):
                self._upstream("get", status=upstream_status, text="pg internal secret detail")
                response = self.client.get("/api/v1/profile", headers=self._auth())
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("secret", response.text)
                self.assertEqual(set(response.json()), {"error", "detail"})

    def test_get_profile_returns_502_on_request_error(self) -> None:
        self._upstream("get", side_effect=httpx.ConnectError("boom"))
        response = self.client.get("/api/v1/profile", headers=self._auth())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "upstream_error")

    def test_profile_response_strips_columns_outside_schema(self) -> None:
        self._upstream(
            "get", json_body=[self._profile_row(internal_note="secret-note", is_admin=True)]
        )
        response = self.client.get("/api/v1/profile", headers=self._auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), self._profile_row())
        self.assertNotIn("secret-note", response.text)

    def _malformed_upstream_cases(self) -> dict[str, dict[str, Any]]:
        return {
            "non-JSON body": {"content": b"<html>bad gateway</html>"},
            "object instead of row list": {"json_body": {"id": self._USER_ID}},
            "row fails schema": {"json_body": [self._profile_row(dominant_hand="ambi")]},
            "row missing required columns": {"json_body": [{"id": self._USER_ID}]},
        }

    def test_get_profile_returns_502_for_malformed_upstream_body(self) -> None:
        for name, upstream in self._malformed_upstream_cases().items():
            with self.subTest(name):
                self._upstream("get", **upstream)
                response = self.client.get("/api/v1/profile", headers=self._auth())
                self.assertEqual(response.status_code, 502)
                self.assertEqual(set(response.json()), {"error", "detail"})
                self.assertEqual(response.json()["error"], "upstream_error")
                self.assertNotIn("ambi", response.text)
                self.assertNotIn("html", response.text)

    def test_get_profile_returns_500_envelope_when_anon_key_missing(self) -> None:
        with patch.dict(os.environ, {"SUPABASE_URL": "https://test.supabase.co"}):
            os.environ.pop("SUPABASE_ANON_KEY", None)
            response = self.client.get("/api/v1/profile", headers=self._auth())
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"], "server_configuration_error")

    def test_update_profile_sends_only_provided_fields_with_callers_jwt(self) -> None:
        token = self._mint_hs256_jwt()
        payload = {
            "display_name": "Updated Name",
            "bio": "Updated bio",
            "club": "New Club",
            "height_cm": 180.0,
            "preferred_camera_preset": "end_line",
        }
        patch_call = self._upstream("patch", json_body=[self._profile_row(**payload)])

        response = self.client.patch(
            "/api/v1/profile", headers={"Authorization": f"Bearer {token}"}, json=payload
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), self._profile_row(**payload))
        sent = patch_call.call_args
        self.assertEqual(sent.kwargs["json"], payload)
        self.assertEqual(sent.kwargs["params"], {"id": f"eq.{self._USER_ID}"})
        self.assertEqual(sent.kwargs["headers"]["apikey"], "test-anon-key")
        self.assertEqual(sent.kwargs["headers"]["Authorization"], f"Bearer {token}")
        self.assertNotIn("updated_at", sent.kwargs["json"])

    def test_update_profile_clears_nullable_fields_with_explicit_null(self) -> None:
        patch_call = self._upstream(
            "patch", json_body=[self._profile_row(avatar_url=None, height_cm=None, username=None)]
        )
        payload = {"avatar_url": None, "height_cm": None, "username": None}

        response = self.client.patch("/api/v1/profile", headers=self._auth(), json=payload)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(patch_call.call_args.kwargs["json"], payload)

    def test_update_profile_rejects_null_for_not_null_columns(self) -> None:
        patch_call = self._upstream("patch", json_body=[self._profile_row()])
        for field in (
            "display_name",
            "bio",
            "club",
            "dominant_hand",
            "grip_type",
            "playing_style",
            "preferred_camera_preset",
        ):
            with self.subTest(field=field):
                response = self.client.patch(
                    "/api/v1/profile", headers=self._auth(), json={field: None}
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"], "validation_error")
                self.assertIn(field, response.json()["detail"])
        patch_call.assert_not_called()

    def test_update_profile_rejects_empty_body_unknown_fields_and_bad_values(self) -> None:
        patch_call = self._upstream("patch", json_body=[self._profile_row()])
        cases: dict[str, dict[str, Any]] = {
            "empty body": {},
            "unknown field": {"display_name": "Ok", "is_admin": True},
            "id is not writable": {"id": "someone-else"},
            "invalid dominant_hand": {"dominant_hand": "ambi"},
            "invalid grip_type": {"grip_type": "hammer"},
            "invalid playing_style": {"playing_style": "chaos"},
            "height too low": {"height_cm": 99.9},
            "height too high": {"height_cm": 300.0},
            "blank display_name": {"display_name": "   "},
            "bio too long": {"bio": "a" * 501},
            "club too long": {"club": "c" * 101},
            "username too long": {"username": "u" * 51},
        }
        for name, body in cases.items():
            with self.subTest(name):
                response = self.client.patch("/api/v1/profile", headers=self._auth(), json=body)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(set(response.json()), {"error", "detail"})
                self.assertEqual(response.json()["error"], "validation_error")
        patch_call.assert_not_called()

    def test_update_profile_accepts_boundary_lengths(self) -> None:
        payload = {"bio": "a" * 500, "club": "c" * 100, "username": "u" * 50}
        patch_call = self._upstream("patch", json_body=[self._profile_row(**payload)])
        response = self.client.patch("/api/v1/profile", headers=self._auth(), json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(patch_call.call_args.kwargs["json"], payload)

    def test_update_profile_returns_404_when_rls_hides_row(self) -> None:
        self._upstream("patch", json_body=[])
        response = self.client.patch("/api/v1/profile", headers=self._auth(), json={"bio": "x"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"], "not_found")

    def test_update_profile_maps_upstream_errors_without_leaking_body(self) -> None:
        cases = ((401, 401), (403, 401), (409, 409), (400, 422), (422, 422), (500, 502), (204, 502))
        for upstream_status, expected in cases:
            with self.subTest(upstream_status=upstream_status):
                self._upstream("patch", status=upstream_status, text="pg internal secret detail")
                response = self.client.patch(
                    "/api/v1/profile", headers=self._auth(), json={"bio": "x"}
                )
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("secret", response.text)
                self.assertEqual(set(response.json()), {"error", "detail"})

    def test_update_profile_returns_502_on_request_error(self) -> None:
        self._upstream("patch", side_effect=httpx.ConnectError("boom"))
        response = self.client.patch("/api/v1/profile", headers=self._auth(), json={"bio": "x"})
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "upstream_error")

    def test_update_profile_returns_502_for_malformed_upstream_body(self) -> None:
        for name, upstream in self._malformed_upstream_cases().items():
            with self.subTest(name):
                self._upstream("patch", **upstream)
                response = self.client.patch(
                    "/api/v1/profile", headers=self._auth(), json={"bio": "x"}
                )
                self.assertEqual(response.status_code, 502)
                self.assertEqual(set(response.json()), {"error", "detail"})
                self.assertEqual(response.json()["error"], "upstream_error")
                self.assertNotIn("ambi", response.text)
                self.assertNotIn("html", response.text)

    def test_lifespan_provides_one_shared_httpx_client(self) -> None:
        with TestClient(app) as client:
            shared = app.state.http_client
            self.assertIsInstance(shared, httpx.AsyncClient)
            client.get("/health")
            self.assertIs(app.state.http_client, shared)
        self.assertTrue(shared.is_closed)

    def test_update_profile_requires_bearer_token(self) -> None:
        response = self.client.patch("/api/v1/profile", json={"bio": "x"})
        self.assertEqual(response.status_code, 401)

    # ---- request body-size limit ----

    _PAYLOAD_TOO_LARGE = {
        "error": "payload_too_large",
        "detail": f"Request payload exceeds {MAX_REQUEST_BODY_BYTES} bytes",
    }

    def _json_auth(self) -> dict[str, str]:
        return {**self._auth(), "Content-Type": "application/json"}

    def test_body_size_limit_rejects_oversized_chunked_body(self) -> None:
        def chunks() -> Iterator[bytes]:
            yield b'{"session_id": "'
            yield b"x" * (MAX_REQUEST_BODY_BYTES + 1)
            yield b'"}'

        response = self.client.post(
            "/api/v1/sessions/analyze", content=chunks(), headers=self._json_auth()
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json(), self._PAYLOAD_TOO_LARGE)

    def test_body_size_limit_rejects_declared_oversized_content_length(self) -> None:
        response = self.client.post(
            "/api/v1/sessions/analyze",
            content=b"x" * (MAX_REQUEST_BODY_BYTES + 1),
            headers=self._json_auth(),
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json(), self._PAYLOAD_TOO_LARGE)

    def test_body_size_limit_accepts_chunked_body_under_limit(self) -> None:
        body = json.dumps(_valid_rally_payload()).encode()

        def chunks() -> Iterator[bytes]:
            yield body[:50]
            yield body[50:]

        response = self.client.post(
            "/api/v1/sessions/analyze", content=chunks(), headers=self._json_auth()
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["session_id"], "api-sess-101")


if __name__ == "__main__":
    unittest.main()
