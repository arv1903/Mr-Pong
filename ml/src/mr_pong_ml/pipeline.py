"""End-to-end rally session computer vision & coaching orchestrator."""

from __future__ import annotations

from .calibration.homography import compute_quad_area_px, compute_table_homography
from .coaching.rules import generate_coaching_report
from .pose.stroke_classifier import classify_strokes_from_poses
from .schemas import (
    BallObservation,
    PoseKeypointsFrame,
    SessionAnalysisResult,
    TableCalibrationCorners,
)
from .tracking.tracknet_bounce import detect_bounces_from_trajectory


def analyze_rally_session(
    session_id: str,
    calibration: TableCalibrationCorners,
    ball_observations: list[BallObservation],
    pose_frames: list[PoseKeypointsFrame],
) -> SessionAnalysisResult:
    """Run the full Mr-Pong post-analysis pipeline on a calibrated rally session."""
    if not session_id or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")

    quad_area_px = compute_quad_area_px(calibration)
    homography = compute_table_homography(calibration)
    bounces = detect_bounces_from_trajectory(
        observations=ball_observations,
        homography=homography,
        session_id=session_id,
    )
    strokes = classify_strokes_from_poses(
        pose_frames=pose_frames,
        session_id=session_id,
    )
    recommendations = generate_coaching_report(
        session_id=session_id,
        bounces=bounces,
        strokes=strokes,
    )

    return SessionAnalysisResult(
        session_id=session_id,
        camera_preset=calibration.camera_preset,
        quad_area_px=round(quad_area_px, 2),
        homography_matrix=homography,
        bounces=bounces,
        strokes=strokes,
        recommendations=recommendations,
    )
