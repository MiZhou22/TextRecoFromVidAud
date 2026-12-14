"""Exploratory activity cues. Audio activity is not a calibrated pen-down label."""

import numpy as np
from scipy.ndimage import maximum_filter1d

from .audio import db
from .shaft import runs


def band_levels(spec, cfg):
    """Band levels in dBFS and excess over per-recording medians. Each field is [M]."""
    hz = spec["freq_hz"]
    result = {}
    for key in ("high", "mid", "broad"):
        low, high = cfg[key + "_hz"]
        if not 0 <= low < high <= hz[-1]:
            raise ValueError("Selected audio band outside the recorded spectrum")
        bins = (hz >= low) & (hz < high)
        if not bins.any():
            raise ValueError("Audio band contains no frequency bin")
        level = db(np.sum(10**(spec["stft_db"][:, bins]/10), axis=1))
        result[key] = level - np.median(level)
    return result


def lag_scan(times, image_xy, audio_times, high_db, cfg):
    """Positive lag means compare motion at t with sound at t+lag.

    Use clipped absolute lateral speed, shared interior time support and the same
    signal for all offsets. This is an exploratory association, not hardware calibration.
    """
    speed = np.abs(np.diff(image_xy[:, 0]) / np.diff(times))
    mid = (times[1:] + times[:-1])/2
    limit = cfg["lag_limit_ms"]
    offsets = np.arange(-limit, limit+1, cfg["lag_step_ms"])
    good = (np.isfinite(speed) & (mid >= audio_times[0]+limit/1000)
            & (mid <= audio_times[-1]-limit/1000))
    if good.sum() < 10:
        raise ValueError("Too few paired samples for a lag scan")
    x = np.minimum(speed[good], np.percentile(speed[good], 95))
    y = np.clip(high_db, 0, 12)
    scores = []
    for lag in offsets:
        signal = np.interp(mid[good] + lag/1000, audio_times, y)
        if x.std() < 1e-8 or signal.std() < 1e-8:
            scores.append(0.)
        else:
            scores.append(float(np.corrcoef(x, signal)[0, 1]))
    winner = int(np.argmax(scores)) if max(scores) > 0 else int(np.argmin(np.abs(offsets)))
    return int(offsets[winner]), np.column_stack([offsets, scores])


def gate(times, points, audio_times, levels, cfg, lag_ms):
    """Classify each adjacent frame interval. -1 unavailable, 0 omitted, 1 weak, 2 high.

    Strong high-frequency pulses support short spans. Middle-band-only cues are
    separately exportable. Broadband transients are vetoed close to their peak.
    """
    dt = float(np.median(np.diff(audio_times)))
    if not np.isfinite(dt) or dt <= 0:
        raise ValueError("Invalid audio time grid")

    def pad(active, ms):
        radius = int(np.floor(ms / (dt*1000)+.5+1e-6))
        return maximum_filter1d(active.astype(np.uint8), 2*radius+1, mode="constant").astype(bool)

    broad = pad(levels["broad"] >= cfg["broad_excess_db"], cfg["broad_guard_ms"])
    strong = (levels["high"] >= cfg["min_high_excess_db"]) & ~broad
    weak = (levels["mid"] >= cfg["min_mid_excess_db"]) & ~broad
    strong = pad(strong, cfg["peak_pad_ms"]) & ~broad
    weak = pad(weak, cfg["weak_pad_ms"]) & ~broad
    mid = (times[1:] + times[:-1])/2 + lag_ms/1000
    idx = np.searchsorted((audio_times[:-1]+audio_times[1:])/2, mid)
    state = np.where(strong[idx], 2, weak[idx].astype(np.int8))
    ok = np.isfinite(points).all(axis=1)
    supported = (mid >= audio_times[0]) & (mid <= audio_times[-1])
    state[~(ok[:-1] & ok[1:] & supported) | (np.diff(times) > 1.5*np.median(np.diff(times)))] = -1
    return state


def filter_motion(times, points, evidence, cfg):
    """Drop suspect depth jumps and isolated weak intervals. Never add an observation."""
    result = evidence.copy()
    velocity = np.abs(np.diff(points[:, 0]) / np.diff(times))
    result[(velocity > cfg["max_longitudinal_speed"]) & (result > 0)] = 0
    result[(velocity > cfg["max_weak_speed"]) & (result == 1)] = 0
    mid = (times[:-1] + times[1:]) / 2
    for lo, hi in runs(result >= 0):
        anchors = mid[lo:hi][result[lo:hi] == 2]
        for i in lo + np.flatnonzero(result[lo:hi] == 1):
            if not len(anchors) or np.min(np.abs(anchors-mid[i])) > cfg["weak_near_high_ms"]/1000:
                result[i] = 0
    for start, stop in runs(result > 0):
        if times[stop]-times[start] < cfg["min_span_ms"]/1000:
            result[start:stop] = 0
    return result
