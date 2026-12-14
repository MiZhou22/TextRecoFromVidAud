"""Diagnostics read only the masked streams and the public manifest."""

from time import perf_counter

import numpy as np

from .audio import features, on_frames
from .common import environment, read_json, write_json
from .media import sync_model
from .plots import timeline, track_plot
from .review_video import render
from .vision import visible_track


def noise_reference(f, interval, window_s):
    """Median over fully contained windows in an independently known quiet interval."""
    if interval is None:
        return None
    start, stop = interval
    inside = (f["time_s"] >= start + window_s/2) & (f["time_s"] <= stop - window_s/2)
    if not inside.any():
        raise ValueError("quiet_interval_s contains no complete STFT window")
    return {"window_count": int(inside.sum()),
            "median_rms_dbfs": float(np.median(f["rms_dbfs"][inside])),
            "median_band_dbfs": float(np.median(f["band_dbfs"][inside]))}


def analyze(folder, cfg, out, movie=False):
    start = perf_counter()
    env = environment(cfg["seed"])
    manifest = read_json(folder / "manifest.json")
    if (cfg["visible_xywh"] != manifest["visible_xywh"]
            or sync_model(cfg["sync_pairs_s"]) != manifest["sync"]):
        raise ValueError("Crop or sync settings changed, repeat prepare first")
    meta = manifest["media"]
    with np.load(folder / "streams.npz") as streams:
        times, pcm = streams["video_s"], streams["audio"]
    if len(times) != meta["frames"] or len(pcm) != meta["samples"]:
        raise ValueError("Stream lengths disagree with manifest")
    f = features(pcm, meta["fs_hz"], meta["first_audio_s"], manifest["sync"], cfg)
    noise = noise_reference(f, cfg.get("quiet_interval_s"),
                            cfg["window_ms"] * manifest["sync"]["scale"] / 1000)
    np.savez_compressed(out / "features.npz", **f)
    track, snapshots = visible_track(folder, cfg, len(times))
    rms = on_frames(f["time_s"], f["rms_dbfs"], times)
    band = on_frames(f["time_s"], f["band_dbfs"], times)
    np.savetxt(out / "frames.csv", np.column_stack((np.arange(len(times)), times, track, rms, band)),
               fmt=["%d", "%.9f", "%.2f", "%.2f", "%.6f", "%.5f", "%.5f"], delimiter=",",
               header="frame,video_s,barrel_x_px,barrel_y_px,ncc,rms_dbfs,band_dbfs", comments="")
    timeline(out / "timeline.png", times, pcm, manifest, f, track, cfg)
    track_plot(out / "barrel.png", times, track, snapshots, cfg)
    if movie:
        render(folder, out / "review.mp4", times, pcm, manifest, f, track, cfg["preview_fps"])
    valid = np.isfinite(track[:, 0])
    stats = {
        "source_sha256": manifest["source_sha256"], "config": cfg,
        "environment": env, "audio_windows": len(f["time_s"]),
        "window_centres_s": f["time_s"][[0, -1]].tolist(),
        "frames": len(times), "frames_with_audio_features": int(np.isfinite(rms).sum()),
        "missing_audio_frames": np.flatnonzero(~np.isfinite(rms)).tolist(),
        "template_accepted": int(valid.sum()), "accepted_fraction": float(valid.mean()),
        "frames_with_both": int((valid & np.isfinite(rms)).sum()),
        "rms_dbfs_p10_p50_p90": np.percentile(f["rms_dbfs"], [10, 50, 90]).tolist(),
        "band_dbfs_p10_p50_p90": np.percentile(f["band_dbfs"], [10, 50, 90]).tolist(),
        "peak_band_time_s": float(f["time_s"][np.argmax(f["band_dbfs"])]),
        "quiet_reference": noise, "tip_metrics": None, "contact_metrics": None,
        "rendered_preview": movie, "elapsed_s": perf_counter() - start,
    }
    write_json(out / "summary.json", stats)
    return stats
