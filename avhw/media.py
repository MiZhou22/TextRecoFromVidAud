"""Trusted ingest boundary. The analysis stage never needs the source recording."""

import json
from fractions import Fraction
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from .common import environment, run_media, sha256, write_json


def sync_model(pairs):
    """[N,2] physical fiducials [audio PTS, video PTS], seconds. tv = a*ta + b."""
    if not pairs:
        return {"scale": 1., "offset_s": 0., "max_residual_s": None, "anchors": 0}
    xy = np.array(pairs, dtype=float)
    if (xy.ndim != 2 or xy.shape[1] != 2 or not np.isfinite(xy).all()
            or (np.diff(xy, axis=0) <= 0).any()):
        raise ValueError("Sync anchors must be increasing finite [audio_s, video_s] pairs")
    if len(xy) == 1:
        a, b = 1., xy[0, 1] - xy[0, 0]
    else:
        a, b = np.polyfit(xy[:, 0], xy[:, 1], 1)
    residual = np.abs(a * xy[:, 0] + b - xy[:, 1])
    return {"scale": float(a), "offset_s": float(b),
            "max_residual_s": float(residual.max()), "anchors": len(xy)}


def checked_box(box, size):
    """Validate integer [left, top, width, height] in display pixels."""
    if not isinstance(box, list) or len(box) != 4 or not all(type(v) is int for v in box):
        raise ValueError("Set a fixed visible_xywh crop in display pixels")
    x, y, w, h = box
    if min(x, y) < 0 or min(w, h) < 2 or x + w > size[0] or y + h > size[1]:
        raise ValueError(f"Invalid rectangle {box} for frame {size}")
    return box


def check_clocks(video_s, audio_pts_s, counts, fs, tick_s):
    """Reject discontinuous PCM rather than packing missing samples into a false clock."""
    if (len(video_s) < 2 or not np.isfinite(video_s).all()
            or np.any(np.diff(video_s) <= 0)):
        raise ValueError("Need at least two strictly increasing video presentation timestamps")
    if (len(audio_pts_s) == 0 or not np.isfinite(audio_pts_s).all()
            or np.any(np.diff(audio_pts_s) <= 0) or np.any(counts <= 0)):
        raise ValueError("Invalid audio timestamps or sample counts")
    expected = audio_pts_s[0] + np.r_[0, np.cumsum(counts[:-1])] / fs
    err = float(np.max(np.abs(audio_pts_s - expected)))
    if err > max(tick_s, 1 / fs) + 1e-8:
        raise ValueError(f"Discontinuous audio clock (max error {err:.6f} s). Inspect raw file.")
    return err


def probe(source):
    """Decode frame PTS in presentation order, including non-zero starts and VFR."""
    entries = ("stream=index,codec_type,codec_name,width,height,time_base,start_pts,"
               "duration_ts,sample_rate,channels:stream_side_data=rotation:"
               "frame=stream_index,pts,best_effort_timestamp,nb_samples,duration")
    info = json.loads(run_media(["ffprobe", "-v", "error", "-threads", "6",
                                 "-show_entries", entries, "-of", "json", source]))
    tracks = {}
    for s in info.get("streams", []):
        tracks.setdefault(s["codec_type"], s)
    if not {"audio", "video"} <= tracks.keys():
        raise ValueError("Expected a recording containing both video and audio")
    v, a = tracks["video"], tracks["audio"]
    frames = info["frames"]
    vf, af = ([f for f in frames if f["stream_index"] == s["index"]] for s in (v, a))
    vt, at = float(Fraction(v["time_base"])), float(Fraction(a["time_base"]))
    video_s = np.array([f.get("pts", f.get("best_effort_timestamp", np.nan))
                        for f in vf], dtype=float) * vt
    audio_s = np.array([f.get("pts", np.nan) for f in af], dtype=float) * at
    counts = np.array([f["nb_samples"] for f in af], dtype=int)
    fs = int(a["sample_rate"])
    err = check_clocks(video_s, audio_s, counts, fs, at)
    dt = np.diff(video_s)
    last_duration = vf[-1].get("duration", 0) * vt or float(np.median(dt))
    rotation = sum(d.get("rotation", 0) for d in v.get("side_data_list", []))
    if rotation % 90:
        raise ValueError("Only right-angle display rotation is supported")
    size = [v["width"], v["height"]]
    if rotation % 180:
        size.reverse()
    meta = {
        "video_codec": v["codec_name"], "display_wh": size, "rotation_deg": rotation,
        "frames": len(vf), "first_video_s": video_s[0],
        "last_video_s": video_s[-1], "video_stop_s": video_s[-1] + last_duration,
        "dt_ms_min_median_max": (1000 * np.percentile(dt, [0, 50, 100])).tolist(),
        "long_intervals": int(np.sum(dt > 1.5 * np.median(dt))),
        "audio_codec": a["codec_name"], "channels": a["channels"], "fs_hz": fs,
        "first_audio_s": audio_s[0], "audio_clock_max_error_s": err,
        "decoded_samples": int(counts.sum()), "trim_end_samples": 0,
    }
    # AAC may decode one padded final frame beyond the container's declared end.
    if "duration_ts" in a:
        stop = (a.get("start_pts", audio_s[0] / at) + a["duration_ts"]) * at
        extra = int(counts.sum()) - round((stop - audio_s[0]) * fs)
        if 0 < extra <= counts[-1]:
            meta["trim_end_samples"] = extra
    return video_s, meta


def decode_audio(source, meta):
    """[samples, channels] float PCM -> [samples] arithmetic mean, original sample rate."""
    raw = run_media(["ffmpeg", "-v", "error", "-xerror", "-i", source, "-map", "0:a:0",
                     "-vn", "-f", "f32le", "-c:a", "pcm_f32le", "pipe:1"])
    samples = np.frombuffer(raw, "<f4").reshape(-1, meta["channels"])
    if len(samples) != meta["decoded_samples"] or not np.isfinite(samples).all():
        raise ValueError("Decoded audio disagrees with frame metadata")
    samples = samples[:len(samples) - meta["trim_end_samples"]]
    mono = samples.mean(axis=1)
    meta.update({"samples": len(mono), "audio_stop_s": meta["first_audio_s"] + len(mono) / meta["fs_hz"],
                 "channel_rms": np.sqrt(np.mean(samples.astype(float)**2, axis=0)).tolist(),
                 "mono_peak": float(np.max(np.abs(mono))), "mono_rms": float(np.sqrt(np.mean(mono**2))),
                 "fraction_abs_ge_1": float(np.mean(np.abs(samples) >= 1))})
    return mono


def crop_video(source, destination, box):
    """Lossless grayscale display crop, no sound or inherited metadata. Index by video_s."""
    x, y, w, h = box
    run_media(["ffmpeg", "-v", "error", "-xerror", "-threads", "6", "-i", source,
               "-map", "0:v:0", "-an", "-map_metadata", "-1", "-map_chapters", "-1",
               "-vf", f"format=gray,crop={w}:{h}:{x}:{y}", "-fps_mode", "passthrough",
               "-c:v", "ffv1", "-threads", "4", "-n", destination])


def read_frames(path):
    """Yield [height,width] uint8 frames. Decoding order must match the original PTS table."""
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    if not capture.isOpened():
        raise ValueError(f"Cannot decode {path}")
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            yield cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    finally:
        capture.release()


def prepare(source, cfg, out):
    start = perf_counter()
    source = Path(source).resolve(strict=True)
    env = environment(cfg["seed"])
    video_s, meta = probe(source)
    box = checked_box(cfg["visible_xywh"], meta["display_wh"])
    if box[2:] == meta["display_wh"]:
        raise ValueError("Review and restrict the visible region before export")
    sync = sync_model(cfg["sync_pairs_s"])
    mono = decode_audio(source, meta)
    crop_video(source, out / "visible.mkv", box)
    np.savez(out / "streams.npz", video_s=video_s, audio=mono)
    public = {"visible_xywh": box, "sync": sync, "media": meta,
              "source_sha256": sha256(source), "environment": env,
              "elapsed_s": perf_counter() - start}
    write_json(out / "manifest.json", public)
    return public
