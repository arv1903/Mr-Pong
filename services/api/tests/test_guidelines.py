"""Tests for the public guideline catalog endpoints."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml", "src")),
)
sys.path.insert(
    0,
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")),
)

from services.api.guidelines import (  # noqa: E402
    GuidelineEntry,
    GuidelineMediaEntry,
    load_guidelines,
)
from services.api.main import app  # noqa: E402

EXPECTED_SLUGS = [
    "setup-side-diagonal-camera",
    "setup-end-line-camera",
    "setup-four-corner-calibration",
    "placement-baseline-depth",
    "stance-knee-flexion",
    "stroke-forehand-elbow-angle",
    "recovery-split-step",
]


def _entry_dict(slug: str, media_path: str | None = None) -> dict:
    media = [{"kind": "image", "path": media_path, "alt_text": "alt"}] if media_path else []
    return {
        "slug": slug,
        "title": "T",
        "category": "setup",
        "summary": "S",
        "steps": ["one"],
        "related_rule_ids": [],
        "media": media,
    }


class GuidelinesApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_list_returns_catalog_in_order_without_steps(self) -> None:
        response = self.client.get("/api/v1/guidelines")
        self.assertEqual(response.status_code, 200)
        items = response.json()["items"]
        self.assertEqual([i["slug"] for i in items], EXPECTED_SLUGS)
        self.assertTrue(all("steps" not in i for i in items))

    def test_list_filters_by_category(self) -> None:
        response = self.client.get("/api/v1/guidelines", params={"category": "stance"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([i["slug"] for i in response.json()["items"]], ["stance-knee-flexion"])

    def test_list_rejects_unknown_category(self) -> None:
        response = self.client.get("/api/v1/guidelines", params={"category": "footwork"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"], "validation_error")

    def test_detail_without_media_needs_no_supabase_url(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SUPABASE_URL", None)
            response = self.client.get("/api/v1/guidelines/placement-baseline-depth")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(
            body["related_rule_ids"],
            ["PLACEMENT_SHALLOW_MID_TABLE", "PLACEMENT_DEEP_PRESSURE_PASS"],
        )
        self.assertEqual(len(body["steps"]), 3)
        self.assertEqual(body["media"], [])

    def test_detail_unknown_slug_is_404(self) -> None:
        response = self.client.get("/api/v1/guidelines/nope")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json(),
            {"error": "not_found", "detail": "Guideline 'nope' not found"},
        )

    def test_detail_media_urls_and_storage_config(self) -> None:
        media = GuidelineMediaEntry.model_construct(
            kind="image", path="stance/knee flex.webp", alt_text="Knee angle"
        )
        entry = GuidelineEntry.model_construct(
            slug="media-probe",
            title="Probe",
            category="stance",
            summary="Probe",
            steps=["one"],
            related_rule_ids=[],
            media=[media],
        )
        with patch("services.api.guidelines.GUIDELINES", (entry,)):
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("SUPABASE_URL", None)
                missing = self.client.get("/api/v1/guidelines/media-probe")
            self.assertEqual(missing.status_code, 503)
            self.assertEqual(missing.json()["error"], "storage_unconfigured")

            with patch.dict(os.environ, {"SUPABASE_URL": "http://127.0.0.1:54321/"}):
                ok = self.client.get("/api/v1/guidelines/media-probe")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(
            ok.json()["media"][0]["url"],
            "http://127.0.0.1:54321/storage/v1/object/public/guidelines-media/stance/knee%20flex.webp",
        )


class LoadGuidelinesTests(unittest.TestCase):
    def _load(self, entries: list[dict]) -> tuple[GuidelineEntry, ...]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "guidelines.json"
            path.write_text(json.dumps({"guidelines": entries}), encoding="utf-8")
            return load_guidelines(path)

    def test_duplicate_slug_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Duplicate guideline slug"):
            self._load([_entry_dict("dup"), _entry_dict("dup")])

    def test_path_traversal_media_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self._load([_entry_dict("ok", "../x.png")])


if __name__ == "__main__":
    unittest.main()
