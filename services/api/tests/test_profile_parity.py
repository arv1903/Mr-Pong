"""Dual-assertion parity: PATCH /api/v1/profile validation vs. the profiles SQL constraints.

Every case runs through BOTH UpdateProfileRequestSchema (Pydantic) and the real CHECK / NOT NULL
constraints of the local Supabase `profiles` table (migrations 0002 and 0005), then asserts the
two accept or reject identically. The SQL side executes inside a transaction that is always
rolled back, through `docker exec` into the LOCAL Supabase db container only. The test skips
when that container is not running.
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Any
import unittest
import uuid

from pydantic import ValidationError

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "ml", "src"))

from services.api.schemas import UpdateProfileRequestSchema  # noqa: E402

DB_CONTAINER = os.environ.get("MR_PONG_LOCAL_DB_CONTAINER", "supabase_db_mr-pong")

# Whitelisted writable columns; values reach psql only as bound variables (-v), never as SQL text.
COLUMNS = (
    "display_name",
    "username",
    "bio",
    "club",
    "height_cm",
    "dominant_hand",
    "grip_type",
    "playing_style",
    "preferred_camera_preset",
    "avatar_url",
)


def _docker(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _local_db_running() -> bool:
    try:
        result = _docker("inspect", "-f", "{{.State.Running}}", DB_CONTAINER)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and result.stdout.strip() == "true"


# CI sets MR_PONG_PARITY_REQUIRED=1 so a missing database fails the run instead of skipping it.
_PARITY_REQUIRED = os.environ.get("MR_PONG_PARITY_REQUIRED") == "1"
_DB_RUNNING = _local_db_running()


def sql_accepts(fields: dict[str, Any]) -> bool:
    """Insert a profile carrying `fields` over column defaults; always roll back."""
    row_id = str(uuid.uuid4())
    columns = ["id", "email", "display_name"]
    values = [":'row_id'", ":'row_email'", "'Parity Player'"]
    variables = [f"row_id={row_id}", f"row_email={row_id}@parity.test"]
    for index, (name, value) in enumerate(fields.items()):
        if name not in COLUMNS:
            raise AssertionError(f"unexpected column {name}")
        if name == "display_name":
            columns.remove("display_name")
            values.pop(2)
        columns.append(name)
        if value is None:
            values.append("NULL")
        else:
            variables.append(f"v{index}={value}")
            values.append(f":'v{index}'")
    script = (
        "BEGIN;\n"
        f"INSERT INTO profiles ({', '.join(columns)}) VALUES ({', '.join(values)});\n"
        "ROLLBACK;\n"
    )
    command = ["exec", "-i", DB_CONTAINER, "psql", "-U", "postgres", "-d", "postgres"]
    command += ["-X", "-q", "-v", "ON_ERROR_STOP=1"]
    for variable in variables:
        command += ["-v", variable]
    result = _docker(*command, stdin=script)
    if result.returncode == 0:
        return True
    if "violates" in result.stderr:
        return False
    raise AssertionError(f"unexpected psql failure: {result.stderr.strip()}")


def pydantic_accepts(fields: dict[str, Any]) -> bool:
    try:
        UpdateProfileRequestSchema.model_validate(fields)
    except ValidationError:
        return False
    return True


CASES: dict[str, dict[str, Any]] = {
    "valid display_name": {"display_name": "Ada"},
    "blank display_name": {"display_name": "   "},
    "null display_name": {"display_name": None},
    "valid dominant_hand right": {"dominant_hand": "right"},
    "valid dominant_hand left": {"dominant_hand": "left"},
    "invalid dominant_hand": {"dominant_hand": "ambi"},
    "null dominant_hand": {"dominant_hand": None},
    "valid grip_type shakehand": {"grip_type": "shakehand"},
    "valid grip_type penhold": {"grip_type": "penhold"},
    "invalid grip_type": {"grip_type": "hammer"},
    "null grip_type": {"grip_type": None},
    "valid playing_style offensive": {"playing_style": "offensive"},
    "valid playing_style all_round": {"playing_style": "all_round"},
    "valid playing_style defensive": {"playing_style": "defensive"},
    "invalid playing_style": {"playing_style": "chaos"},
    "null playing_style": {"playing_style": None},
    "valid camera preset side_diagonal": {"preferred_camera_preset": "side_diagonal"},
    "valid camera preset end_line": {"preferred_camera_preset": "end_line"},
    "invalid camera preset": {"preferred_camera_preset": "overhead"},
    "null camera preset": {"preferred_camera_preset": None},
    "height at lower bound": {"height_cm": 100.0},
    "height below lower bound": {"height_cm": 99.5},
    "height at upper bound": {"height_cm": 250.0},
    "height above upper bound": {"height_cm": 250.5},
    "null height clears": {"height_cm": None},
    "bio at limit": {"bio": "a" * 500},
    "bio over limit": {"bio": "a" * 501},
    "empty bio clears": {"bio": ""},
    "null bio": {"bio": None},
    "club at limit": {"club": "c" * 100},
    "club over limit": {"club": "c" * 101},
    "null club": {"club": None},
    "username at limit": {"username": "u" * 50},
    "username over limit": {"username": "u" * 51},
    "null username clears": {"username": None},
    "null avatar_url clears": {"avatar_url": None},
}


@unittest.skipUnless(
    _DB_RUNNING or _PARITY_REQUIRED, f"local Supabase container {DB_CONTAINER} not running"
)
class TestProfileValidationParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not _DB_RUNNING:
            raise AssertionError(
                f"MR_PONG_PARITY_REQUIRED=1 but local Supabase container {DB_CONTAINER} "
                "is not running"
            )

    def test_pydantic_and_sql_constraints_agree_on_identical_inputs(self) -> None:
        for name, fields in CASES.items():
            with self.subTest(name):
                self.assertEqual(
                    pydantic_accepts(fields),
                    sql_accepts(fields),
                    f"Pydantic and SQL disagree for {fields!r}",
                )


if __name__ == "__main__":
    unittest.main()
