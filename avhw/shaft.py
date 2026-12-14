"""Side-view pen model. Pixel coordinates are local to the fixed crop unless specified."""

import numpy as np
import cv2
from scipy.ndimage import median_filter

from .media import read_frames


def runs(valid):
    """Half-open [start, stop) intervals, without bridging a single missing frame."""
    return np.flatnonzero(np.diff(np.r_[False, valid, False])).reshape(-1, 2)


def edge_profiles(gray, cfg):
    """Subpixel outer dark-to-light boundaries, [H] each. Missing rows give NaN."""
    lo, hi = cfg["search_x_px"]
    if not 0 <= lo < hi <= gray.shape[1]:
        raise ValueError("Invalid shaft search columns")
    smoothed = cv2.GaussianBlur(gray.astype(np.float32), (3, 5), .7)[:, lo:hi]
    rows = np.arange(len(smoothed))

    def crossings(profile, threshold):
        j = (profile < threshold).argmax(axis=1)
        inner = profile[rows, j]
        outer = profile[rows, np.maximum(j-1, 0)]
        return np.where(j > 0, j - (threshold-inner) / np.maximum(outer-inner, 1e-6), np.nan)

    left = lo + crossings(smoothed, cfg["left_gray"])
    right = hi-1 - crossings(smoothed[:, ::-1], cfg["right_gray"])
    return left, right


def fit_edge(values, bounds, tol):
    """Fit x = intercept + slope * (y - y_ref) with outlier rejection."""
    start, stop = bounds
    y = np.arange(start, stop)
    x = values[start:stop]
    good = np.isfinite(x)
    y_ref = y.mean()
    for _ in range(3):
        if good.sum() < .78 * len(x):
            return None
        u, v = y[good] - y_ref, x[good]
        centered = u - u.mean()
        slope = (centered @ v) / (centered @ centered)
        intercept = v.mean() - slope * u.mean()
        err = x - (intercept + slope * (y - y_ref))
        rms = np.sqrt(np.mean(err[good]**2))
        good = np.isfinite(x) & (np.abs(err - np.nanmedian(err)) < max(1.5, 2.5*tol))
    if rms > tol:
        return None
    return np.array([slope, intercept - y_ref * slope, rms])


def observe(gray, cfg):
    """Measure x(y) axis, clip end and shaft width. Returns None on inconsistent edges."""
    left, right = edge_profiles(gray, cfg)
    limit = cfg["max_fit_rms_px"]
    l = fit_edge(left, cfg["body_y_px"], limit)
    r = fit_edge(right, cfg["body_y_px"], limit)
    clip = fit_edge(right, cfg["clip_y_px"], limit)
    if any(edge is None for edge in (l, r, clip)):
        return None
    k, b = (r[:2] + l[:2]) / 2
    if max(abs(k), abs(clip[0])) > cfg["max_abs_slope"] or abs(k-clip[0]) > .06:
        return None
    y = np.arange(*cfg["shoulder_y_px"])
    # The visible clip projects several pixels past the lower barrel's right edge.
    # Locate its rounded lower end from the step relative to its fitted straight side.
    gap = clip[0]*y + clip[1] - median_filter(right[y], 3)
    threshold = cfg["recess_px"]
    ix = np.flatnonzero((gap[:-1] < threshold) & (gap[1:] >= threshold))
    if not len(ix):
        return None
    j = ix[0]
    if j < 5 or j > len(y)-7 or np.nanmedian(gap[j+1:j+7]) < threshold:
        return None
    clip_y = y[j] + (threshold-gap[j]) / (gap[j+1]-gap[j])
    clip_x = clip[1] + clip[0] * clip_y - threshold
    # Orthogonal projection of the landmark onto the shaft centre line.
    axis_y = (clip_y + k * (clip_x - b)) / (1 + k*k)
    axis_x = b + k*axis_y
    width = ((r[0]-l[0])*axis_y + (r[1]-l[1])) / np.hypot(1, k)
    wmin, wmax = cfg["width_range_px"]
    if not (wmin <= width <= wmax and clip_x > axis_x):
        return None
    return [axis_x, axis_y, k, width, max(l[2], r[2], clip[2])]


def track_shaft(folder, cfg, count):
    """[T,5] axis x, y, dx/dy, normal width, largest line-fit RMS. NaN if unavailable."""
    track = np.full((count, 5), np.nan)
    seen = 0
    for i, frame in enumerate(read_frames(folder / "visible.mkv")):
        if i >= count or list(frame.shape[::-1]) != cfg["visible_xywh"][2:]:
            raise ValueError("Processed video dimensions or count disagree with configuration")
        seen += 1
        measurement = observe(frame, cfg["shaft"])
        if measurement is not None:
            track[i] = measurement
    if seen != count:
        raise ValueError("Missing frames in processed video")
    return track


def relative_plane(times, observations, crop_top, cfg):
    """Return [T,2] projected tip on a relative plane and [T,2] in crop pixels.

    A local, uncalibrated affine proxy for position along the viewing direction
    combines landmark height and scale. A point farther down the shaft is then
    obtained by line extrapolation. These units are not physical millimetres.
    """
    x, y, slope, width = observations[:, :4].T
    valid = np.isfinite(observations).all(axis=1)
    if valid.sum() < 2:
        raise ValueError("Insufficient usable pen edges. Check the fixed search bands.")
    depth = (cfg["depth_gain"] * (np.nanmedian(y)-y)
             + cfg["width_gain"] * (width-np.nanmedian(width)))
    row = cfg["nominal_tip_row_px"] - crop_top + depth * cfg["depth_row_gain"]
    lateral = x + slope * (row-y)
    vertical = lateral - np.nanmedian(lateral) - cfg["vertical_shear"]*depth
    horizontal = depth - cfg["horizontal_shear"]*vertical
    points = np.stack([horizontal, vertical, lateral, row], axis=1)
    # Tiny symmetric kernel on PTS, separate for each contiguous track.
    sigma = cfg["smooth_ms"] / 1000
    if sigma > 0:
        for lo, hi in runs(valid):
            src = points[lo:hi].copy()
            for i in range(lo, hi):
                start, end = np.searchsorted(times, [times[i]-4*sigma, times[i]+4*sigma])
                start, end = max(start, lo), min(end, hi)
                weights = np.exp(-.5*((times[start:end]-times[i])/sigma)**2)
                points[i] = np.average(src[start-lo:end-lo], axis=0, weights=weights)
    return points[:, :2], points[:, 2:]
