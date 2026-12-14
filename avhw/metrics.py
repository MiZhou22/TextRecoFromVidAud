"""Evaluation on a common timestamp grid. NaN means unknown, not a negative example."""

import numpy as np
from scipy.ndimage import distance_transform_edt


def ratio(p, q):
    return float(p / q) if q else None


def validate_grid(t, gt, pred):
    if (t.ndim != 1 or len(t) == 0 or np.any(np.diff(t) <= 0) or not np.isfinite(t).all()
            or gt.shape != pred.shape or len(gt) != len(t)
            or np.isinf(gt).any() or np.isinf(pred).any()):
        raise ValueError("Expected equal shapes on an increasing finite time grid")


def trajectory_metrics(time_s, truth, estimate):
    """[T,2] in matching units (px or mm), Euclidean position and vector velocity errors."""
    t, gt, pred = (np.asarray(x, float) for x in (time_s, truth, estimate))
    validate_grid(t, gt, pred)
    if gt.ndim != 2 or gt.shape[1] != 2:
        raise ValueError("Expected [T,2] coordinates")
    labeled = np.isfinite(gt).all(axis=1)
    ok = labeled & np.isfinite(pred).all(axis=1)
    result = {"labeled": int(labeled.sum()), "scored": int(ok.sum()),
              "coverage": ratio(ok.sum(), labeled.sum()), "position_rmse": None,
              "velocity_rmse": None, "direction_mae_deg": None, "normalized_rmse": None}
    if not ok.any():
        return result
    error = np.linalg.norm(pred[ok] - gt[ok], axis=1)
    result["position_rmse"] = float(np.sqrt(np.mean(error**2)))
    result["normalized_rmse"] = ratio(result["position_rmse"], np.linalg.norm(np.ptp(gt[labeled], 0)))
    consecutive = ok[:-1] & ok[1:]
    if consecutive.any():
        a, b = [(np.diff(x, axis=0) / np.diff(t)[:, None])[consecutive] for x in (gt, pred)]
        result["velocity_rmse"] = float(np.sqrt(np.mean(np.sum((a-b)**2, axis=1))))
        norm = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)
        moving = norm > 1e-12
        if moving.any():
            cos = np.sum(a[moving] * b[moving], axis=1) / norm[moving]
            result["direction_mae_deg"] = float(np.degrees(np.arccos(np.clip(cos, -1, 1))).mean())
    return result


def transitions(t, gt, pred, state, tolerance_s):
    """One-to-one chronological matching within fully observed contiguous runs."""
    good = np.isfinite(gt) & np.isfinite(pred)
    edges = np.flatnonzero(np.diff(np.r_[False, good, False]))
    errors = []
    actual = detected = 0
    for lo, hi in edges.reshape(-1, 2):
        a, b = [t[lo+1:hi][np.diff(x[lo:hi]) == state] for x in (gt, pred)]
        actual += len(a)
        detected += len(b)
        i = j = 0
        while i < len(a) and j < len(b):
            dt = b[j] - a[i]
            if abs(dt) <= tolerance_s + 1e-10:
                errors.append(abs(dt))
                i += 1
                j += 1
            elif dt < 0:
                j += 1
            else:
                i += 1
    return {"matched": len(errors), "missed": actual - len(errors),
            "extra": detected - len(errors), "mae_ms": ratio(sum(errors)*1000, len(errors))}


def contact_metrics(time_s, truth, estimate, tolerance_s=.05):
    """[T] states in {0,1,NaN}. Unknown spans cannot be used to determine stroke count."""
    t, gt, pred = (np.asarray(x, float) for x in (time_s, truth, estimate))
    validate_grid(t, gt, pred)
    if (gt.ndim != 1 or not np.isfinite(tolerance_s) or tolerance_s < 0
            or any(not np.isin(x[~np.isnan(x)], [0, 1]).all() for x in (gt, pred))):
        raise ValueError("Expected 0, 1 or NaN and a non-negative tolerance")
    labeled = np.isfinite(gt)
    ok = labeled & np.isfinite(pred)
    a, b = gt[ok] == 1, pred[ok] == 1
    tp, fp, fn = int(sum(a & b)), int(sum(~a & b)), int(sum(a & ~b))
    result = {"labeled": int(labeled.sum()), "scored": int(ok.sum()),
              "coverage": ratio(ok.sum(), labeled.sum()), "tp": tp, "fp": fp, "fn": fn,
              "accuracy": ratio((a == b).sum(), len(a)), "precision": ratio(tp, tp + fp),
              "recall": ratio(tp, tp + fn), "f1": ratio(2*tp, 2*tp + fp + fn),
              "onset": transitions(t, gt, pred, 1, tolerance_s),
              "offset": transitions(t, gt, pred, -1, tolerance_s),
              "stroke_count_error": None, "bridged_gaps": None}
    if ok.all():
        edges_a, edges_b = [np.flatnonzero(np.diff(np.r_[False, x, False])) for x in (a, b)]
        result["stroke_count_error"] = int((len(edges_b) - len(edges_a)) // 2)
        # Require continuous predicted ink across both endpoints of an internal true gap.
        result["bridged_gaps"] = sum(int(b[end-1:start+1].all())
                                     for end, start in zip(edges_a[1::2], edges_a[2::2]))
    return result


def ink_metrics(truth, estimate):
    """Matching 2D binary rasters. Mean of two directional Chamfer distances in pixels."""
    a, b = np.asarray(truth, bool), np.asarray(estimate, bool)
    if a.shape != b.shape or a.ndim != 2:
        raise ValueError("Expected equal [height,width] ink masks")
    intersection = (a & b).sum()
    chamfer = None
    if a.any() and b.any():
        chamfer = float((distance_transform_edt(~a)[b].mean() + distance_transform_edt(~b)[a].mean()) / 2)
    return {"iou": ratio(intersection, (a | b).sum()), "f1": ratio(2*intersection, a.sum()+b.sum()),
            "chamfer_px": chamfer}
