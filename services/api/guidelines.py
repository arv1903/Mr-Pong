"""Public guideline content catalog and Supabase Storage media URL helpers."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Literal
import urllib.parse

from pydantic import BaseModel, ConfigDict, Field, field_validator

GuidelineCategory = Literal["setup", "placement", "stance", "stroke_mechanics", "recovery"]
GuidelineMediaKind = Literal["image", "video"]

GUIDELINES_BUCKET = "guidelines-media"
_CATALOG_PATH = Path(__file__).parent / "data" / "guidelines.json"
_MEDIA_PATH_RE = re.compile(r"^[a-z0-9][a-z0-9/_.-]*$")


class StorageConfigError(Exception):
    """Raised when the Supabase Storage base URL is not configured."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class GuidelineMediaEntry(BaseModel):
    """One image or video stored in the guidelines-media bucket."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: GuidelineMediaKind
    path: str
    alt_text: str

    @field_validator("path")
    @classmethod
    def _validate_path(cls, value: str) -> str:
        if not value or value.startswith("/"):
            raise ValueError("media path must be non-empty and relative")
        if ".." in value.split("/"):
            raise ValueError("media path must not contain '..' segments")
        if not _MEDIA_PATH_RE.match(value):
            raise ValueError("media path contains invalid characters")
        return value

    @field_validator("alt_text")
    @classmethod
    def _validate_alt_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("alt_text must not be blank")
        return value


class GuidelineEntry(BaseModel):
    """One coaching or setup guideline."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    title: str
    category: GuidelineCategory
    summary: str
    steps: list[str] = Field(min_length=1)
    related_rule_ids: list[str]
    media: list[GuidelineMediaEntry]

    @field_validator("title", "summary")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value


class GuidelineCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    guidelines: list[GuidelineEntry]


def load_guidelines(path: Path = _CATALOG_PATH) -> tuple[GuidelineEntry, ...]:
    """Load and validate the guideline catalog, preserving file order."""
    catalog = GuidelineCatalog.model_validate(json.loads(path.read_text(encoding="utf-8")))
    seen: set[str] = set()
    for entry in catalog.guidelines:
        if entry.slug in seen:
            raise ValueError(f"Duplicate guideline slug: {entry.slug}")
        seen.add(entry.slug)
    return tuple(catalog.guidelines)


GUIDELINES = load_guidelines()


def list_guidelines(category: GuidelineCategory | None = None) -> list[GuidelineEntry]:
    return [g for g in GUIDELINES if category is None or g.category == category]


def get_guideline(slug: str) -> GuidelineEntry | None:
    return next((g for g in GUIDELINES if g.slug == slug), None)


def resolve_storage_base_url() -> str:
    base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    if not base:
        raise StorageConfigError("SUPABASE_URL is not set")
    return base


def build_public_media_url(base_url: str, path: str) -> str:
    quoted = urllib.parse.quote(path, safe="/")
    return f"{base_url.rstrip('/')}/storage/v1/object/public/{GUIDELINES_BUCKET}/{quoted}"
