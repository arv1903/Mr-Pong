"""Pose keypoint kinematics & temporal stroke classifier."""

from __future__ import annotations

import math

from ..schemas import Point2D, PoseKeypointsFrame, StrokeEvent, StrokeType


def compute_joint_angle_deg(a: Point2D, vertex: Point2D, c: Point2D) -> float:
    """Compute the interior joint angle ABC in degrees (0, 180]."""
    v1x, v1y = a.u - vertex.u, a.v - vertex.v
    v2x, v2y = c.u - vertex.u, c.v - vertex.v
    norm1 = math.hypot(v1x, v1y)
    norm2 = math.hypot(v2x, v2y)
    if norm1 < 1e-6 or norm2 < 1e-6:
        return 180.0
    cos_theta = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (norm1 * norm2)))
    angle = math.degrees(math.acos(cos_theta))
    return max(1.0, min(180.0, angle))


def compute_segment_separation_deg(
    s1: Point2D, s2: Point2D, h1: Point2D, h2: Point2D
) -> float:
    """Compute acute angle (0..90 deg) between shoulder line and hip line."""
    sx, sy = s2.u - s1.u, s2.v - s1.v
    hx, hy = h2.u - h1.u, h2.v - h1.v
    ns = math.hypot(sx, sy)
    nh = math.hypot(hx, hy)
    if ns < 1e-6 or nh < 1e-6:
        return 0.0
    cos_val = abs((sx * hx + sy * hy) / (ns * nh))
    cos_val = max(0.0, min(1.0, cos_val))
    return round(math.degrees(math.acos(cos_val)), 2)


def classify_strokes_from_poses(
    pose_frames: list[PoseKeypointsFrame],
    session_id: str,
    min_wrist_speed_px_s: float = 220.0,
) -> list[StrokeEvent]:
    """Detect and classify table tennis strokes from temporal pose sequences.

    Evaluates wrist speed peaks and classifies each stroke window using:
    - Forehand vs. Backhand lateral wrist displacement relative to torso midline
    - Upward brushing component (loop vs. flat drive vs. downward push)
    - Elbow angle, knee flexion angle, shoulder-hip separation, and recovery latency
    """
    frames = sorted(pose_frames, key=lambda f: f.frame_index)
    if len(frames) < 3:
        return []

    speeds: list[float] = [0.0]
    for i in range(1, len(frames)):
        dt_s = (frames[i].timestamp_ms - frames[i - 1].timestamp_ms) / 1000.0
        if dt_s <= 1e-6:
            speeds.append(0.0)
            continue
        dist = math.hypot(
            frames[i].wrist.u - frames[i - 1].wrist.u,
            frames[i].wrist.v - frames[i - 1].wrist.v,
        )
        speeds.append(dist / dt_s)

    strokes: list[StrokeEvent] = []
    last_contact_idx = -3

    for i in range(1, len(frames) - 1):
        if i - last_contact_idx < 2:
            continue
        if speeds[i] < min_wrist_speed_px_s:
            continue
        if not (speeds[i] >= speeds[i - 1] and speeds[i] >= speeds[i + 1]):
            continue

        start_frame_obj = frames[i - 1]
        contact_frame_obj = frames[i]
        end_frame_obj = frames[i + 1]

        elbow_deg = compute_joint_angle_deg(
            contact_frame_obj.shoulder,
            contact_frame_obj.elbow,
            contact_frame_obj.wrist,
        )
        knee_deg = compute_joint_angle_deg(
            contact_frame_obj.hip,
            contact_frame_obj.knee,
            contact_frame_obj.ankle,
        )
        sep_deg = compute_segment_separation_deg(
            contact_frame_obj.shoulder,
            contact_frame_obj.opposite_shoulder,
            contact_frame_obj.hip,
            contact_frame_obj.opposite_hip,
        )

        du = end_frame_obj.wrist.u - start_frame_obj.wrist.u
        dv = end_frame_obj.wrist.v - start_frame_obj.wrist.v
        torso_center_u = 0.5 * (
            contact_frame_obj.shoulder.u + contact_frame_obj.opposite_shoulder.u
        )
        is_forehand_side = contact_frame_obj.wrist.u >= torso_center_u

        if dv < -25.0 and is_forehand_side and sep_deg >= 12.0:
            stroke_type: StrokeType = "forehand_loop"
        elif is_forehand_side and abs(du) >= 15.0:
            stroke_type = "forehand_drive"
        elif not is_forehand_side and dv > 10.0 and speeds[i] < 450.0:
            stroke_type = "backhand_push"
        else:
            stroke_type = "backhand_drive"

        recovery_ms = max(
            120.0,
            round((end_frame_obj.timestamp_ms - contact_frame_obj.timestamp_ms) * 2.5, 1),
        )

        strokes.append(
            StrokeEvent(
                id=f"{session_id}-stroke-{contact_frame_obj.frame_index}",
                start_frame=start_frame_obj.frame_index,
                contact_frame=contact_frame_obj.frame_index,
                end_frame=end_frame_obj.frame_index,
                stroke_type=stroke_type,
                elbow_angle_deg=round(elbow_deg, 2),
                knee_flexion_deg=round(knee_deg, 2),
                shoulder_hip_separation_deg=sep_deg,
                recovery_time_ms=recovery_ms,
                wrist_speed_px_s=round(speeds[i], 2),
            )
        )
        last_contact_idx = i

    return strokes
