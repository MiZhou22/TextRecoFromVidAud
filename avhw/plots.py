"""Offline plots. A gap always means no measurement, never a pen lift."""

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager, pyplot as plt
import numpy as np

TEAL = "#087e82"
NAVY = "#153352"
ORANGE = "#c3502b"
fonts = {f.name for f in font_manager.fontManager.ttflist}
font = next((name for name in ("Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "PingFang SC")
             if name in fonts), None)
plt.rcParams.update({"font.family": font or "DejaVu Sans", "axes.unicode_minus": False,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#a4b1bf", "axes.labelcolor": NAVY,
                     "text.color": NAVY, "xtick.color": NAVY, "ytick.color": NAVY,
                     "font.size": 10, "figure.dpi": 125})


def tr(chinese, english):
    return chinese if font else english


def save(fig, path):
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=.2)
    plt.close(fig)


def timeline(path, video_s, pcm, manifest, f, track, cfg):
    m, clock = manifest["media"], manifest["sync"]
    fig, ax = plt.subplots(5, 1, figsize=(12, 8), sharex=True,
                           gridspec_kw={"height_ratios": [1, 1.35, 1.2, 1, 1.1]})
    fig.subplots_adjust(hspace=.27, top=.89)
    fig.text(.125, .96, tr("采集检查   /   音频与可见笔杆", "Acquisition check   /   Audio and visible barrel"),
             size=18, weight="bold")
    fig.text(.125, .917, tr("横轴为视频显示时间。笔杆坐标缺测处留空，未标注接触状态。",
                             "Video presentation time. Missing matches are blank. No contact labels."))
    n = max(1, len(pcm) // 3000)
    bins = np.arange(0, len(pcm), n)
    t = clock["scale"] * (m["first_audio_s"] + bins / m["fs_hz"]) + clock["offset_s"]
    ax[0].fill_between(t, np.minimum.reduceat(pcm, bins), np.maximum.reduceat(pcm, bins),
                       color=TEAL, lw=.4)
    ax[0].set_ylabel(tr("波形\n相对满幅", "PCM\nFS"))
    time, freq = f["time_s"], f["freq_hz"]
    dt = clock["scale"] * round(cfg["hop_ms"] * m["fs_hz"] / 1000) / m["fs_hz"]
    selected = freq <= 12000
    for a, spec, height, title in [
        (ax[1], f["stft_db"][:, selected], freq[selected][-1] / 1000, "STFT\nkHz"),
        (ax[2], f["mel_db"], f["mel_db"].shape[1], tr("Mel\n频带", "Mel\nbin"))]:
        peak = np.percentile(spec, 99.8)
        im = a.imshow(spec.T, origin="lower", interpolation="nearest", cmap="magma", aspect="auto",
                      extent=(time[0]-dt/2, time[-1]+dt/2, 0, height),
                      vmin=max(-120, peak-55), vmax=max(peak, -119))
        a.set_ylabel(title)
        fig.colorbar(im, cax=a.inset_axes([1.014, .02, .013, .96]), label="dBFS")
    band = "{}–{} Hz".format(*cfg["band_hz"])
    ax[3].plot(time, f["rms_dbfs"], color=NAVY, lw=.6, label="RMS")
    ax[3].plot(time, f["band_dbfs"], color=ORANGE, lw=.6, label=band)
    ax[3].set_ylabel(tr("短时电平\ndBFS", "Level\ndBFS"))
    ax[3].legend(ncol=2, fontsize=9, frameon=False, loc="center left", bbox_to_anchor=(1, .45),
                 columnspacing=.5, handlelength=1)
    if np.isfinite(track[:, 0]).any():
        centred = track[:, :2] - np.nanmedian(track[:, :2], axis=0)
        ax[4].plot(video_s, centred[:, 0], lw=1, color=TEAL, label="x")
        ax[4].plot(video_s, centred[:, 1], lw=1, color=ORANGE, label="y")
        ax[4].legend(loc="center left", bbox_to_anchor=(1, .5), frameon=False)
    else:
        ax[4].text(.5, .5, tr("没有有效笔杆观测", "No visible track"), transform=ax[4].transAxes, ha="center")
    ax[4].set_ylabel(tr("笔杆相对中位数\npx", "Barrel offset\npx"))
    ax[4].set_xlabel(tr("视频时间 / s", "Video PTS / s"))
    ax[4].set_xlim(video_s[0], m["video_stop_s"])
    for a in (ax[0], ax[3], ax[4]):
        a.grid(alpha=.15)
    save(fig, path)


def track_plot(path, times, track, snapshots, cfg):
    fig = plt.figure(figsize=(11, 8))
    grid = fig.add_gridspec(3, 4, height_ratios=[1, 1, 1.55], hspace=.38, wspace=.29, top=.87)
    fig.text(.125, .96, tr("固定裁剪区   /   笔杆模板匹配检查", "Fixed crop   /   Barrel template check"),
             fontsize=18, weight="bold")
    fig.text(.125, .915, tr("十字为模板中心。坐标属于图像平面，颜色表示时间。NCC 是相似度。",
                             "Crosses show template centres in image pixels. Colour indicates time. NCC is similarity."))
    x, y = cfg["visible_xywh"][:2]
    for j, (i, frame) in enumerate(snapshots.items()):
        a = fig.add_subplot(grid[j // 4, j % 4])
        a.imshow(frame, cmap="gray", vmin=0, vmax=255)
        match = np.isfinite(track[i, 0])
        if match:
            a.plot(track[i, 0] - x, track[i, 1] - y, "+", ms=14, mew=2, color="#00ffff")
        a.set_title(f"{times[i]:.2f} s", fontsize=10, color=TEAL if match else ORANGE)
        a.axis("off")
    ax = fig.add_subplot(grid[2, :2])
    quality = fig.add_subplot(grid[2, 2:])
    valid = np.isfinite(track[:, 0])
    if valid.any():
        sc = ax.scatter(track[valid, 0], track[valid, 1], c=times[valid], cmap="viridis",
                        s=7, vmin=times[0], vmax=times[-1])
        fig.colorbar(sc, ax=ax, label="s", pad=.03)
        ax.invert_yaxis()
        ax.set_aspect("equal", adjustable="datalim")
    ax.set(xlabel="x / px", ylabel="y / px")
    if cfg.get("template_xywh") is not None:
        quality.plot(times, track[:, 2], color=NAVY, lw=1)
        quality.axhline(cfg["min_ncc"], color=ORANGE, ls="--")
    quality.set(xlim=(times[0], times[-1]), xlabel=tr("视频时间 / s", "Video PTS / s"),
                ylabel="NCC", title=tr("通过阈值的帧数", "Accepted frames") + f"   {valid.sum()} / {len(times)}")
    for a in (ax, quality):
        a.grid(alpha=.15)
    save(fig, path)
