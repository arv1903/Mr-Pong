"""Mr-Pong computer vision & deterministic biomechanical coaching package."""

from .schemas import (
    ITTF_NET_X_MM,
    ITTF_TABLE_LENGTH_MM,
    ITTF_TABLE_WIDTH_MM,
    BallObservation,
    BounceEvent,
    CameraPreset,
    CoachingRecommendation,
    Point2D,
    PoseKeypointsFrame,
    SessionAnalysisResult,
    StrokeEvent,
    StrokeType,
    TableCalibrationCorners,
)
from .pipeline import analyze_rally_session

__all__ = [
    "ITTF_NET_X_MM",
    "ITTF_TABLE_LENGTH_MM",
    "ITTF_TABLE_WIDTH_MM",
    "BallObservation",
    "BounceEvent",
    "CameraPreset",
    "CoachingRecommendation",
    "Point2D",
    "PoseKeypointsFrame",
    "SessionAnalysisResult",
    "StrokeEvent",
    "StrokeType",
    "TableCalibrationCorners",
    "analyze_rally_session",
]
