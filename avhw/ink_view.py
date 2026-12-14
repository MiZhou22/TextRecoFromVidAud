"""Displays the same measured frame intervals in PNG, SVG and the timed preview."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from scipy.interpolate import PchipInterpolator

from .media import read_frames
from .plots import NAVY, TEAL, plt, save, tr
from .review_video import caption
from .shaft import runs


GOLD = "#BC782C"
INK = "#143655"


def paths(times, points, states):
    """[interval -> (13,2)] shape-preserving display interpolation only within ink."""
    output = {}
    fractions = np.linspace(0., 1., 13)
    for lo, hi in runs(states > 0):
        pts = points[lo:hi+1]
        if not np.isfinite(pts).all():
            raise ValueError("An ink interval crosses a missing point")
        fit = PchipInterpolator(times[lo:hi+1], pts)
        query = times[lo:hi, None] + np.diff(times[lo:hi+1])[:, None]*fractions
        for i, curve in enumerate(fit(query), lo):
            output[i] = curve
    return output


def draw(ax, times, points, states, bounds, lw):
    styles = {1: GOLD, 2: INK}
    curves = paths(times, points, states)
    for level, color in styles.items():
        lines = [line for i, line in curves.items() if states[i] == level]
        ax.add_collection(LineCollection(lines, colors=color, linewidths=lw,
                                         capstyle="round", joinstyle="round"))
    ax.set_xlim(bounds[0, 0], bounds[1, 0])
    ax.set_ylim(bounds[1, 1], bounds[0, 1])
    ax.set_aspect("equal")
    ax.axis("off")


def limits(xy, selected=None):
    usable = xy if selected is None else xy[np.r_[selected, False] | np.r_[False, selected]]
    if not len(usable):
        usable = xy
    start, end = np.nanmin(usable, axis=0), np.nanmax(usable, axis=0)
    padding = max(2, (end-start).max()*.045)
    return np.array([start-padding, end+padding])


def figures(out, times, points, variants, scan, lag, folder, track, cfg):
    final = variants["filtered"]
    frame = limits(points, final > 0)
    fig = plt.figure(figsize=(12, 5.5))
    ax = fig.add_axes([.038, .15, .924, .68])
    draw(ax, times, points, final, frame, 2.7)
    if not np.any(final > 0):
        ax.text(.5, .5, tr("未找到有效声学片段", "No acoustic candidates"), transform=ax.transAxes, ha="center")
    fig.text(.055, .886, tr("手写轨迹重建", "Handwriting reconstruction"),
             color=NAVY, weight="bold", size=19)
    fig.text(.946, .893, f"PHONE 01     /     {times[-1]-times[0]:.1f} s", ha="right", color=TEAL, size=11)
    fig.legend([Line2D([0],[0],color=c,lw=3) for c in (INK,GOLD)],
               [tr("高频声峰支持", "High-band support"), tr("仅有次频带支持", "Secondary band only")],
               loc="lower left", bbox_to_anchor=(.045, .039), ncol=2, frameon=False)
    fig.text(.946, .08, tr("相对坐标   ·   未做文字补全", "Relative coordinates   /   No text completion"),
             ha="right", color="#596e80")
    save(fig, out / "reconstruction.png")
    aspect = np.diff(frame, axis=0)[0]
    fig = plt.figure(figsize=(12, max(1, min(14, 12*aspect[1]/aspect[0]))))
    ax = fig.add_axes([0, 0, 1, 1])
    draw(ax, times, points, final, frame, 2.55)
    fig.savefig(out / "ink.svg", transparent=True, metadata={"Date": None})
    fig.savefig(out / "ink.png", facecolor="white", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(13.5, 6.2))
    fig.subplots_adjust(wspace=.07, hspace=.25, left=.035, right=.965, top=.85, bottom=.1)
    fig.text(.04, .93, tr("同一条运动轨迹   /   四种连线规则", "One path   /   Four drawing rules"),
             weight="bold", size=16)
    names = [tr("连续连线", "Always draw"), tr("原始时间戳 + 运动筛选", "Original PTS + motion filter"),
             tr("偏移校正，仅声音筛选", "Shifted audio only"), tr("偏移校正 + 运动筛选", "Shifted + motion filter")]
    for i, (ax, state) in enumerate(zip(axes.flat, variants.values())):
        draw(ax, times, points, state, limits(points), 1.35)
        ax.set_title(f"{i+1:02d}    {names[i]}", loc="left", pad=7, size=11, color=TEAL)
    fig.text(.04, .044, tr("四图同尺度。空白可能来自抬笔、信号太弱或观测缺失。片段数不等于真实笔画数。",
                            "Same scale. Gaps include missing observations or weak audio as well as pen lifts."))
    save(fig, out / "controls.png")

    fig = plt.figure(figsize=(12, 4.4))
    grid = fig.add_gridspec(1, 6, width_ratios=[1,1,1,1,.35,3.1], wspace=.15,
                           left=.035, right=.98, top=.82, bottom=.19)
    fig.text(.035, .915, tr("笔杆轴线与笔夹位置", "Shaft axis and clip"), fontsize=15, weight="bold")
    fig.text(.595, .915, tr("声音与运动的时间偏移", "Sound vs motion lag"), fontsize=15, weight="bold")
    picks = np.linspace(0, len(times)-1, 4, dtype=int)
    for i, gray in enumerate(read_frames(folder / "visible.mkv")):
        if i not in picks:
            continue
        ax = fig.add_subplot(grid[0, list(picks).index(i)])
        ax.imshow(gray, vmin=0, vmax=255, cmap="gray")
        if np.isfinite(track[i,0]):
            x, y, k = track[i,:3]
            yy = np.array([cfg["shaft"]["clip_y_px"][0], cfg["shaft"]["body_y_px"][1]])
            ax.plot(x+k*(yy-y), yy, lw=1.5, color="#45fff0")
            ax.plot(x, y, "o", mfc="#ffc365", mec="white", ms=6)
        ax.axis("off")
        ax.set_title(f"{times[i]:.2f} s", size=10)
    ax = fig.add_subplot(grid[0,-1])
    ax.plot(scan[:,0], scan[:,1], lw=2.1, color=TEAL)
    ax.axvline(0, lw=1, color=NAVY, ls=":")
    ax.axvline(lag, lw=1, color=GOLD, ls="--")
    ax.set(xlabel=tr("取声音的相对时间 / ms", "Audio lag / ms"),
           ylabel=tr("相关系数", "Correlation"))
    ax.grid(alpha=.18)
    ax.text(.03,.9, f"{lag:+d} ms\nr = {scan[:,1].max():.3f}", transform=ax.transAxes,
            va="top", size=12, color=NAVY)
    save(fig, out / "observations.png")


def _background(lag):
    from PIL import Image, ImageDraw, ImageFont
    from matplotlib.font_manager import findfont
    from .plots import font

    image = Image.new("RGB", (1280, 720), "#EDF2F4")
    draw_text = ImageDraw.Draw(image)
    face = findfont(font or "DejaVu Sans")

    def text(x, y, label, size, color=NAVY):
        draw_text.text((x, y), label, font=ImageFont.truetype(face, size=size), fill=color)

    text(32, 11, tr("手写轨迹重建", "Handwriting reconstruction"), 31)
    text(32, 61, tr("固定裁剪  /  笔杆轴线", "Fixed crop  /  Shaft"), 17, TEAL)
    text(304, 61, tr("累计笔迹  /  相对坐标", "Accumulated ink  /  Relative coordinates"), 17, TEAL)
    text(880, 61, tr("●  高频声峰支持", "●  High-band evidence"), 16, INK)
    text(1056, 61, tr("●  仅次频带支持", "●  Other band"), 16, GOLD)
    text(32, 513, tr("声谱   7–16 kHz", "Spectrum   7–16 kHz"), 17)
    text(304, 513, tr("下方色带表示绘制时段", "Bars show drawn intervals"), 17)
    text(990, 513, tr("声音取样偏移", "Audio offset") + f"   {lag:+d} ms", 17)
    draw_text.rectangle([304, 96, 1247, 495], fill="white")
    return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def replay(out, folder, meta, cfg, times, track, points, states, spec, pcm, lag):
    """Write an annotated CFR review. The data analysis itself retains native frame PTS."""
    start, stop = times[0], meta["media"]["video_stop_s"]
    fs, fps = meta["media"]["fs_hz"], cfg["preview_fps"]
    canvas = _background(lag)
    colors = {1: (44,120,188), 2: (85,54,20)}
    curves = paths(times, points, states)
    bounds = limits(points, states > 0)
    centre = np.mean(bounds, axis=0)
    factor = np.min([944,400] / (bounds[1]-bounds[0]))
    mapper = lambda xy: np.int32(np.rint((xy-centre)*factor + [776,296]))
    clock_x = lambda t: 32 + int(round(1215 * (t-start)/(stop-start)))
    # Resample the diagnostic spectrogram at the same times as the preview audio.
    bins = (spec["freq_hz"] >= 7000) & (spec["freq_hz"] < 16000)
    power = spec["stft_db"][:, bins].T[::-1].copy()
    if not len(power):
        raise ValueError("No 7-16 kHz bins for the movie")
    columns = np.linspace(start, stop, 1216) + lag/1000
    warped = np.stack([np.interp(columns, spec["time_s"], row, left=-120, right=-120)
                        for row in power])
    norm = np.uint8(np.clip((warped+115) * 255/44, 0, 255))
    canvas[550:640, 32:1248] = cv2.applyColorMap(cv2.resize(norm, (1216,90)), cv2.COLORMAP_MAGMA)
    for i in curves:
        cv2.line(canvas, (clock_x(times[i]),652), (clock_x(times[i+1]),652),
                 colors[states[i]], 8, cv2.LINE_8)
    for mark in np.linspace(start, stop, 7):
        x = np.clip(clock_x(mark)-22, 32, 1187)
        caption(canvas, f"{mark:.1f} s", (int(x),688), (92,79,47), .54)
    # Preview gain is applied only after the reconstruction has been frozen.
    gain = min(32., .18 / max(1e-7, float(np.max(np.abs(pcm)))))
    sync = meta["sync"]
    at = start + np.arange(round((stop-start)*fs))/fs + lag/1000
    source = ((at-sync["offset_s"])/sync["scale"]-meta["media"]["first_audio_s"])*fs
    mono = np.interp(source, np.arange(len(pcm)), pcm, left=0., right=0.)
    grid = np.arange(start, stop, 1/fps)
    indices = np.searchsorted((times[:-1]+times[1:])/2, grid)
    frames = read_frames(folder / "visible.mkv")
    scale = np.array([240, 400])/cfg["visible_xywh"][2:]
    with TemporaryDirectory(dir=str(out)) as tmp:
        sound = Path(tmp) / "sound.f32"
        (mono*gain).astype("<f4").tofile(sound)
        args = ["ffmpeg", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "bgr24",
                "-s", "1280x720", "-r", str(fps), "-i", "pipe:0", "-f", "f32le", "-ar",
                str(fs), "-ac", "1", "-i", str(sound), "-c:v", "libx264", "-crf", "17",
                "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                "-movflags", "+faststart", str(out / "reconstruction.mp4")]
        last = -1
        with subprocess.Popen(args, stdin=subprocess.PIPE) as writer:
            for now, idx in zip(grid, indices):
                while last < idx:
                    frame = next(frames)
                    if last in curves:
                        coords = mapper(curves[last])
                        color = colors[states[last]]
                        cv2.polylines(canvas, [coords], False, color, 3, cv2.LINE_AA)
                    last += 1
                picture = canvas.copy()
                patch = cv2.cvtColor(cv2.resize(frame, (240,400), interpolation=cv2.INTER_AREA),
                                     cv2.COLOR_GRAY2BGR)
                if np.isfinite(track[idx, 0]):
                    x, y, k = track[idx, :3]
                    yy = np.array([cfg["shaft"]["clip_y_px"][0], cfg["shaft"]["body_y_px"][1]])
                    ends = np.int32(np.column_stack((x+k*(yy-y), yy))*scale)
                    cv2.line(patch, tuple(ends[0]), tuple(ends[1]), (237,255,63), 2, cv2.LINE_AA)
                    cv2.circle(patch, tuple(np.int32([x,y]*scale)), 5, (72,174,255), -1, cv2.LINE_AA)
                else:
                    caption(patch, "TRACK LOST", (58, 202), (70,65,40), .55)
                picture[96:496, 32:272] = patch
                if idx-1 in curves:
                    cv2.circle(picture, tuple(mapper(points[idx])), 6, (164,170,7), -1, cv2.LINE_AA)
                caption(picture, f"{times[idx]-start:05.2f} s   /   {stop-start:.2f} s",
                        (1015, 39), (92,79,47), .7)
                x = clock_x(now)
                cv2.line(picture, (x,546), (x,658), (242,251,255), 2)
                cv2.circle(picture, (x,652), 4, (170,181,6), -1)
                writer.stdin.write(picture.tobytes())
        frames.close()
        if writer.returncode:
            raise RuntimeError("Could not encode the timed review")
    return {"frames": len(grid), "fps": fps, "gain_db": float(20*np.log10(gain)),
            "audio_sample_shift_ms": lag}
