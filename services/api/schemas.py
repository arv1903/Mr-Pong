"""Pydantic v2 request and response schemas for the Mr-Pong FastAPI service."""

from __future__ import annotations

from dataclasses import asdict
import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from mr_pong_ml.schemas import (
    BallObservation,
    CameraPreset,
    CoachingCategory,
    CoachingSeverity,
    DepthZone,
    DominantHand,
    GripType,
    LateralZone,
    PlayingStyle,
    Point2D,
    PoseKeypointsFrame,
    SessionAnalysisResult,
    StrokeType,
    TableCalibrationCorners,
    TableSide,
)
from services.api.guidelines import GuidelineCategory, GuidelineMediaKind


def _validate_finite_float(value: Any, field_name: str) -> float:
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a finite number")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{field_name} must be finite")
    return fval


class Point2DSchema(BaseModel):
    """2D image pixel coordinate (u, v)."""

    model_config = ConfigDict(extra="forbid")

    u: float
    v: float

    @field_validator("u", "v", mode="before")
    @classmethod
    def _ensure_finite(cls, value: Any, info: Any) -> float:
        return _validate_finite_float(value, str(info.field_name))

    def to_domain(self) -> Point2D:
        return Point2D(u=self.u, v=self.v)


class TableCalibrationCornersSchema(BaseModel):
    """4-corner ITTF table calibration quad in pixel coordinates."""

    model_config = ConfigDict(extra="forbid")

    camera_preset: CameraPreset
    top_left: Point2DSchema
    top_right: Point2DSchema
    bottom_right: Point2DSchema
    bottom_left: Point2DSchema

    def to_domain(self) -> TableCalibrationCorners:
        return TableCalibrationCorners(
            camera_preset=self.camera_preset,
            top_left=self.top_left.to_domain(),
            top_right=self.top_right.to_domain(),
            bottom_right=self.bottom_right.to_domain(),
            bottom_left=self.bottom_left.to_domain(),
        )


class BallObservationSchema(BaseModel):
    """Single-frame ball detection observation from TrackNet."""

    model_config = ConfigDict(extra="forbid")

    frame_index: int = Field(ge=0)
    timestamp_ms: float = Field(ge=0.0)
    u: float
    v: float
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("timestamp_ms", "u", "v", "confidence", mode="before")
    @classmethod
    def _ensure_finite(cls, value: Any, info: Any) -> float:
        return _validate_finite_float(value, str(info.field_name))

    def to_domain(self) -> BallObservation:
        return BallObservation(
            frame_index=self.frame_index,
            timestamp_ms=self.timestamp_ms,
            u=self.u,
            v=self.v,
            confidence=self.confidence,
        )


class PoseKeypointsFrameSchema(BaseModel):
    """Player upper and lower body keypoints for a single video frame."""

    model_config = ConfigDict(extra="forbid")

    frame_index: int = Field(ge=0)
    timestamp_ms: float = Field(ge=0.0)
    shoulder: Point2DSchema
    elbow: Point2DSchema
    wrist: Point2DSchema
    hip: Point2DSchema
    knee: Point2DSchema
    ankle: Point2DSchema
    opposite_shoulder: Point2DSchema
    opposite_hip: Point2DSchema

    @field_validator("timestamp_ms", mode="before")
    @classmethod
    def _ensure_finite(cls, value: Any, info: Any) -> float:
        return _validate_finite_float(value, str(info.field_name))

    def to_domain(self) -> PoseKeypointsFrame:
        return PoseKeypointsFrame(
            frame_index=self.frame_index,
            timestamp_ms=self.timestamp_ms,
            shoulder=self.shoulder.to_domain(),
            elbow=self.elbow.to_domain(),
            wrist=self.wrist.to_domain(),
            hip=self.hip.to_domain(),
            knee=self.knee.to_domain(),
            ankle=self.ankle.to_domain(),
            opposite_shoulder=self.opposite_shoulder.to_domain(),
            opposite_hip=self.opposite_hip.to_domain(),
        )


class AnalyzeSessionRequestSchema(BaseModel):
    """Request payload for POST /api/v1/sessions/analyze."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    calibration: TableCalibrationCornersSchema
    ball_observations: list[BallObservationSchema] = Field(default_factory=list)
    pose_frames: list[PoseKeypointsFrameSchema] = Field(default_factory=list)

    @field_validator("session_id")
    @classmethod
    def _require_non_empty_session_id(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("session_id is required")
        return value.strip()

    def to_domain(
        self,
    ) -> tuple[str, TableCalibrationCorners, list[BallObservation], list[PoseKeypointsFrame]]:
        return (
            self.session_id,
            self.calibration.to_domain(),
            [obs.to_domain() for obs in self.ball_observations],
            [frame.to_domain() for frame in self.pose_frames],
        )


class BounceEventSchema(BaseModel):
    """Projected table bounce in canonical ITTF millimeter coordinates."""

    id: str
    frame_index: int
    timestamp_ms: float
    pixel_u: float
    pixel_v: float
    table_x_mm: float = Field(ge=0.0, le=2740.0)
    table_y_mm: float = Field(ge=0.0, le=1525.0)
    depth_zone: DepthZone
    lateral_zone: LateralZone
    side: TableSide
    confidence: float = Field(ge=0.0, le=1.0)


class StrokeEventSchema(BaseModel):
    """Classified player stroke with joint angle kinematics."""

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


class CoachingRecommendationSchema(BaseModel):
    """Deterministic biomechanical or tactical coaching prescription."""

    id: str
    rule_id: str
    severity: CoachingSeverity
    category: CoachingCategory
    headline: str
    metric_evidence: str
    prescribed_drill: str


class AnalyzeSessionResponseSchema(BaseModel):
    """Validated analysis output for POST /api/v1/sessions/analyze."""

    session_id: str
    camera_preset: CameraPreset
    quad_area_px: float
    homography_matrix: list[list[float]]
    bounces: list[BounceEventSchema]
    strokes: list[StrokeEventSchema]
    recommendations: list[CoachingRecommendationSchema]


class HealthResponseSchema(BaseModel):
    """Readiness probe response for GET /health."""

    status: str
    service: str


class ErrorResponseSchema(BaseModel):
    """Structured API error envelope."""

    error: str
    detail: str


PROFILE_BIO_MAX_LENGTH = 500
PROFILE_CLUB_MAX_LENGTH = 100
PROFILE_USERNAME_MAX_LENGTH = 50


class ProfileResponseSchema(BaseModel):
    """Player profile data for GET /api/v1/profile."""

    id: str
    email: str
    display_name: str
    username: str | None
    bio: str
    club: str
    height_cm: float | None
    dominant_hand: DominantHand
    grip_type: GripType
    playing_style: PlayingStyle
    preferred_camera_preset: CameraPreset
    avatar_url: str | None
    created_at: str
    updated_at: str


class UpdateProfileRequestSchema(BaseModel):
    """Request payload for PATCH /api/v1/profile."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = None
    username: str | None = None
    bio: str | None = None
    club: str | None = None
    height_cm: float | None = None
    dominant_hand: DominantHand | None = None
    grip_type: GripType | None = None
    playing_style: PlayingStyle | None = None
    preferred_camera_preset: CameraPreset | None = None
    avatar_url: str | None = None

    @field_validator(
        "display_name",
        "bio",
        "club",
        "dominant_hand",
        "grip_type",
        "playing_style",
        "preferred_camera_preset",
        mode="before",
    )
    @classmethod
    def _reject_null_for_required_columns(cls, value: Any, info: Any) -> Any:
        if value is None:
            raise ValueError(f"{info.field_name} cannot be null")
        return value

    @field_validator("display_name")
    @classmethod
    def _require_non_empty_display_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("display_name cannot be empty or whitespace only")
        return stripped

    @field_validator("bio")
    @classmethod
    def _limit_bio(cls, value: str) -> str:
        if len(value) > PROFILE_BIO_MAX_LENGTH:
            raise ValueError(f"bio must be {PROFILE_BIO_MAX_LENGTH} characters or less")
        return value

    @field_validator("club")
    @classmethod
    def _limit_club(cls, value: str) -> str:
        if len(value) > PROFILE_CLUB_MAX_LENGTH:
            raise ValueError(f"club must be {PROFILE_CLUB_MAX_LENGTH} characters or less")
        return value

    @field_validator("height_cm")
    @classmethod
    def _validate_height_cm(cls, value: float | None) -> float | None:
        if value is not None:
            if not isinstance(value, (int, float)) or not (100.0 <= value <= 250.0):
                raise ValueError("height_cm must be in [100.0, 250.0] if provided")
        return value

    @field_validator("username")
    @classmethod
    def _validate_username(cls, value: str | None) -> str | None:
        if value is not None and len(value) > PROFILE_USERNAME_MAX_LENGTH:
            raise ValueError(f"username must be {PROFILE_USERNAME_MAX_LENGTH} characters or less")
        return value


class GuidelineSummarySchema(BaseModel):
    """Guideline list item without steps or media."""

    slug: str
    title: str
    category: GuidelineCategory
    summary: str
    related_rule_ids: list[str]


class GuidelineListResponseSchema(BaseModel):
    items: list[GuidelineSummarySchema]


class GuidelineMediaSchema(BaseModel):
    """Guideline media with a resolved public Storage URL."""

    kind: GuidelineMediaKind
    url: str
    alt_text: str


class GuidelineDetailSchema(GuidelineSummarySchema):
    steps: list[str]
    media: list[GuidelineMediaSchema]


def parse_analyze_session_payload(
    payload: dict[str, Any],
) -> tuple[str, TableCalibrationCorners, list[BallObservation], list[PoseKeypointsFrame]]:
    """Validate and deserialize a JSON session analysis request into mr_pong_ml types."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")
    try:
        parsed = AnalyzeSessionRequestSchema.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc
    return parsed.to_domain()


def serialize_analysis_result(result: SessionAnalysisResult) -> dict[str, Any]:
    """Serialize SessionAnalysisResult into a validated JSON-compatible dictionary."""
    data = asdict(result)
    data["homography_matrix"] = [list(row) for row in result.homography_matrix]
    return AnalyzeSessionResponseSchema.model_validate(data).model_dump()
