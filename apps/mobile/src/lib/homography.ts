/**
 * Client-side 4-corner Direct Linear Transform (DLT) planar homography for
 * the 60fps Skia calibration HUD in `apps/mobile`.
 * Mirrors `ml/src/mr_pong_ml/calibration/homography.py`.
 */

import {
  type DepthZone,
  type HomographyMatrix,
  ITTF_NET_X_MM,
  ITTF_TABLE_LENGTH_MM,
  ITTF_TABLE_WIDTH_MM,
  type LateralZone,
  type Point2D,
  type TableCalibrationCorners,
  type TableSide,
  isValidCameraPreset,
} from "../types/telemetry";

export class CalibrationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "CalibrationError";
  }
}

function assertFinitePoint(pt: Point2D, label: string): void {
  if (
    !pt ||
    typeof pt.u !== "number" ||
    typeof pt.v !== "number" ||
    !Number.isFinite(pt.u) ||
    !Number.isFinite(pt.v)
  ) {
    throw new CalibrationError(`${label} must have finite (u, v) coordinates`);
  }
}

export function computeQuadAreaPx(corners: TableCalibrationCorners): number {
  if (!corners || !isValidCameraPreset(corners.camera_preset)) {
    throw new CalibrationError("Invalid camera_preset");
  }
  assertFinitePoint(corners.top_left, "top_left");
  assertFinitePoint(corners.top_right, "top_right");
  assertFinitePoint(corners.bottom_right, "bottom_right");
  assertFinitePoint(corners.bottom_left, "bottom_left");

  const pts: readonly [Point2D, Point2D, Point2D, Point2D] = [
    corners.top_left,
    corners.top_right,
    corners.bottom_right,
    corners.bottom_left,
  ];

  const crossSigns: number[] = [];
  for (let i = 0; i < 4; i++) {
    const p0 = pts[i]!;
    const p1 = pts[(i + 1) % 4]!;
    const p2 = pts[(i + 2) % 4]!;
    const dx1 = p1.u - p0.u;
    const dy1 = p1.v - p0.v;
    const dx2 = p2.u - p1.u;
    const dy2 = p2.v - p1.v;
    crossSigns.push(dx1 * dy2 - dy1 * dx2);
  }

  const allPositive = crossSigns.every((c) => c > 1e-3);
  const allNegative = crossSigns.every((c) => c < -1e-3);
  if (!allPositive && !allNegative) {
    throw new CalibrationError(
      "Table calibration corners must form a strictly convex non-degenerate quad",
    );
  }

  let area2 = 0;
  for (let i = 0; i < 4; i++) {
    const j = (i + 1) % 4;
    area2 += pts[i]!.u * pts[j]!.v - pts[j]!.u * pts[i]!.v;
  }
  const area = Math.abs(area2) * 0.5;
  if (area < 100) {
    throw new CalibrationError(
      `Table calibration quad area too small (${area.toFixed(2)} px^2)`,
    );
  }
  return area;
}

function solveLinear8x8(a: number[][], b: number[]): number[] {
  const n = 8;
  const aug = a.map((row, idx) => [...row, b[idx]!]);

  for (let col = 0; col < n; col++) {
    let pivotRow = col;
    for (let r = col + 1; r < n; r++) {
      if (Math.abs(aug[r]![col]!) > Math.abs(aug[pivotRow]![col]!)) {
        pivotRow = r;
      }
    }
    if (Math.abs(aug[pivotRow]![col]!) < 1e-11) {
      throw new CalibrationError("Singular homography matrix from collinear corners");
    }
    const tmp = aug[col]!;
    aug[col] = aug[pivotRow]!;
    aug[pivotRow] = tmp;

    const pivotVal = aug[col]![col]!;
    for (let j = col; j <= n; j++) {
      aug[col]![j]! /= pivotVal;
    }

    for (let r = 0; r < n; r++) {
      if (r !== col && Math.abs(aug[r]![col]!) > 0) {
        const factor = aug[r]![col]!;
        for (let j = col; j <= n; j++) {
          aug[r]![j]! -= factor * aug[col]![j]!;
        }
      }
    }
  }

  return aug.map((row) => row[n]!);
}

export function computeTableHomography(
  corners: TableCalibrationCorners,
): HomographyMatrix {
  computeQuadAreaPx(corners);

  const srcPts: readonly [Point2D, Point2D, Point2D, Point2D] = [
    corners.top_left,
    corners.top_right,
    corners.bottom_right,
    corners.bottom_left,
  ];
  const dstPts: readonly [
    readonly [number, number],
    readonly [number, number],
    readonly [number, number],
    readonly [number, number],
  ] =
    corners.camera_preset === "end_line"
      ? [
          [ITTF_TABLE_LENGTH_MM, 0],
          [ITTF_TABLE_LENGTH_MM, ITTF_TABLE_WIDTH_MM],
          [0, ITTF_TABLE_WIDTH_MM],
          [0, 0],
        ]
      : [
          [0, 0],
          [ITTF_TABLE_LENGTH_MM, 0],
          [ITTF_TABLE_LENGTH_MM, ITTF_TABLE_WIDTH_MM],
          [0, ITTF_TABLE_WIDTH_MM],
        ];

  const aRows: number[][] = [];
  const bVec: number[] = [];
  for (let i = 0; i < 4; i++) {
    const { u, v } = srcPts[i]!;
    const [x, y] = dstPts[i]!;
    aRows.push([u, v, 1, 0, 0, 0, -u * x, -v * x]);
    bVec.push(x);
    aRows.push([0, 0, 0, u, v, 1, -u * y, -v * y]);
    bVec.push(y);
  }

  const h = solveLinear8x8(aRows, bVec);
  return [
    [h[0]!, h[1]!, h[2]!],
    [h[3]!, h[4]!, h[5]!],
    [h[6]!, h[7]!, 1],
  ];
}

export function projectPixelToTableMm(
  homography: HomographyMatrix,
  pixel: Point2D,
): { x_mm: number; y_mm: number } {
  assertFinitePoint(pixel, "pixel");
  const { u, v } = pixel;
  const denom =
    homography[2][0] * u + homography[2][1] * v + homography[2][2];
  if (Math.abs(denom) < 1e-9) {
    throw new CalibrationError("Point projects to infinity under homography");
  }
  const x_mm =
    (homography[0][0] * u + homography[0][1] * v + homography[0][2]) / denom;
  const y_mm =
    (homography[1][0] * u + homography[1][1] * v + homography[1][2]) / denom;
  return { x_mm, y_mm };
}

export function classifyTableZone(
  x_mm: number,
  y_mm: number,
): { side: TableSide; depth_zone: DepthZone; lateral_zone: LateralZone } {
  const side: TableSide = x_mm < ITTF_NET_X_MM ? "near" : "far";
  const distFromNet = Math.abs(x_mm - ITTF_NET_X_MM);

  let depth_zone: DepthZone;
  if (distFromNet < 450) {
    depth_zone = "short";
  } else if (distFromNet < 750) {
    depth_zone = "middle";
  } else {
    depth_zone = "deep";
  }

  const thirdW = ITTF_TABLE_WIDTH_MM / 3;
  let lateral_zone: LateralZone;
  if (y_mm < thirdW) {
    lateral_zone = "forehand";
  } else if (y_mm < 2 * thirdW) {
    lateral_zone = "center";
  } else {
    lateral_zone = "backhand";
  }

  return { side, depth_zone, lateral_zone };
}
