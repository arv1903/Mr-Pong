"""Mr-Pong computer vision & deterministic biomechanical coaching package."""

from .pipeline import analyze_rally_session
from .schemas import (
    ITTF_NET_X_MM,
    ITTF_TABLE_LENGTH_MM,
    ITTF_TABLE_WIDTH_MM,
    BallObservation,
    BounceEvent,
    CameraPreset,
    CoachingRecommendation,
    DominantHand,
    GripType,
    PlayingStyle,
    Point2D,
    PoseKeypointsFrame,
    SessionAnalysisResult,
    SessionSourceType,
    StrokeEvent,
    StrokeType,
    TableCalibrationCorners,
)

__all__ = [
    "ITTF_NET_X_MM",
    "ITTF_TABLE_LENGTH_MM",
    "ITTF_TABLE_WIDTH_MM",
    "BallObservation",
    "BounceEvent",
    "CameraPreset",
    "CoachingRecommendation",
    "DominantHand",
    "GripType",
    "PlayingStyle",
    "Point2D",
    "PoseKeypointsFrame",
    "SessionAnalysisResult",
    "SessionSourceType",
    "StrokeEvent",
    "StrokeType",
    "TableCalibrationCorners",
    "analyze_rally_session",
]
