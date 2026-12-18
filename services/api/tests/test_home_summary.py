"""Unit tests for streak computation and the GET /api/v1/home/summary endpoint.

The streak logic is tested directly (pure, no I/O). The endpoint is tested on a throwaway
FastAPI app that mounts the standalone home_router, so the tests do not depend on main.py
wiring. PostgREST is mocked exactly like test_api.py mocks the profile upstream.
"""

from __future__ import annotations

from datetime import date
import os
import sys
import time
from typing import Any
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
import httpx
import jwt

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "ml", "src"))

from services.api.auth import JwtAuthError  # noqa: E402
from services.api.home_router import router as home_router  # noqa: E402
from services.api.streak import (  # noqa: E402
    compute_streak,
    parse_utc_date,
    summarize_sessions,
)


class TestStreakComputation(unittest.TestCase):
    def test_no_activity_yields_zero_streak(self) -> None:
        self.assertEqual(compute_streak([], date(2026, 11, 10)), (0, 0, False))

    def test_streak_active_when_last_activity_is_today(self) -> None:
        days = [date(2026, 11, 8), date(2026, 11, 9), date(2026, 11, 10)]
        current, longest, active = compute_streak(days, date(2026, 11, 10))
        self.assertEqual((current, longest, active), (3, 3, True))

    def test_streak_active_when_last_activity_is_yesterday(self) -> None:
        # Trained through yesterday; streak not yet broken today.
        days = [date(2026, 11, 8), date(2026, 11, 9)]
        current, longest, active = compute_streak(days, date(2026, 11, 10))
        self.assertEqual((current, longest, active), (2, 2, True))

    def test_streak_broken_when_last_activity_two_days_ago(self) -> None:
        days = [date(2026, 11, 7), date(2026, 11, 8)]
        current, longest, active = compute_streak(days, date(2026, 11, 10))
        self.assertEqual(current, 0)
        self.assertFalse(active)
        self.assertEqual(longest, 2)

    def test_longest_streak_tracks_a_past_run_bigger_than_current(self) -> None:
        days = [
            date(2026, 11, 1),
            date(2026, 11, 2),
            date(2026, 11, 3),
            date(2026, 11, 4),  # run of 4
            date(2026, 11, 9),
            date(2026, 11, 10),  # current run of 2
        ]
        current, longest, active = compute_streak(days, date(2026, 11, 10))
        self.assertEqual(current, 2)
        self.assertEqual(longest, 4)
        self.assertTrue(active)

    def test_duplicate_dates_in_a_day_count_once(self) -> None:
        days = [date(2026, 11, 10), date(2026, 11, 10), date(2026, 11, 9)]
        current, longest, active = compute_streak(days, date(2026, 11, 10))
        self.assertEqual((current, longest, active), (2, 2, True))

    def test_future_dated_activity_is_ignored_for_current_streak(self) -> None:
        days = [date(2026, 11, 9), date(2026, 11, 10), date(2026, 11, 12)]
        current, _longest, active = compute_streak(days, date(2026, 11, 10))
        self.assertEqual(current, 2)
        self.assertTrue(active)

    def test_single_day_today(self) -> None:
        self.assertEqual(
            compute_streak([date(2026, 11, 10)], date(2026, 11, 10)), (1, 1, True)
        )


class TestParseUtcDate(unittest.TestCase):
    def test_parses_z_suffix(self) -> None:
        self.assertEqual(parse_utc_date("2026-11-10T23:30:00Z"), date(2026, 11, 10))

    def test_parses_postgres_space_separator(self) -> None:
        self.assertEqual(parse_utc_date("2026-11-10 08:00:00"), date(2026, 11, 10))

    def test_offset_is_normalized_to_utc_across_day_boundary(self) -> None:
        # 01:30 at +05:00 is 20:30 the previous day in UTC.
        self.assertEqual(parse_utc_date("2026-11-10T01:30:00+05:00"), date(2026, 11, 9))

    def test_bare_date(self) -> None:
        self.assertEqual(parse_utc_date("2026-11-10"), date(2026, 11, 10))

    def test_unparseable_and_none(self) -> None:
        self.assertIsNone(parse_utc_date(None))
        self.assertIsNone(parse_utc_date("not-a-date"))
        self.assertIsNone(parse_utc_date(""))


class TestSummarizeSessions(unittest.TestCase):
    def test_counts_totals_completed_and_active_days(self) -> None:
        rows = [
            {"created_at": "2026-11-09T10:00:00Z", "status": "completed"},
            {"created_at": "2026-11-10T10:00:00Z", "status": "completed"},
            {"created_at": "2026-11-10T18:00:00Z", "status": "pending"},
            {"created_at": "bad", "status": "failed"},
        ]
        summary = summarize_sessions(rows, today=date(2026, 11, 10))
        self.assertEqual(summary.total_sessions, 4)
        self.assertEqual(summary.completed_sessions, 2)
        self.assertEqual(summary.active_days, 2)
        self.assertEqual(summary.current_streak_days, 2)
        self.assertTrue(summary.streak_is_active)
        self.assertEqual(summary.last_activity_date, date(2026, 11, 10))

    def test_empty_rows_yield_zeroed_summary(self) -> None:
        summary = summarize_sessions([], today=date(2026, 11, 10))
        self.assertEqual(summary.total_sessions, 0)
        self.assertEqual(summary.current_streak_days, 0)
        self.assertFalse(summary.streak_is_active)
        self.assertIsNone(summary.last_activity_date)

    def test_future_dated_rows_excluded_from_every_derived_metric(self) -> None:
        # today=2026-11-10 with future Nov 12-14 entries: current/longest/active_days and
        # last_activity_date must all ignore the future dates, counting them only in totals.
        rows = [
            {"created_at": "2026-11-09T10:00:00Z", "status": "completed"},
            {"created_at": "2026-11-10T10:00:00Z", "status": "completed"},
            {"created_at": "2026-11-12T10:00:00Z", "status": "completed"},
            {"created_at": "2026-11-13T10:00:00Z", "status": "completed"},
            {"created_at": "2026-11-14T10:00:00Z", "status": "completed"},
        ]
        summary = summarize_sessions(rows, today=date(2026, 11, 10))
        self.assertEqual(summary.total_sessions, 5)
        self.assertEqual(summary.completed_sessions, 5)
        self.assertEqual(summary.current_streak_days, 2)
        self.assertEqual(summary.longest_streak_days, 2)
        self.assertEqual(summary.active_days, 2)
        self.assertEqual(summary.last_activity_date, date(2026, 11, 10))


def _app() -> FastAPI:
    application = FastAPI()
    application.include_router(home_router)

    @application.exception_handler(JwtAuthError)
    async def _handle(_request: Any, exc: JwtAuthError) -> JSONResponse:
        return JSONResponse(
            status_code=401, content={"error": "unauthorized", "detail": exc.detail}
        )

    return application


class TestHomeSummaryEndpoint(unittest.TestCase):
    _USER_ID = "00000000-0000-0000-0000-0000000000a1"

    def setUp(self) -> None:
        self._signing_key = os.urandom(32).hex()
        self._prev = os.environ.get("SUPABASE_JWT_SECRET")
        os.environ["SUPABASE_JWT_SECRET"] = self._signing_key
        self.app = _app()
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        if self._prev is None:
            os.environ.pop("SUPABASE_JWT_SECRET", None)
        else:
            os.environ["SUPABASE_JWT_SECRET"] = self._prev

    def _jwt(self) -> str:
        now = int(time.time())
        return jwt.encode(
            {
                "sub": self._USER_ID,
                "aud": "authenticated",
                "role": "authenticated",
                "email": "tenant-a@mr-pong.local",
                "iat": now,
                "exp": now + 3600,
            },
            self._signing_key,
            algorithm="HS256",
        )

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._jwt()}"}

    def _upstream(
        self,
        *,
        status: int = 200,
        json_body: Any = None,
        text: str = "",
        content: bytes | None = None,
        side_effect: Exception | None = None,
    ) -> AsyncMock:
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
        client.get = mocked
        self.app.state.http_client = client
        self.addCleanup(lambda: self.app.state._state.pop("http_client", None))
        return mocked

    def test_requires_bearer_token(self) -> None:
        response = self.client.get("/api/v1/home/summary")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"], "unauthorized")

    def test_forwards_jwt_and_scopes_query(self) -> None:
        token = self._jwt()
        get = self._upstream(
            json_body=[
                {"created_at": "2026-11-09T10:00:00Z", "status": "completed"},
                {"created_at": "2026-11-10T10:00:00Z", "status": "pending"},
            ]
        )
        with patch("services.api.home_router.datetime") as fake_dt:
            fake_dt.now.return_value.date.return_value = date(2026, 11, 10)
            response = self.client.get(
                "/api/v1/home/summary", headers={"Authorization": f"Bearer {token}"}
            )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["streak"]["current_days"], 2)
        self.assertTrue(body["streak"]["is_active"])
        self.assertEqual(body["sessions"], {"total": 2, "completed": 1, "active_days": 2})
        self.assertEqual(body["last_activity_date"], "2026-11-10")
        sent = get.call_args
        self.assertEqual(sent.args[0], "https://test.supabase.co/rest/v1/sessions")
        self.assertEqual(
            sent.kwargs["headers"],
            {
                "apikey": "test-anon-key",
                "Authorization": f"Bearer {token}",
                "Range-Unit": "items",
                "Range": "0-999",
                "Prefer": "count=exact",
            },
        )
        self.assertEqual(
            sent.kwargs["params"], {"select": "created_at,status", "order": "created_at.asc"}
        )

    def test_empty_sessions_returns_zeroed_summary_not_404(self) -> None:
        self._upstream(json_body=[])
        response = self.client.get("/api/v1/home/summary", headers=self._auth())
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["streak"], {"current_days": 0, "longest_days": 0, "is_active": False})
        self.assertEqual(body["sessions"], {"total": 0, "completed": 0, "active_days": 0})
        self.assertIsNone(body["last_activity_date"])

    def test_missing_config_returns_500(self) -> None:
        with patch.dict(os.environ, {"SUPABASE_URL": "https://test.supabase.co"}):
            os.environ.pop("SUPABASE_ANON_KEY", None)
            response = self.client.get("/api/v1/home/summary", headers=self._auth())
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"], "server_configuration_error")

    def test_upstream_auth_failure_maps_to_401(self) -> None:
        for upstream_status in (401, 403):
            with self.subTest(upstream_status=upstream_status):
                self._upstream(status=upstream_status, text="pg secret")
                response = self.client.get("/api/v1/home/summary", headers=self._auth())
                self.assertEqual(response.status_code, 401)
                self.assertNotIn("secret", response.text)

    def test_upstream_server_error_maps_to_502_without_leaking(self) -> None:
        self._upstream(status=500, text="pg internal secret detail")
        response = self.client.get("/api/v1/home/summary", headers=self._auth())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "upstream_error")
        self.assertNotIn("secret", response.text)

    def test_request_error_maps_to_502(self) -> None:
        self._upstream(side_effect=httpx.ConnectError("boom"))
        response = self.client.get("/api/v1/home/summary", headers=self._auth())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"], "upstream_error")

    def test_malformed_upstream_body_maps_to_502(self) -> None:
        for name, kwargs in {
            "non-JSON": {"content": b"<html>bad</html>"},
            "object not list": {"json_body": {"created_at": "2026-11-10T00:00:00Z"}},
        }.items():
            with self.subTest(name):
                self._upstream(**kwargs)
                response = self.client.get("/api/v1/home/summary", headers=self._auth())
                self.assertEqual(response.status_code, 502)
                self.assertEqual(response.json()["error"], "upstream_error")
                self.assertNotIn("html", response.text)

    def _upstream_pages(self, responses: list[httpx.Response]) -> AsyncMock:
        """Mock the httpx client to return each prepared response on successive GET calls."""
        env = patch.dict(
            os.environ,
            {"SUPABASE_URL": "https://test.supabase.co", "SUPABASE_ANON_KEY": "test-anon-key"},
        )
        env.start()
        self.addCleanup(env.stop)
        mocked = AsyncMock(side_effect=responses)
        client = MagicMock()
        client.get = mocked
        self.app.state.http_client = client
        self.addCleanup(lambda: self.app.state._state.pop("http_client", None))
        return mocked

    def test_paginates_past_max_rows_without_truncation(self) -> None:
        # 1,005 sessions across 5 consecutive UTC days ending 2026-12-17: page 1 is a full 1,000
        # rows (HTTP 206, truncated by PostgREST max_rows), page 2 holds the final 5. The streak
        # must reflect all 1,005 rows, not the first page only.
        page_one_rows = [
            {"created_at": "2025-01-01T10:00:00Z", "status": "completed"} for _ in range(1000)
        ]
        tail_days = ["2026-12-13", "2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"]
        page_two_rows = [
            {"created_at": f"{d}T10:00:00Z", "status": "completed"} for d in tail_days
        ]
        get = self._upstream_pages(
            [
                httpx.Response(206, json=page_one_rows),
                httpx.Response(200, json=page_two_rows),
            ]
        )
        with patch("services.api.home_router.datetime") as fake_dt:
            fake_dt.now.return_value.date.return_value = date(2026, 12, 17)
            response = self.client.get("/api/v1/home/summary", headers=self._auth())

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["sessions"]["total"], 1005)
        self.assertEqual(body["sessions"]["completed"], 1005)
        self.assertEqual(body["streak"]["current_days"], 5)
        self.assertTrue(body["streak"]["is_active"])
        self.assertEqual(body["last_activity_date"], "2026-12-17")
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[0].kwargs["headers"]["Range"], "0-999")
        self.assertEqual(get.call_args_list[1].kwargs["headers"]["Range"], "1000-1999")

    def test_single_full_page_stops_when_server_returns_200(self) -> None:
        # Exactly 1,000 rows returned as HTTP 200 (not 206) means PostgREST served the whole set;
        # pagination must stop after one request rather than probing a needless second page.
        rows = [{"created_at": "2026-11-10T10:00:00Z", "status": "completed"} for _ in range(1000)]
        get = self._upstream_pages([httpx.Response(200, json=rows)])
        with patch("services.api.home_router.datetime") as fake_dt:
            fake_dt.now.return_value.date.return_value = date(2026, 11, 10)
            response = self.client.get("/api/v1/home/summary", headers=self._auth())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sessions"]["total"], 1000)
        self.assertEqual(get.call_count, 1)


class TestHomeSummaryWiredIntoMainApp(unittest.TestCase):
    """Guard against the SCRUM-59 blocking regression: the route must exist on the real app.

    The other endpoint tests mount home_router on a throwaway FastAPI(), so they pass even when
    main.py forgets to include the router. This imports services.api.main.app directly and checks
    the route is registered and reachable (401 without a token, not 404).
    """

    def test_route_registered_on_real_app(self) -> None:
        from services.api.main import app as main_app

        # Use the OpenAPI schema rather than walking app.routes: route objects vary by FastAPI
        # version (some expose an _IncludedRouter with no .path), but the schema always flattens
        # every registered path.
        self.assertIn("/api/v1/home/summary", main_app.openapi()["paths"])

    def test_real_app_returns_401_not_404_without_token(self) -> None:
        from services.api.main import app as main_app

        client = TestClient(main_app)
        response = client.get("/api/v1/home/summary")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
