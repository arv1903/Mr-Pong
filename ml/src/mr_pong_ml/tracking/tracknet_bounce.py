"""TrackNet 3-frame sliding window ball trajectory & bounce event detector."""

from __future__ import annotations

from ..calibration.homography import (
    HomographyMatrix,
    classify_table_zone,
    is_within_table_bounds,
    project_pixel_to_table_mm,
)
from ..schemas import (
    ITTF_TABLE_LENGTH_MM,
    ITTF_TABLE_WIDTH_MM,
    BallObservation,
    BounceEvent,
    Point2D,
)


def detect_bounces_from_trajectory(
    observations: list[BallObservation],
    homography: HomographyMatrix,
    session_id: str,
    min_confidence: float = 0.5,
    min_vertical_reversal_px: float = 1.5,
) -> list[BounceEvent]:
    """Identify table bounce events from 3-frame TrackNet ball observations.

    In image pixel coordinates, +v points downward. A ball descending onto the table
    has dv_before = v[i] - v[i-1] > 0, and immediately after bouncing upward off the
    table plane (Z = 0) has dv_after = v[i+1] - v[i] < 0.
    Each candidate local maximum in v is projected through H and retained only if it
    lands within the 2740mm x 1525mm ITTF table surface.
    """
    valid = [obs for obs in observations if obs.confidence >= min_confidence]
    valid.sort(key=lambda o: o.frame_index)
    if len(valid) < 3:
        return []

    bounces: list[BounceEvent] = []
    for idx in range(1, len(valid) - 1):
        prev_obs = valid[idx - 1]
        curr_obs = valid[idx]
        next_obs = valid[idx + 1]

        dv_before = curr_obs.v - prev_obs.v
        dv_after = next_obs.v - curr_obs.v

        if dv_before >= min_vertical_reversal_px and dv_after <= -min_vertical_reversal_px:
            raw_x, raw_y = project_pixel_to_table_mm(
                homography, Point2D(u=curr_obs.u, v=curr_obs.v)
            )
            if not is_within_table_bounds(raw_x, raw_y, tolerance_mm=15.0):
                continue

            clamped_x = min(max(raw_x, 0.0), ITTF_TABLE_LENGTH_MM)
            clamped_y = min(max(raw_y, 0.0), ITTF_TABLE_WIDTH_MM)
            side, depth_zone, lateral_zone = classify_table_zone(clamped_x, clamped_y)

            bounces.append(
                BounceEvent(
                    id=f"{session_id}-bounce-{curr_obs.frame_index}",
                    frame_index=curr_obs.frame_index,
                    timestamp_ms=curr_obs.timestamp_ms,
                    pixel_u=curr_obs.u,
                    pixel_v=curr_obs.v,
                    table_x_mm=round(clamped_x, 2),
                    table_y_mm=round(clamped_y, 2),
                    depth_zone=depth_zone,
                    lateral_zone=lateral_zone,
                    side=side,
                    confidence=round(curr_obs.confidence, 4),
                )
            )

    return bounces
