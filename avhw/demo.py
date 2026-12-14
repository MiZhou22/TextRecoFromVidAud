"""Synthetic software check only. Contact generates an artificial tone by construction."""

from time import perf_counter

import cv2
import numpy as np

from .annotations import write_labels
from .audio import features, on_frames
from .common import environment, write_json
from .metrics import contact_metrics, ink_metrics, trajectory_metrics
from .plots import NAVY, ORANGE, TEAL, plt, save, tr


def raster(points, down, shape=(120, 210), thickness=3):
    """Polyline raster in pixels. Disjoint runs, missing coordinates and single dots are valid."""
    canvas = np.zeros(shape, np.uint8)
    previous = None
    for xy, state in zip(points, down):
        if state != 1 or not np.isfinite(xy).all():
            previous = None
            continue
        pt = tuple(np.rint(xy).astype(int))
        cv2.line(canvas, pt if previous is None else previous, pt, 1, thickness)
        previous = pt
    return canvas.astype(bool)


def states(t):
    down = (((t >= .2) & (t < .8)) | ((t >= 1.1) & (t < 1.9)) |
            ((t >= 2.2) & (t < 2.8)))
    quiet = (t >= 1.1) & (t < 1.3)
    return down, quiet


def demo(out, seed=42):
    start = perf_counter()
    env = environment(seed)
    rng = np.random.default_rng(seed)
    t = np.arange(3, 178) / 60
    true, quiet = states(t)
    knots = [.2, .8, 1.1, 1.3, 1.9, 2.2, 2.8]
    points = np.column_stack([np.interp(t, knots, values) for values in
                              ([20, 56, 91, 91, 121, 150, 184], [96, 20, 20, 20, 96, 96, 20])])
    estimate = points + rng.normal(0, .45, size=points.shape)
    fs = 24000
    sample_s = np.arange(3*fs) / fs
    contact, silent = states(sample_s)
    tone = .08 * np.sin(2*np.pi*2500*sample_s)
    pcm = tone * (contact & ~silent) + rng.normal(0, .001, len(tone))
    cfg = {"band_hz": [1000, 8000], "window_ms": 25, "hop_ms": 10, "mel_bins": 32}
    f = features(pcm, fs, 0., {"scale": 1., "offset_s": 0.}, cfg)
    threshold = -35.
    gate = on_frames(f["time_s"], f["band_dbfs"], t) > threshold
    delayed = np.r_[np.zeros(12, bool), gate[:-12]]
    base = np.column_stack([np.arange(len(t)), t])
    write_labels(out / "truth.csv", np.column_stack([base, points, true]))
    write_labels(out / "prediction.csv", np.column_stack([base, estimate, gate]))
    truth = raster(points, true)
    fig = plt.figure(figsize=(11.5, 5.4))
    grid = fig.add_gridspec(2, 4, hspace=.5, height_ratios=[1.3, 1], top=.81)
    fig.text(.125, .94, tr("软件自检   /   已知轨迹与人工声音", "Software check   /   Known path and synthetic tones"),
             fontsize=17, weight="bold", color=NAVY)
    fig.text(.125, .865, tr("仿真中只在接触并移动时发声。阴影标记静止接触段，声音门控会漏掉它。",
                             "Sound only during moving contact. The gate misses silent contact (shaded)."))
    results = {"data": "synthetic_only", "environment": env, "audio_config": cfg,
               "audio_fs_hz": fs, "video_fps": 60, "tone_hz": 2500, "threshold_dbfs": threshold,
               "trajectory_px": trajectory_metrics(t, points, estimate), "cases": {}}
    names = [tr("真值", "Truth"), tr("连续连线", "Continuous"), tr("声音门控", "Tone gate"),
             tr("延迟 200 ms", "200 ms late")]
    for i, (key, mask) in enumerate([("truth", true), ("continuous", np.ones(len(t), bool)),
                                      ("gated", gate), ("delayed_200ms", delayed)]):
        image = truth if i == 0 else raster(estimate, mask)
        ax = fig.add_subplot(grid[0, i])
        ax.imshow(image, cmap="Blues", vmin=0, vmax=1)
        ax.set_title(names[i], fontsize=11)
        ax.axis("off")
        if i:
            results["cases"][key] = {"contact": contact_metrics(t, true, mask),
                                     "ink": ink_metrics(truth, image)}
    ax = fig.add_subplot(grid[1, :])
    ax.axvspan(1.1, 1.3, color="#fbe4ab")
    for j, (mask, color) in enumerate([(true, NAVY), (gate, TEAL), (delayed, ORANGE)]):
        ax.step(t, mask*.6+2-j, where="post", color=color, lw=1.5)
    ax.set(yticks=[2.3, 1.3, .3], yticklabels=[names[0], names[2], names[3]],
           xlabel=tr("时间 / s", "Time / s"), xlim=(0, 3))
    ax.grid(axis="x", alpha=.2)
    save(fig, out / "synthetic.png")
    results["silent_contact_frames"] = int(quiet.sum())
    results["elapsed_s"] = perf_counter() - start
    write_json(out / "summary.json", results)
    return results
