"""Pose kinematics & temporal stroke classification subpackage."""

from .stroke_classifier import (
    classify_strokes_from_poses,
    compute_joint_angle_deg,
    compute_segment_separation_deg,
)

__all__ = [
    "classify_strokes_from_poses",
    "compute_joint_angle_deg",
    "compute_segment_separation_deg",
]
