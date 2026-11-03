/**
 * Skia HUD overlay geometry builder for the 4-corner ITTF table calibration
 * and 2D bounce heatmap display.
 */

import { DESIGN_TOKENS } from "../theme/tokens";
import {
  type BounceEvent,
  ITTF_NET_X_MM,
  ITTF_TABLE_LENGTH_MM,
  ITTF_TABLE_WIDTH_MM,
  type Point2D,
  type TableCalibrationCorners,
} from "../types/telemetry";

export interface SkiaHeatmapMarker {
  readonly id: string;
  readonly normX: number;
  readonly normY: number;
  readonly colorHex: string;
  readonly radiusPx: number;
}

export interface TableOverlayModel {
  readonly perimeterPolygon: readonly [Point2D, Point2D, Point2D, Point2D];
  readonly netLine: readonly [Point2D, Point2D];
  readonly strokeColorHex: string;
  readonly heatmapMarkers: readonly SkiaHeatmapMarker[];
}

function lerpPoint(a: Point2D, b: Point2D, t: number): Point2D {
  return {
    u: a.u + (b.u - a.u) * t,
    v: a.v + (b.v - a.v) * t,
  };
}

export function buildTableOverlayModel(
  corners: TableCalibrationCorners,
  bounces: readonly BounceEvent[] = [],
): TableOverlayModel {
  const netRatio = ITTF_NET_X_MM / ITTF_TABLE_LENGTH_MM;
  const netTop = lerpPoint(corners.top_left, corners.top_right, netRatio);
  const netBottom = lerpPoint(corners.bottom_left, corners.bottom_right, netRatio);

  const heatmapMarkers: SkiaHeatmapMarker[] = bounces.map((b) => {
    const colorHex =
      b.depth_zone === "deep"
        ? DESIGN_TOKENS.colors.success
        : b.depth_zone === "middle"
          ? DESIGN_TOKENS.colors.warning
          : DESIGN_TOKENS.colors.primary;

    return {
      id: b.id,
      normX: b.table_x_mm / ITTF_TABLE_LENGTH_MM,
      normY: b.table_y_mm / ITTF_TABLE_WIDTH_MM,
      colorHex,
      radiusPx: 8,
    };
  });

  return {
    perimeterPolygon: [
      corners.top_left,
      corners.top_right,
      corners.bottom_right,
      corners.bottom_left,
    ],
    netLine: [netTop, netBottom],
    strokeColorHex: DESIGN_TOKENS.colors.primary,
    heatmapMarkers,
  };
}
