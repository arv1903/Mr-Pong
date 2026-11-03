"""Calibration subpackage for 4-corner ITTF table homography."""

from .homography import (
    CalibrationError,
    HomographyMatrix,
    classify_table_zone,
    compute_quad_area_px,
    compute_table_homography,
    is_within_table_bounds,
    project_pixel_to_table_mm,
)

__all__ = [
    "CalibrationError",
    "HomographyMatrix",
    "classify_table_zone",
    "compute_quad_area_px",
    "compute_table_homography",
    "is_within_table_bounds",
    "project_pixel_to_table_mm",
]
