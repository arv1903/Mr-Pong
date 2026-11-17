"""4-corner Direct Linear Transform (DLT) planar homography for ITTF tables."""

from __future__ import annotations

from ..schemas import (
    ITTF_NET_X_MM,
    ITTF_TABLE_LENGTH_MM,
    ITTF_TABLE_WIDTH_MM,
    DepthZone,
    LateralZone,
    Point2D,
    TableCalibrationCorners,
    TableSide,
)

HomographyMatrix = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]


class CalibrationError(ValueError):
    """Raised when the 4 table calibration corners form a degenerate quad."""


def compute_quad_area_px(corners: TableCalibrationCorners) -> float:
    """Compute signed shoelace polygon area of the 4 calibration corners.

    Rejects collinear, zero-area, or self-intersecting butterfly quads.
    """
    pts = [
        corners.top_left,
        corners.top_right,
        corners.bottom_right,
        corners.bottom_left,
    ]
    # Check all 4 interior cross products have consistent orientation (convex quad)
    cross_signs: list[float] = []
    for i in range(4):
        p0 = pts[i]
        p1 = pts[(i + 1) % 4]
        p2 = pts[(i + 2) % 4]
        dx1, dy1 = p1.u - p0.u, p1.v - p0.v
        dx2, dy2 = p2.u - p1.u, p2.v - p1.v
        cross = dx1 * dy2 - dy1 * dx2
        cross_signs.append(cross)

    if all(c > 1e-3 for c in cross_signs) or all(c < -1e-3 for c in cross_signs):
        pass
    else:
        raise CalibrationError(
            "Table calibration corners must form a strictly convex non-degenerate quad"
        )

    area2 = 0.0
    for i in range(4):
        j = (i + 1) % 4
        area2 += pts[i].u * pts[j].v - pts[j].u * pts[i].v
    area = abs(area2) * 0.5
    if area < 100.0:
        raise CalibrationError(f"Table calibration quad area too small ({area:.2f} px^2)")
    return area


def _solve_linear_8x8(a: list[list[float]], b: list[float]) -> list[float]:
    """Solve an 8x8 linear system Ax = b via Gaussian elimination with partial pivoting."""
    n = 8
    aug = [row[:] + [b[idx]] for idx, row in enumerate(a)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot_row][col]) < 1e-11:
            raise CalibrationError("Singular homography matrix from collinear corners")
        aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot_val = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= pivot_val

        for r in range(n):
            if r != col and abs(aug[r][col]) > 0.0:
                factor = aug[r][col]
                for j in range(col, n + 1):
                    aug[r][j] -= factor * aug[col][j]

    return [aug[i][n] for i in range(n)]


def compute_table_homography(corners: TableCalibrationCorners) -> HomographyMatrix:
    """Compute the 3x3 homography matrix H mapping pixel (u, v) -> ITTF table (X, Y) mm."""
    compute_quad_area_px(corners)

    src_pts = [
        (corners.top_left.u, corners.top_left.v),
        (corners.top_right.u, corners.top_right.v),
        (corners.bottom_right.u, corners.bottom_right.v),
        (corners.bottom_left.u, corners.bottom_left.v),
    ]
    if corners.camera_preset == "end_line":
        dst_pts = [
            (ITTF_TABLE_LENGTH_MM, 0.0),
            (ITTF_TABLE_LENGTH_MM, ITTF_TABLE_WIDTH_MM),
            (0.0, ITTF_TABLE_WIDTH_MM),
            (0.0, 0.0),
        ]
    else:
        dst_pts = [
            (0.0, 0.0),
            (ITTF_TABLE_LENGTH_MM, 0.0),
            (ITTF_TABLE_LENGTH_MM, ITTF_TABLE_WIDTH_MM),
            (0.0, ITTF_TABLE_WIDTH_MM),
        ]

    a_rows: list[list[float]] = []
    b_vec: list[float] = []
    for (u, v), (x, y) in zip(src_pts, dst_pts, strict=True):
        a_rows.append([u, v, 1.0, 0.0, 0.0, 0.0, -u * x, -v * x])
        b_vec.append(x)
        a_rows.append([0.0, 0.0, 0.0, u, v, 1.0, -u * y, -v * y])
        b_vec.append(y)

    h = _solve_linear_8x8(a_rows, b_vec)
    return (
        (h[0], h[1], h[2]),
        (h[3], h[4], h[5]),
        (h[6], h[7], 1.0),
    )


def project_pixel_to_table_mm(
    homography: HomographyMatrix, pixel: Point2D
) -> tuple[float, float]:
    """Project an image pixel (u, v) through H into (X_mm, Y_mm) on the table plane."""
    u, v = pixel.u, pixel.v
    denom = homography[2][0] * u + homography[2][1] * v + homography[2][2]
    if abs(denom) < 1e-9:
        raise CalibrationError("Point projects to infinity under homography")
    x_mm = (homography[0][0] * u + homography[0][1] * v + homography[0][2]) / denom
    y_mm = (homography[1][0] * u + homography[1][1] * v + homography[1][2]) / denom
    return (x_mm, y_mm)


def is_within_table_bounds(
    x_mm: float, y_mm: float, tolerance_mm: float = 0.0
) -> bool:
    """Return True if (x_mm, y_mm) lies on the 2740mm x 1525mm ITTF table surface."""
    return (
        -tolerance_mm <= x_mm <= ITTF_TABLE_LENGTH_MM + tolerance_mm
        and -tolerance_mm <= y_mm <= ITTF_TABLE_WIDTH_MM + tolerance_mm
    )


def classify_table_zone(
    x_mm: float, y_mm: float
) -> tuple[TableSide, DepthZone, LateralZone]:
    """Classify a table coordinate (x_mm, y_mm) into side, depth zone, and lateral zone.

    Depth is measured relative to the net (X = 1370 mm) toward the respective endline:
    - [0, 450) mm from net: 'short'
    - [450, 750) mm from net: 'middle'
    - [750, 1370] mm from net: 'deep' (past half-court depth toward baseline)
    """
    side: TableSide = "near" if x_mm < ITTF_NET_X_MM else "far"
    dist_from_net = abs(x_mm - ITTF_NET_X_MM)

    if dist_from_net < 450.0:
        depth: DepthZone = "short"
    elif dist_from_net < 750.0:
        depth = "middle"
    else:
        depth = "deep"

    third_w = ITTF_TABLE_WIDTH_MM / 3.0
    if y_mm < third_w:
        lateral: LateralZone = "forehand"
    elif y_mm < 2.0 * third_w:
        lateral = "center"
    else:
        lateral = "backhand"

    return side, depth, lateral
