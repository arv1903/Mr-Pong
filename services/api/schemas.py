"""Request and response schemas for the Mr-Pong analysis API service."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from mr_pong_ml.schemas import (
    BallObservation,
    Point2D,
    PoseKeypointsFrame,
    SessionAnalysisResult,
    TableCalibrationCorners,
)


def parse_analyze_session_payload(
    payload: dict[str, Any],
) -> tuple[str, TableCalibrationCorners, list[BallObservation], list[PoseKeypointsFrame]]:
    """Validate and deserialize a JSON session analysis request into mr_pong_ml types."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")

    session_id = payload.get("session_id")
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id is required")

    cal_raw = payload.get("calibration")
    if not isinstance(cal_raw, dict):
        raise ValueError("calibration object is required")

    def _pt(obj: Any, field_name: str) -> Point2D:
        if not isinstance(obj, dict) or "u" not in obj or "v" not in obj:
            raise ValueError(f"{field_name} must be an object with u and v coordinates")
        return Point2D(u=obj["u"], v=obj["v"])

    calibration = TableCalibrationCorners(
        camera_preset=cal_raw.get("camera_preset"),  # type: ignore[arg-type]
        top_left=_pt(cal_raw.get("top_left"), "top_left"),
        top_right=_pt(cal_raw.get("top_right"), "top_right"),
        bottom_right=_pt(cal_raw.get("bottom_right"), "bottom_right"),
        bottom_left=_pt(cal_raw.get("bottom_left"), "bottom_left"),
    )

    obs_raw = payload.get("ball_observations", [])
    if not isinstance(obs_raw, list):
        raise ValueError("ball_observations must be a list")
    ball_observations = [
        BallObservation(
            frame_index=item["frame_index"],
            timestamp_ms=item["timestamp_ms"],
            u=item["u"],
            v=item["v"],
            confidence=item["confidence"],
        )
        for item in obs_raw
    ]

    poses_raw = payload.get("pose_frames", [])
    if not isinstance(poses_raw, list):
        raise ValueError("pose_frames must be a list")
    pose_frames = [
        PoseKeypointsFrame(
            frame_index=item["frame_index"],
            timestamp_ms=item["timestamp_ms"],
            shoulder=_pt(item["shoulder"], "shoulder"),
            elbow=_pt(item["elbow"], "elbow"),
            wrist=_pt(item["wrist"], "wrist"),
            hip=_pt(item["hip"], "hip"),
            knee=_pt(item["knee"], "knee"),
            ankle=_pt(item["ankle"], "ankle"),
            opposite_shoulder=_pt(item["opposite_shoulder"], "opposite_shoulder"),
            opposite_hip=_pt(item["opposite_hip"], "opposite_hip"),
        )
        for item in poses_raw
    ]

    return session_id, calibration, ball_observations, pose_frames


def serialize_analysis_result(result: SessionAnalysisResult) -> dict[str, Any]:
    """Serialize SessionAnalysisResult into a JSON-compatible dictionary."""
    data = asdict(result)
    data["homography_matrix"] = [list(row) for row in result.homography_matrix]
    return data
