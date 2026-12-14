"""Physical checks and planar calibration. All pixels refer to the displayed frame."""

import cv2
import numpy as np


def paper_map(corners_px, size_mm):
    """Return 3x3 homography for on-plane points only, corners TL, TR, BR, BL."""
    corners = np.asarray(corners_px, np.float32)
    w, h = size_mm
    if (corners.shape != (4, 2) or not np.isfinite(corners).all()
            or not np.isfinite([w, h]).all() or min(w, h) <= 0
            or not cv2.isContourConvex(corners)
            or cv2.contourArea(corners, oriented=True) < 1):
        raise ValueError("Expected a nondegenerate clockwise paper rectangle and positive size")
    return cv2.getPerspectiveTransform(corners, np.float32([[0, 0], [w, 0], [w, h], [0, h]]))


def transform_points(xy, matrix):
    """[N,2] image pixels -> [N,2] millimetres on the plane, preserving missing rows."""
    xy = np.asarray(xy, dtype=float)
    homogeneous = np.column_stack([xy, np.ones(len(xy))]) @ np.asarray(matrix).T
    if np.any(np.abs(homogeneous[:, 2]) < 1e-10):
        raise ValueError("Point projects to infinity")
    return homogeneous[:, :2] / homogeneous[:, 2:]


def project(points_mm, intrinsic):
    """Pinhole camera model, [N,3] camera coordinates (mm) -> [N,2] pixels."""
    p = np.asarray(points_mm, float) @ np.asarray(intrinsic, float).T
    if np.any(p[:, 2] <= 0):
        raise ValueError("Expected points in front of the camera")
    return p[:, :2] / p[:, 2:]
