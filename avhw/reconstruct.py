"""Offline exploratory relative ink reconstruction from a fixed visible-shaft crop."""

import argparse
import csv
import os
import tempfile
from pathlib import Path
from time import perf_counter

import numpy as np

from .audio import features
from .common import environment, read_json, sha256, write_json
from .friction import band_levels, filter_motion, gate, lag_scan
from .shaft import relative_plane, runs, track_shaft


def summarize(times, states, points):
    """Count evidence intervals, not verified strokes or measured pen-down time."""
    draw = states > 0
    return {"segments": len(runs(draw)), "high_edges": int((states == 2).sum()),
            "weak_edges": int((states == 1).sum()),
            "duration_s": float(np.diff(times)[draw].sum()),
            "length_relative": float(np.linalg.norm(np.diff(points, axis=0)[draw], axis=1).sum())}


def tables(out, times, track, points, image_xy, cfg, raw, states):
    ids = np.zeros(len(states), dtype=int)
    with (out / "strokes.csv").open("w", encoding="utf-8", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["candidate", "first_frame", "last_frame", "start_s", "end_s",
                         "duration_s", "high_edges", "weak_edges", "length_relative"])
        for j, (lo, hi) in enumerate(runs(states > 0), 1):
            ids[lo:hi] = j
            s = summarize(times[lo:hi+1], states[lo:hi], points[lo:hi+1])
            writer.writerow([j, lo, hi, times[lo], times[hi], s["duration_s"],
                             s["high_edges"], s["weak_edges"], s["length_relative"]])
    top_left = cfg["visible_xywh"][:2]
    header = ("frame,video_s,shaft_x_px,shaft_y_px,dx_dy,width_px,fit_rms_px,"
              "extrapolated_x_px,extrapolated_y_px,u_relative,v_relative,"
              "audio_to_next,draw_to_next,candidate_to_next")
    values = np.column_stack([np.arange(len(times)), times, track[:, :2]+top_left,
                              track[:, 2:], image_xy+top_left, points, np.r_[raw, -1],
                              np.r_[states, -1], np.r_[ids, 0]])
    np.savetxt(out / "trajectory.csv", values, delimiter=",", comments="", header=header,
               fmt=["%d", "%.9f"]+["%.7f"]*9+["%d"]*3)


def reconstruct(folder, cfg, out, movie=False):
    start = perf_counter()
    env = environment(cfg["seed"])
    meta = read_json(folder / "manifest.json")
    if cfg["visible_xywh"] != meta["visible_xywh"]:
        raise ValueError("Wrong fixed shaft crop")
    with np.load(folder / "streams.npz") as arrays:
        times, pcm = arrays["video_s"], arrays["audio"]
    m = meta["media"]
    if m["frames"] != len(times) or m["samples"] != len(pcm) or np.any(np.diff(times) <= 0):
        raise ValueError("Inconsistent frame or audio table")
    track = track_shaft(folder, cfg, len(times))
    points, image_xy = relative_plane(times, track, cfg["visible_xywh"][1], cfg["plane"])
    valid = np.isfinite(points).all(axis=1)
    track_elapsed = perf_counter() - start
    spec = features(pcm, m["fs_hz"], m["first_audio_s"], meta["sync"], cfg)
    ta = spec["time_s"]
    levels = band_levels(spec, cfg["sound"])
    lag, scan = lag_scan(times, image_xy, ta, levels["high"], cfg["sound"])
    np.savetxt(out / "lag_scan.csv", scan, fmt=["%d", "%.9f"], header="audio_lag_ms,correlation",
               comments="", delimiter=",")
    np.savetxt(out / "audio.csv", np.column_stack([ta, levels["high"], levels["mid"], levels["broad"]]),
               header="audio_window_s,high_excess_db,mid_excess_db,broad_excess_db",
               fmt="%.9f", comments="", delimiter=",")
    half_scans = []
    for ids in np.array_split(np.arange(len(times)), 2):
        inside = (ta >= times[ids[0]]) & (ta <= times[ids[-1]])
        if valid[ids].sum() < 20 or inside.sum() < 20:
            half_scans.append(None)
            continue
        try:
            offset, scores = lag_scan(times[ids], image_xy[ids], ta[inside],
                                      levels["high"][inside], cfg["sound"])
            half_scans.append({"best_lag_ms": offset, "r": float(scores[:, 1].max())})
        except ValueError:
            half_scans.append(None)
    raw = gate(times, points, ta, levels, cfg["sound"], lag)
    states = filter_motion(times, points, raw, cfg["fusion"])
    unshifted = gate(times, points, ta, levels, cfg["sound"], 0)
    unshifted_filtered = filter_motion(times, points, unshifted, cfg["fusion"])
    continuous = np.where(valid[1:] & valid[:-1] & (np.diff(times) < 1.5*np.median(np.diff(times))), 2, -1)
    variants = {"continuous": continuous, "original_pts": unshifted_filtered,
                "aligned_audio": raw, "filtered": states}
    tables(out, times, track, points, image_xy, cfg, raw, states)
    np.savez_compressed(out / "controls.npz", video_s=times, relative_xy=points,
                        raw_original_pts=unshifted, **variants)
    results = {"recording_sha256": meta["source_sha256"], "environment": env,
               "algorithm_sha256": {name: sha256(Path(__file__).with_name(name))
                                    for name in ("shaft.py", "friction.py", "reconstruct.py", "ink_view.py")},
               "config": cfg, "units": "relative, uncalibrated", "frames": len(times),
               "observed": int(valid.sum()), "valid_frame_ranges_exclusive": runs(valid).tolist(),
               "edge_fit_rms_px_median": float(np.nanmedian(track[:, 4])),
               "lag_ms": lag, "correlation": float(scan[:, 1].max()),
               "zero_lag_correlation": float(scan[scan[:, 0] == 0, 1][0]),
               "half_scans": half_scans, "timing_calibrated": False, "gt_metrics": None,
               "controls": {key: summarize(times, s, points) for key, s in variants.items()},
               "tracking_s": track_elapsed, "before_plots_s": perf_counter()-start}
    from .ink_view import figures, replay
    figures(out, times, points, variants, scan, lag, folder, track, cfg)
    if movie:
        results["preview"] = replay(out, folder, meta, cfg, times, track, points, states, spec, pcm, lag)
    results["elapsed_s"] = perf_counter()-start
    write_json(out / "summary.json", results)
    return results


def main():
    cli = argparse.ArgumentParser(description=__doc__, prog="python -m avhw.reconstruct")
    cli.add_argument("processed", type=Path)
    cli.add_argument("--config", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--movie", action="store_true")
    args = cli.parse_args()
    os.environ.setdefault("MPLCONFIGDIR", str(Path("outputs/.mpl").resolve()))
    if args.out.exists():
        cli.error("Use a new --out directory")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(args.out.parent)) as temp:
        stage = Path(temp) / "result"
        stage.mkdir()
        results = reconstruct(args.processed, read_json(args.config), stage, args.movie)
        stage.rename(args.out)
    print(f"{results['observed']}/{results['frames']} frames, lag {results['lag_ms']} ms, "
          f"{results['controls']['filtered']['segments']} candidate spans, {results['elapsed_s']:.2f} s")


if __name__ == "__main__":
    main()
