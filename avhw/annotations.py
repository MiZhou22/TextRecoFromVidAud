"""Trusted-only tools for independent, silent annotation and offline evaluation."""

import os
from time import perf_counter

import cv2
import numpy as np

from .audio import db
from .common import environment, read_json, run_media, sha256, write_json
from .geometry import paper_map, transform_points
from .media import decode_audio, probe
from .metrics import contact_metrics, trajectory_metrics
from .plots import ORANGE, TEAL, plt, save, tr


HEADER = "frame,video_s,tip_x_px,tip_y_px,contact"


def write_labels(path, rows):
    """Atomic CSV snapshots. Unknown cells are written as nan."""
    temp = path.with_suffix(".csv.tmp")
    np.savetxt(temp, rows, fmt=["%d", "%.17g", "%.17g", "%.17g", "%.0f"],
               delimiter=",", header=HEADER, comments="")
    os.replace(temp, path)


def read_labels(path):
    with path.open(encoding="utf-8-sig") as source:
        if source.readline().strip() != HEADER:
            raise ValueError(f"Expected CSV header {HEADER}")
        rows = np.genfromtxt(source, delimiter=",", ndmin=2, invalid_raise=True)
    if (not len(rows) or rows.shape[1] != 5
            or not np.array_equal(rows[:, 0], np.arange(len(rows)))
            or not np.isfinite(rows[:, 1]).all() or np.any(np.diff(rows[:, 1]) <= 0)
            or np.isinf(rows).any()
            or np.any(np.isnan(rows[:, 2]) != np.isnan(rows[:, 3]))
            or not np.isin(rows[np.isfinite(rows[:, 4]), 4], [0, 1]).all()):
        raise ValueError("Invalid CSV. Keep all frames, paired x/y and 0/1/nan contact states")
    return rows


def initialize(source, out, frame):
    """Reference frame with pixel axes and an empty PTS-based annotation table."""
    start = perf_counter()
    times, meta = probe(source)
    if not 0 <= frame < len(times):
        raise ValueError("Requested frame out of bounds")
    raw = run_media(["ffmpeg", "-v", "error", "-i", source, "-map", "0:v:0",
                     "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1",
                     "-f", "image2pipe", "-c:v", "png", "pipe:1"])
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if image is None or list(image.shape[1::-1]) != meta["display_wh"]:
        raise ValueError("Reference frame orientation mismatch")
    fig, ax = plt.subplots(figsize=(14, 9))
    ax.imshow(image[:, :, ::-1])
    ax.set(xlabel="x / px", ylabel="y / px", title=f"Frame {frame}    /    {times[frame]:.3f} s")
    ax.grid(color="white", alpha=.4)
    save(fig, out / "reference.png")
    rows = np.column_stack([np.arange(len(times)), times, np.full((len(times), 3), np.nan)])
    write_labels(out / "labels.csv", rows)
    write_json(out / "plane.json", {"corners_px": None, "size_mm": None})
    # Separate timing aid for the operator matching taps. Never loaded by the label viewer.
    pcm = decode_audio(source, meta)
    fs = meta["fs_hz"]
    width = max(1, round(fs / 1000))
    blocks = pcm[:len(pcm)//width*width].reshape(-1, width)
    levels = db(np.mean(blocks**2, axis=1))
    audio_s = meta["first_audio_s"] + (np.arange(len(blocks))*width + (width-1)/2) / fs
    np.savetxt(out / "sync_envelope.csv", np.column_stack((audio_s, levels)),
               fmt=["%.9f", "%.4f"], delimiter=",", header="audio_s,rms_dbfs", comments="")
    result = {"source_sha256": sha256(source), "media": meta, "reference_frame": frame,
              "environment": environment(42), "elapsed_s": perf_counter() - start}
    write_json(out / "recording.json", result)
    return result


def annotate(source, folder, start):
    """Small local OpenCV viewer. Mouse sets position only. No sound or predictions."""
    path = folder / "labels.csv"
    record = read_json(folder / "recording.json")
    if sha256(source) != record["source_sha256"]:
        raise ValueError("Annotation folder belongs to another recording")
    rows = read_labels(path)
    if not 0 <= start < len(rows) or len(rows) != record["media"]["frames"]:
        raise ValueError("Check --start and annotation length")
    w, h = record["media"]["display_wh"]
    ratio = min(1., 1440 / w, 800 / h)
    size = (round(w * ratio), round(h * ratio))
    scale = np.array(size) / [w, h]
    window = "Silent annotation    |    Q saves and exits"
    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG)
    cv2.namedWindow(window, cv2.WINDOW_AUTOSIZE)
    i = start

    def mouse(event, x, y, flags, userdata):
        if event == cv2.EVENT_LBUTTONDOWN and 0 <= y < size[1]:
            rows[i, 2:4] = (np.array([x, y]) + .5) / scale - .5

    cv2.setMouseCallback(window, mouse)
    current = -1
    try:
        while cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) >= 1:
            if i != current:
                # Decode sequentially to avoid FPS-based random seeks on VFR input.
                if i < current:
                    capture.release()
                    capture = cv2.VideoCapture(str(source), cv2.CAP_FFMPEG)
                    current = -1
                for _ in range(i - current):
                    if not capture.grab():
                        raise ValueError("Unexpected end of video")
                ok, image = capture.retrieve()
                if not ok or list(image.shape[1::-1]) != [w, h]:
                    raise ValueError("Frame read or display orientation mismatch")
                base = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
                current = i
            view = cv2.copyMakeBorder(base, 0, 40, 0, 0, cv2.BORDER_CONSTANT)
            if np.isfinite(rows[i, 2]):
                pt = np.rint((rows[i, 2:4] + .5) * scale - .5).astype(int)
                cv2.drawMarker(view, tuple(pt), (0, 200, 255), cv2.MARKER_CROSS, 14, 1)
            status = (f"{i}/{len(rows)-1}  {rows[i,1]:.4f}s  contact={rows[i,4]:.0f}  "
                      "click:xy  C:clear xy  1:down  0:up  ?:unknown  A/D:prev/next  S:save")
            cv2.putText(view, status, (5, size[1] + 26), cv2.FONT_HERSHEY_SIMPLEX, .47,
                        (255, 255, 255), 1, cv2.LINE_AA)
            cv2.imshow(window, view)
            key = cv2.waitKey(30) & 255
            if key in (ord("q"), 27):
                break
            if key in (ord("0"), ord("1"), ord("?")):
                rows[i, 4] = np.nan if key == ord("?") else key - ord("0")
            elif key == ord("c"):
                rows[i, 2:4] = np.nan
            elif key in (ord("a"), ord("d")):
                i = min(len(rows)-1, max(0, i + (1 if key == ord("d") else -1)))
            elif key == ord("s"):
                write_labels(path, rows)
    finally:
        capture.release()
        cv2.destroyAllWindows()
        write_labels(path, rows)


def evaluate(truth_path, pred_path, plane_path, tolerance_ms, out):
    start = perf_counter()
    truth, pred = read_labels(truth_path), read_labels(pred_path)
    if truth.shape != pred.shape or not np.allclose(truth[:, 1], pred[:, 1], rtol=0, atol=1e-6):
        raise ValueError("Predictions must use the same frame indices and PTS as truth")
    times = truth[:, 1]
    xy = [array[:, 2:4].copy() for array in (truth, pred)]
    unit = "px"
    if plane_path:
        plane = read_json(plane_path)
        if not plane.get("corners_px") or not plane.get("size_mm"):
            raise ValueError("Supply corners_px and size_mm in the plane calibration file")
        matrix = paper_map(plane["corners_px"], plane["size_mm"])
        for points in xy:
            points[truth[:, 4] != 1] = np.nan
        xy = [transform_points(points, matrix) for points in xy]
        unit = "mm"
    scores = {"environment": environment(42), "unit": unit, "tolerance_ms": tolerance_ms,
              "truth_sha256": sha256(truth_path), "prediction_sha256": sha256(pred_path),
              "plane": plane if plane_path else None, "trajectory": trajectory_metrics(times, *xy),
              "contact": contact_metrics(times, truth[:, 4], pred[:, 4], tolerance_ms / 1000)}
    fig, (ax, states) = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw={"width_ratios": [1, 1.8]})
    for points, contact, name, color in zip(xy, (truth[:, 4], pred[:, 4]),
                                            (tr("真值", "Truth"), tr("预测", "Prediction")), (TEAL, ORANGE)):
        ax.plot(*points.T, ".-", ms=3, lw=1, label=name, color=color, alpha=.8)
        states.step(times, contact, where="post", label=name, lw=1.4, color=color, alpha=.75)
    ax.invert_yaxis()
    ax.set_aspect("equal", adjustable="datalim")
    ax.set(xlabel=f"x / {unit}", ylabel=f"y / {unit}", title=tr("坐标比较", "Coordinates"))
    states.set(xlabel="s", yticks=[0, 1], ylim=(-.15, 1.35), title=tr("接触状态", "Contact"))
    states.legend(ncol=2, frameon=False, loc="upper right")
    fig.tight_layout()
    save(fig, out / "comparison.png")
    scores["elapsed_s"] = perf_counter() - start
    write_json(out / "metrics.json", scores)
    return scores
