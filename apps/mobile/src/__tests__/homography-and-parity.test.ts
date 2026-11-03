import { Database } from "bun:sqlite";
import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";
import { buildTableOverlayModel } from "../components/TableHomographyOverlay";
import {
  CalibrationError,
  classifyTableZone,
  computeTableHomography,
  projectPixelToTableMm,
} from "../lib/homography";
import {
  ITTF_NET_X_MM,
  ITTF_TABLE_LENGTH_MM,
  ITTF_TABLE_WIDTH_MM,
  type TableCalibrationCorners,
  validateBounceRecord,
} from "../types/telemetry";

describe("Mr-Pong 4-Corner Homography & Dual-Assertion Database Parity", () => {
  const sampleCorners: TableCalibrationCorners = {
    camera_preset: "side_diagonal",
    top_left: { u: 220, v: 310 },
    top_right: { u: 1060, v: 290 },
    bottom_right: { u: 1180, v: 650 },
    bottom_left: { u: 120, v: 670 },
  };

  test("projects all 4 calibrated pixel corners to exact ITTF millimeter dimensions (2740x1525)", () => {
    const h = computeTableHomography(sampleCorners);

    const tl = projectPixelToTableMm(h, sampleCorners.top_left);
    const tr = projectPixelToTableMm(h, sampleCorners.top_right);
    const br = projectPixelToTableMm(h, sampleCorners.bottom_right);
    const bl = projectPixelToTableMm(h, sampleCorners.bottom_left);

    expect(tl.x_mm).toBeCloseTo(0, 4);
    expect(tl.y_mm).toBeCloseTo(0, 4);
    expect(tr.x_mm).toBeCloseTo(ITTF_TABLE_LENGTH_MM, 4);
    expect(tr.y_mm).toBeCloseTo(0, 4);
    expect(br.x_mm).toBeCloseTo(ITTF_TABLE_LENGTH_MM, 4);
    expect(br.y_mm).toBeCloseTo(ITTF_TABLE_WIDTH_MM, 4);
    expect(bl.x_mm).toBeCloseTo(0, 4);
    expect(bl.y_mm).toBeCloseTo(ITTF_TABLE_WIDTH_MM, 4);
  });

  test("rejects degenerate collinear or self-intersecting 4-corner quads", () => {
    expect(() =>
      computeTableHomography({
        camera_preset: "end_line",
        top_left: { u: 100, v: 100 },
        top_right: { u: 200, v: 100 },
        bottom_right: { u: 300, v: 100 },
        bottom_left: { u: 400, v: 100 },
      }),
    ).toThrow(CalibrationError);
  });

  test("builds Skia HUD overlay model with net line at midpoint ratio", () => {
    const overlay = buildTableOverlayModel(sampleCorners, [
      {
        id: "b-1",
        frame_index: 12,
        timestamp_ms: 200,
        pixel_u: 900,
        pixel_v: 400,
        table_x_mm: 2450,
        table_y_mm: 300,
        depth_zone: "deep",
        lateral_zone: "forehand",
        side: "far",
        confidence: 0.95,
      },
    ]);
    expect(overlay.netLine[0].u).toBeCloseTo(640, 4);
    expect(overlay.heatmapMarkers).toHaveLength(1);
    expect(overlay.heatmapMarkers[0]?.normX).toBeCloseTo(2450 / ITTF_TABLE_LENGTH_MM, 5);
  });

  test("classifies ITTF table zones identically to Python mr_pong_ml", () => {
    expect(classifyTableZone(ITTF_NET_X_MM + 200, 200)).toEqual({
      side: "far",
      depth_zone: "short",
      lateral_zone: "forehand",
    });
    expect(classifyTableZone(2550, 1300)).toEqual({
      side: "far",
      depth_zone: "deep",
      lateral_zone: "backhand",
    });
  });

  test("dual-assertion parity: TypeScript validator and SQL schema CHECK constraints agree on boundary & NULL inputs", () => {
    const sqlPath = path.resolve(
      import.meta.dir,
      "../../../../supabase/migrations/0001_initial_mr_pong_schema.sql",
    );
    const fullMigrationSql = fs.readFileSync(sqlPath, "utf8");
    const [sqliteDdl, postgresRls] = fullMigrationSql.split("-- @postgres-rls-begin");
    expect(postgresRls).toBeDefined();
    expect(postgresRls?.includes("ENABLE ROW LEVEL SECURITY")).toBe(true);
    const db = new Database(":memory:");
    db.exec("PRAGMA foreign_keys = ON;");
    db.exec(sqliteDdl!);
    db.run(
      "INSERT INTO sessions (id, user_id, camera_preset, fps, status) VALUES (?, ?, ?, ?, ?)",
      ["sess-parity", "user-1", "side_diagonal", 60, "completed"],
    );

    const insertBounceStmt = db.prepare(`
      INSERT INTO ball_bounces (
        id, session_id, frame_index, timestamp_ms, pixel_u, pixel_v,
        table_x_mm, table_y_mm, depth_zone, lateral_zone, side, confidence
      ) VALUES (?, 'sess-parity', 1, 16.6, 500.0, 300.0, ?, ?, 'deep', 'forehand', 'far', ?)
    `);

    const cases: Array<{
      id: string;
      table_x_mm: number | null;
      table_y_mm: number | null;
      confidence: number | null;
      expectedValid: boolean;
    }> = [
      { id: "origin-boundary", table_x_mm: 0.0, table_y_mm: 0.0, confidence: 0.0, expectedValid: true },
      { id: "max-ittf-boundary", table_x_mm: 2740.0, table_y_mm: 1525.0, confidence: 1.0, expectedValid: true },
      { id: "negative-x", table_x_mm: -0.01, table_y_mm: 500.0, confidence: 0.9, expectedValid: false },
      { id: "overflow-x", table_x_mm: 2740.01, table_y_mm: 500.0, confidence: 0.9, expectedValid: false },
      { id: "negative-y", table_x_mm: 1200.0, table_y_mm: -1.0, confidence: 0.9, expectedValid: false },
      { id: "overflow-y", table_x_mm: 1200.0, table_y_mm: 1525.5, confidence: 0.9, expectedValid: false },
      { id: "overflow-conf", table_x_mm: 1200.0, table_y_mm: 500.0, confidence: 1.05, expectedValid: false },
      { id: "null-x", table_x_mm: null, table_y_mm: 500.0, confidence: 0.9, expectedValid: false },
      { id: "null-y", table_x_mm: 1200.0, table_y_mm: null, confidence: 0.9, expectedValid: false },
      { id: "null-conf", table_x_mm: 1200.0, table_y_mm: 500.0, confidence: null, expectedValid: false },
    ];

    for (const c of cases) {
      const appCheck = validateBounceRecord(c);
      let dbAccepted = false;
      try {
        insertBounceStmt.run(c.id, c.table_x_mm, c.table_y_mm, c.confidence);
        dbAccepted = true;
      } catch {
        dbAccepted = false;
      }

      expect(appCheck.valid).toBe(c.expectedValid);
      expect(dbAccepted).toBe(c.expectedValid);
    }

    db.close();
  });
});
