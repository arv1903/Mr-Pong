"""Canonical domain types and ITTF regulation table constants for Mr-Pong."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Literal

ITTF_TABLE_LENGTH_MM: float = 2740.0
ITTF_TABLE_WIDTH_MM: float = 1525.0
ITTF_NET_X_MM: float = 1370.0

CameraPreset = Literal["side_diagonal", "end_line"]
DepthZone = Literal["short", "middle", "deep"]
LateralZone = Literal["forehand", "center", "backhand"]
TableSide = Literal["near", "far"]
StrokeType = Literal[
    "forehand_loop",
    "forehand_drive",
    "backhand_drive",
    "backhand_push",
    "serve",
]
CoachingSeverity = Literal["critical", "warning", "positive"]
CoachingCategory = Literal["placement", "stance", "stroke_mechanics", "recovery"]
DominantHand = Literal["right", "left"]
GripType = Literal["shakehand", "penhold"]
PlayingStyle = Literal["offensive", "all_round", "defensive"]
SessionSourceType = Literal["live", "upload"]

VALID_CAMERA_PRESETS = ("side_diagonal", "end_line")
VALID_STROKE_TYPES = (
    "forehand_loop",
    "forehand_drive",
    "backhand_drive",
    "backhand_push",
    "serve",
)
VALID_DOMINANT_HANDS = ("right", "left")
VALID_GRIP_TYPES = ("shakehand", "penhold")
VALID_PLAYING_STYLES = ("offensive", "all_round", "defensive")
VALID_SESSION_SOURCE_TYPES = ("live", "upload")


def _require_finite(value: float, name: str) -> float:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite")
    return fval


@dataclass(frozen=True)
class Point2D:
    u: float
    v: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "u", _require_finite(self.u, "u"))
        object.__setattr__(self, "v", _require_finite(self.v, "v"))


@dataclass(frozen=True)
class TableCalibrationCorners:
    """Four outer corners of the ITTF table in image pixel coordinates.

    Canonical mapping order:
    - top_left     -> (X=0.0 mm,    Y=0.0 mm)
    - top_right    -> (X=2740.0 mm, Y=0.0 mm)
    - bottom_right -> (X=2740.0 mm, Y=1525.0 mm)
    - bottom_left  -> (X=0.0 mm,    Y=1525.0 mm)
    """

    camera_preset: CameraPreset
    top_left: Point2D
    top_right: Point2D
    bottom_right: Point2D
    bottom_left: Point2D

    def __post_init__(self) -> None:
        if self.camera_preset not in VALID_CAMERA_PRESETS:
            raise ValueError(f"Invalid camera_preset: {self.camera_preset}")


@dataclass(frozen=True)
class BallObservation:
    """Single-frame output from the TrackNet 3-frame sliding heatmap detector."""

    frame_index: int
    timestamp_ms: float
    u: float
    v: float
    confidence: float

    def __post_init__(self) -> None:
        if self.frame_index is None or isinstance(self.frame_index, bool) or self.frame_index < 0:
            raise ValueError("frame_index must be >= 0")
        object.__setattr__(
            self, "timestamp_ms", _require_finite(self.timestamp_ms, "timestamp_ms")
        )
        if self.timestamp_ms < 0:
            raise ValueError("timestamp_ms must be >= 0")
        object.__setattr__(self, "u", _require_finite(self.u, "u"))
        object.__setattr__(self, "v", _require_finite(self.v, "v"))
        conf = _require_finite(self.confidence, "confidence")
        if conf < 0.0 or conf > 1.0:
            raise ValueError("confidence must be in [0.0, 1.0]")
        object.__setattr__(self, "confidence", conf)


@dataclass(frozen=True)
class BounceEvent:
    """Projected table bounce in canonical ITTF millimeter coordinates."""

    id: str
    frame_index: int
    timestamp_ms: float
    pixel_u: float
    pixel_v: float
    table_x_mm: float
    table_y_mm: float
    depth_zone: DepthZone
    lateral_zone: LateralZone
    side: TableSide
    confidence: float

    def __post_init__(self) -> None:
        x = _require_finite(self.table_x_mm, "table_x_mm")
        y = _require_finite(self.table_y_mm, "table_y_mm")
        if x < 0.0 or x > ITTF_TABLE_LENGTH_MM:
            raise ValueError(f"table_x_mm {x} out of ITTF bounds [0, {ITTF_TABLE_LENGTH_MM}]")
        if y < 0.0 or y > ITTF_TABLE_WIDTH_MM:
            raise ValueError(f"table_y_mm {y} out of ITTF bounds [0, {ITTF_TABLE_WIDTH_MM}]")


@dataclass(frozen=True)
class PoseKeypointsFrame:
    """Dominant-side player upper and lower body keypoints per video frame."""

    frame_index: int
    timestamp_ms: float
    shoulder: Point2D
    elbow: Point2D
    wrist: Point2D
    hip: Point2D
    knee: Point2D
    ankle: Point2D
    opposite_shoulder: Point2D
    opposite_hip: Point2D


@dataclass(frozen=True)
class StrokeEvent:
    """Classified table tennis stroke with biomechanical joint kinematics."""

    id: str
    start_frame: int
    contact_frame: int
    end_frame: int
    stroke_type: StrokeType
    elbow_angle_deg: float
    knee_flexion_deg: float
    shoulder_hip_separation_deg: float
    recovery_time_ms: float
    wrist_speed_px_s: float

    def __post_init__(self) -> None:
        if self.stroke_type not in VALID_STROKE_TYPES:
            raise ValueError(f"Invalid stroke_type: {self.stroke_type}")
        elbow = _require_finite(self.elbow_angle_deg, "elbow_angle_deg")
        knee = _require_finite(self.knee_flexion_deg, "knee_flexion_deg")
        sep = _require_finite(
            self.shoulder_hip_separation_deg, "shoulder_hip_separation_deg"
        )
        rec = _require_finite(self.recovery_time_ms, "recovery_time_ms")
        spd = _require_finite(self.wrist_speed_px_s, "wrist_speed_px_s")
        if elbow <= 0.0 or elbow > 180.0:
            raise ValueError("elbow_angle_deg must be in (0, 180]")
        if knee <= 0.0 or knee > 180.0:
            raise ValueError("knee_flexion_deg must be in (0, 180]")
        if sep < 0.0 or sep > 90.0:
            raise ValueError("shoulder_hip_separation_deg must be in [0, 90]")
        if rec < 0.0:
            raise ValueError("recovery_time_ms must be >= 0")
        if spd < 0.0:
            raise ValueError("wrist_speed_px_s must be >= 0")


@dataclass(frozen=True)
class CoachingRecommendation:
    """Deterministic biomechanical or tactical coaching prescription."""

    id: str
    rule_id: str
    severity: CoachingSeverity
    category: CoachingCategory
    headline: str
    metric_evidence: str
    prescribed_drill: str


@dataclass(frozen=True)
class SessionAnalysisResult:
    session_id: str
    camera_preset: CameraPreset
    quad_area_px: float
    homography_matrix: tuple[tuple[float, float, float], ...]
    bounces: list[BounceEvent] = field(default_factory=list)
    strokes: list[StrokeEvent] = field(default_factory=list)
    recommendations: list[CoachingRecommendation] = field(default_factory=list)
