/**
 * Wire contracts for the Mr-Pong FastAPI service (snake_case, mirrors services/api/schemas.py).
 */

import type {
  BallObservation,
  CoachingCategory,
  PoseKeypointsFrame,
  TableCalibrationCorners,
} from "./telemetry";

export type GuidelineCategory = "setup" | CoachingCategory;
export type GuidelineMediaKind = "image" | "video";

export interface GuidelineMedia {
  readonly kind: GuidelineMediaKind;
  readonly url: string;
  readonly alt_text: string;
}

export interface GuidelineSummary {
  readonly slug: string;
  readonly title: string;
  readonly category: GuidelineCategory;
  readonly summary: string;
  readonly related_rule_ids: readonly string[];
}

export interface GuidelineDetail extends GuidelineSummary {
  readonly steps: readonly string[];
  readonly media: readonly GuidelineMedia[];
}

export interface GuidelineListResponse {
  readonly items: readonly GuidelineSummary[];
}

export interface HealthResponse {
  readonly status: string;
  readonly service: string;
}

export interface ApiErrorBody {
  readonly error: string;
  readonly detail: string;
}

export interface AnalyzeSessionRequest {
  readonly session_id: string;
  readonly calibration: TableCalibrationCorners;
  readonly ball_observations: readonly BallObservation[];
  readonly pose_frames: readonly PoseKeypointsFrame[];
}
