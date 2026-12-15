/**
 * Shared TypeScript telemetry & coaching contracts for Mr-Pong.
 * Kept in strict 1-to-1 parity with `ml/src/mr_pong_ml/schemas.py`
 * and `supabase/migrations/0001_initial_mr_pong_schema.sql`.
 */

export const ITTF_TABLE_LENGTH_MM = 2740.0 as const;
export const ITTF_TABLE_WIDTH_MM = 1525.0 as const;
export const ITTF_NET_X_MM = 1370.0 as const;

export type CameraPreset = "side_diagonal" | "end_line";
export type DepthZone = "short" | "middle" | "deep";
export type LateralZone = "forehand" | "center" | "backhand";
export type TableSide = "near" | "far";

export type StrokeType =
  | "forehand_loop"
  | "forehand_drive"
  | "backhand_drive"
  | "backhand_push"
  | "serve";

export type CoachingSeverity = "critical" | "warning" | "positive";
export type CoachingCategory =
  | "placement"
  | "stance"
  | "stroke_mechanics"
  | "recovery";
export type DominantHand = "right" | "left";
export type GripType = "shakehand" | "penhold";
export type PlayingStyle = "offensive" | "all_round" | "defensive";
export type SessionSourceType = "live" | "upload";

export interface Point2D {
  readonly u: number;
  readonly v: number;
}

export interface TableCalibrationCorners {
  readonly camera_preset: CameraPreset;
  readonly top_left: Point2D;
  readonly top_right: Point2D;
  readonly bottom_right: Point2D;
  readonly bottom_left: Point2D;
}

export interface BallObservation {
  readonly frame_index: number;
  readonly timestamp_ms: number;
  readonly u: number;
  readonly v: number;
  readonly confidence: number;
}

export interface PoseKeypointsFrame {
  readonly frame_index: number;
  readonly timestamp_ms: number;
  readonly shoulder: Point2D;
  readonly elbow: Point2D;
  readonly wrist: Point2D;
  readonly hip: Point2D;
  readonly knee: Point2D;
  readonly ankle: Point2D;
  readonly opposite_shoulder: Point2D;
  readonly opposite_hip: Point2D;
}

export interface BounceEvent {
  readonly id: string;
  readonly frame_index: number;
  readonly timestamp_ms: number;
  readonly pixel_u: number;
  readonly pixel_v: number;
  readonly table_x_mm: number;
  readonly table_y_mm: number;
  readonly depth_zone: DepthZone;
  readonly lateral_zone: LateralZone;
  readonly side: TableSide;
  readonly confidence: number;
}

export interface StrokeEvent {
  readonly id: string;
  readonly start_frame: number;
  readonly contact_frame: number;
  readonly end_frame: number;
  readonly stroke_type: StrokeType;
  readonly elbow_angle_deg: number;
  readonly knee_flexion_deg: number;
  readonly shoulder_hip_separation_deg: number;
  readonly recovery_time_ms: number;
  readonly wrist_speed_px_s: number;
}

export interface CoachingRecommendation {
  readonly id: string;
  readonly rule_id: string;
  readonly severity: CoachingSeverity;
  readonly category: CoachingCategory;
  readonly headline: string;
  readonly metric_evidence: string;
  readonly prescribed_drill: string;
}

export type HomographyMatrix = readonly [
  readonly [number, number, number],
  readonly [number, number, number],
  readonly [number, number, number],
];

export interface SessionAnalysisResult {
  readonly session_id: string;
  readonly camera_preset: CameraPreset;
  readonly quad_area_px: number;
  readonly homography_matrix: HomographyMatrix;
  readonly bounces: readonly BounceEvent[];
  readonly strokes: readonly StrokeEvent[];
  readonly recommendations: readonly CoachingRecommendation[];
}

export interface PlayerProfile {
  readonly id: string;
  readonly email: string;
  readonly display_name: string;
  readonly username: string | null;
  readonly bio: string;
  readonly club: string;
  readonly height_cm: number | null;
  readonly dominant_hand: DominantHand;
  readonly grip_type: GripType;
  readonly playing_style: PlayingStyle;
  readonly preferred_camera_preset: CameraPreset;
  readonly avatar_url: string | null;
}

const VALID_PRESETS: Record<string, true> = {
  side_diagonal: true,
  end_line: true,
};
const VALID_STROKES: Record<string, true> = {
  forehand_loop: true,
  forehand_drive: true,
  backhand_drive: true,
  backhand_push: true,
  serve: true,
};
const VALID_DOMINANT_HANDS: Record<string, true> = {
  right: true,
  left: true,
};
const VALID_GRIP_TYPES: Record<string, true> = {
  shakehand: true,
  penhold: true,
};
const VALID_PLAYING_STYLES: Record<string, true> = {
  offensive: true,
  all_round: true,
  defensive: true,
};

export function validateBounceRecord(input: {
  table_x_mm: number | null | undefined;
  table_y_mm: number | null | undefined;
  confidence: number | null | undefined;
}): { valid: boolean; reason?: string } {
  if (
    input.table_x_mm === null ||
    input.table_x_mm === undefined ||
    !Number.isFinite(input.table_x_mm)
  ) {
    return { valid: false, reason: "table_x_mm must be finite" };
  }
  if (
    input.table_y_mm === null ||
    input.table_y_mm === undefined ||
    !Number.isFinite(input.table_y_mm)
  ) {
    return { valid: false, reason: "table_y_mm must be finite" };
  }
  if (
    input.confidence === null ||
    input.confidence === undefined ||
    !Number.isFinite(input.confidence)
  ) {
    return { valid: false, reason: "confidence must be finite" };
  }
  if (input.table_x_mm < 0 || input.table_x_mm > ITTF_TABLE_LENGTH_MM) {
    return { valid: false, reason: "table_x_mm out of ITTF bounds [0, 2740]" };
  }
  if (input.table_y_mm < 0 || input.table_y_mm > ITTF_TABLE_WIDTH_MM) {
    return { valid: false, reason: "table_y_mm out of ITTF bounds [0, 1525]" };
  }
  if (input.confidence < 0 || input.confidence > 1) {
    return { valid: false, reason: "confidence out of bounds [0, 1]" };
  }
  return { valid: true };
}

export function isValidCameraPreset(value: unknown): value is CameraPreset {
  return typeof value === "string" && VALID_PRESETS[value] === true;
}

export function isValidStrokeType(value: unknown): value is StrokeType {
  return typeof value === "string" && VALID_STROKES[value] === true;
}

export function validateProfileRecord(input: {
  display_name: string | null | undefined;
  dominant_hand: string | null | undefined;
  grip_type: string | null | undefined;
  playing_style: string | null | undefined;
  preferred_camera_preset: string | null | undefined;
  height_cm?: number | null | undefined;
}): { valid: boolean; reason?: string } {
  if (typeof input.display_name !== "string" || input.display_name.trim().length === 0) {
    return { valid: false, reason: "display_name must be a non-empty string" };
  }
  if (typeof input.dominant_hand !== "string" || VALID_DOMINANT_HANDS[input.dominant_hand] !== true) {
    return { valid: false, reason: "dominant_hand must be 'right' or 'left'" };
  }
  if (typeof input.grip_type !== "string" || VALID_GRIP_TYPES[input.grip_type] !== true) {
    return { valid: false, reason: "grip_type must be 'shakehand' or 'penhold'" };
  }
  if (typeof input.playing_style !== "string" || VALID_PLAYING_STYLES[input.playing_style] !== true) {
    return { valid: false, reason: "playing_style must be 'offensive', 'all_round', or 'defensive'" };
  }
  if (!isValidCameraPreset(input.preferred_camera_preset)) {
    return { valid: false, reason: "preferred_camera_preset must be 'side_diagonal' or 'end_line'" };
  }
  if (input.height_cm !== null && input.height_cm !== undefined) {
    if (!Number.isFinite(input.height_cm) || input.height_cm < 100.0 || input.height_cm > 250.0) {
      return { valid: false, reason: "height_cm must be null or in [100, 250]" };
    }
  }
  return { valid: true };
}
