"""Unit tests for mr_pong_ml calibration, TrackNet bounce detection, pose strokes, and coaching."""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from mr_pong_ml.calibration import (
    CalibrationError,
    classify_table_zone,
    compute_table_homography,
    project_pixel_to_table_mm,
)
from mr_pong_ml.pipeline import analyze_rally_session
from mr_pong_ml.schemas import (
    ITTF_NET_X_MM,
    ITTF_TABLE_LENGTH_MM,
    ITTF_TABLE_WIDTH_MM,
    BallObservation,
    Point2D,
    PoseKeypointsFrame,
    TableCalibrationCorners,
)


def _sample_side_diagonal_corners() -> TableCalibrationCorners:
    return TableCalibrationCorners(
        camera_preset="side_diagonal",
        top_left=Point2D(220.0, 310.0),
        top_right=Point2D(1060.0, 290.0),
        bottom_right=Point2D(1180.0, 650.0),
        bottom_left=Point2D(120.0, 670.0),
    )


class TestMrPongMlPipeline(unittest.TestCase):
    def test_four_corner_homography_reprojects_exact_ittf_corners(self) -> None:
        corners = _sample_side_diagonal_corners()
        h_mat = compute_table_homography(corners)

        tl_x, tl_y = project_pixel_to_table_mm(h_mat, corners.top_left)
        tr_x, tr_y = project_pixel_to_table_mm(h_mat, corners.top_right)
        br_x, br_y = project_pixel_to_table_mm(h_mat, corners.bottom_right)
        bl_x, bl_y = project_pixel_to_table_mm(h_mat, corners.bottom_left)

        self.assertAlmostEqual(tl_x, 0.0, places=4)
        self.assertAlmostEqual(tl_y, 0.0, places=4)
        self.assertAlmostEqual(tr_x, ITTF_TABLE_LENGTH_MM, places=4)
        self.assertAlmostEqual(tr_y, 0.0, places=4)
        self.assertAlmostEqual(br_x, ITTF_TABLE_LENGTH_MM, places=4)
        self.assertAlmostEqual(br_y, ITTF_TABLE_WIDTH_MM, places=4)
        self.assertAlmostEqual(bl_x, 0.0, places=4)
        self.assertAlmostEqual(bl_y, ITTF_TABLE_WIDTH_MM, places=4)

    def test_rejects_collinear_or_self_intersecting_calibration_quad(self) -> None:
        collinear = TableCalibrationCorners(
            camera_preset="end_line",
            top_left=Point2D(100.0, 100.0),
            top_right=Point2D(200.0, 100.0),
            bottom_right=Point2D(300.0, 100.0),
            bottom_left=Point2D(400.0, 100.0),
        )
        with self.assertRaises(CalibrationError):
            compute_table_homography(collinear)

    def test_table_zone_classification_respects_net_and_baseline(self) -> None:
        side, depth, lateral = classify_table_zone(ITTF_NET_X_MM + 200.0, 200.0)
        self.assertEqual((side, depth, lateral), ("far", "short", "forehand"))

        side2, depth2, lateral2 = classify_table_zone(2550.0, 1300.0)
        self.assertEqual((side2, depth2, lateral2), ("far", "deep", "backhand"))

    def test_end_to_end_session_analysis_detects_bounces_strokes_and_coaching(self) -> None:
        corners = TableCalibrationCorners(
            camera_preset="side_diagonal",
            top_left=Point2D(100.0, 200.0),
            top_right=Point2D(1100.0, 200.0),
            bottom_right=Point2D(1100.0, 700.0),
            bottom_left=Point2D(100.0, 700.0),
        )
        # Mid-table bounce on far side (u=800 -> X ~ 1918mm, middle depth zone)
        observations = [
            BallObservation(frame_index=10, timestamp_ms=166.0, u=760.0, v=410.0, confidence=0.92),
            BallObservation(frame_index=11, timestamp_ms=183.0, u=800.0, v=440.0, confidence=0.96),
            BallObservation(frame_index=12, timestamp_ms=200.0, u=835.0, v=415.0, confidence=0.94),
        ]
        # Forehand stroke with upright knee (165 deg) and overextended elbow (168 deg)
        pose_frames = [
            PoseKeypointsFrame(
                frame_index=8,
                timestamp_ms=133.0,
                shoulder=Point2D(300.0, 300.0),
                elbow=Point2D(330.0, 340.0),
                wrist=Point2D(340.0, 380.0),
                hip=Point2D(300.0, 440.0),
                knee=Point2D(305.0, 540.0),
                ankle=Point2D(305.0, 640.0),
                opposite_shoulder=Point2D(260.0, 300.0),
                opposite_hip=Point2D(260.0, 440.0),
            ),
            PoseKeypointsFrame(
                frame_index=9,
                timestamp_ms=150.0,
                shoulder=Point2D(300.0, 300.0),
                elbow=Point2D(340.0, 315.0),
                wrist=Point2D(380.0, 330.0),
                hip=Point2D(300.0, 440.0),
                knee=Point2D(305.0, 540.0),
                ankle=Point2D(302.0, 640.0),
                opposite_shoulder=Point2D(260.0, 300.0),
                opposite_hip=Point2D(260.0, 440.0),
            ),
            PoseKeypointsFrame(
                frame_index=10,
                timestamp_ms=400.0,
                shoulder=Point2D(300.0, 300.0),
                elbow=Point2D(335.0, 295.0),
                wrist=Point2D(385.0, 290.0),
                hip=Point2D(300.0, 440.0),
                knee=Point2D(305.0, 540.0),
                ankle=Point2D(302.0, 640.0),
                opposite_shoulder=Point2D(260.0, 300.0),
                opposite_hip=Point2D(260.0, 440.0),
            ),
        ]

        result = analyze_rally_session(
            session_id="sess-001",
            calibration=corners,
            ball_observations=observations,
            pose_frames=pose_frames,
        )

        self.assertEqual(len(result.bounces), 1)
        self.assertEqual(result.bounces[0].side, "far")
        self.assertEqual(result.bounces[0].depth_zone, "middle")
        self.assertEqual(len(result.strokes), 1)
        rule_ids = {r.rule_id for r in result.recommendations}
        self.assertIn("PLACEMENT_SHALLOW_MID_TABLE", rule_ids)
        self.assertIn("STANCE_HIGH_KNEE_ANGLE", rule_ids)
        self.assertIn("STROKE_LOCKED_ELBOW_FOREHAND", rule_ids)
        self.assertIn("RECOVERY_LATENCY_HIGH", rule_ids)


if __name__ == "__main__":
    unittest.main()
