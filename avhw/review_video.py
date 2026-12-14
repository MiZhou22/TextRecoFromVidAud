"""Optional constant-rate preview only. Scientific time axes are in streams.npz."""

import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from .media import read_frames


def caption(image, message, xy, color=(239, 240, 234), scale=.57):
    cv2.putText(image, message, xy, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def overview_strip(f, start, stop):
    """Fixed [100,912,3] BGR spectrogram. Only the measured centre interval is coloured."""
    freq = f["freq_hz"] <= 12000
    power = np.flipud(f["stft_db"][:, freq].T)
    peak = np.percentile(power, 99.8)
    scaled = np.uint8(np.clip((power - peak + 55) * (255 / 55), 0, 255))
    strip = np.zeros((100, 912, 3), np.uint8)
    i, j = np.round((f["time_s"][[0, -1]] - start) * 911 / (stop - start)).astype(int)
    if j >= 0 and i < 912:
        scaled = cv2.resize(scaled, (j-i+1, 100), interpolation=cv2.INTER_AREA)
        strip[:, max(i, 0):min(j+1, 912)] = cv2.applyColorMap(
            scaled[:, max(-i, 0):min(912-i, j+1-i)], cv2.COLORMAP_MAGMA)
    return strip


def render(folder, destination, times, pcm, manifest, f, track, fps):
    """Nearest original frame for display. Render mono PCM on the corrected clock."""
    meta, sync = manifest["media"], manifest["sync"]
    fs = meta["fs_hz"]
    start, stop = times[0], meta["video_stop_s"]
    if not 1 <= fps <= 120:
        raise ValueError("Preview FPS must be between 1 and 120")
    grid = np.arange(start, stop, 1 / fps)
    indices = np.searchsorted((times[1:] + times[:-1]) / 2, grid)
    x, y, w, h = manifest["visible_xywh"]
    ratio = min(436 / w, 306 / h)
    size = (round(w * ratio), round(h * ratio))
    origin = np.array([242 - size[0]//2, 204 - size[1]//2])
    xy = (track[:, :2] - [x, y] + .5) * ratio + origin
    valid = np.isfinite(xy).all(axis=1)
    canvas = np.full((540, 960, 3), (43, 30, 19), np.uint8)
    mint = (192, 226, 65)
    caption(canvas, "01   VISIBLE CROP", (24, 32), mint)
    caption(canvas, "02   BARREL FEATURE   /   LAST 2 s", (500, 32), mint)
    caption(canvas, "03   AUDIO   /   STFT", (24, 392), mint)
    caption(canvas, "Image coordinates only    |    No tip or contact labels", (500, 354), scale=.45)
    canvas[408:508, 24:936] = overview_strip(f, start, stop)
    caption(canvas, f"{start:.2f} s", (24, 530), scale=.45)
    caption(canvas, f"{stop:.2f} s", (865, 530), scale=.45)
    canvas[48:362, 478:479] = (95, 83, 68)
    with TemporaryDirectory(dir=str(destination.parent)) as tmp:
        sound = Path(tmp) / "mono.f32"
        lookup = ((start + np.arange(round((stop - start)*fs)) / fs - sync["offset_s"])
                  / sync["scale"] - meta["first_audio_s"]) * fs
        np.interp(lookup, np.arange(len(pcm)), pcm, left=0, right=0).astype("<f4").tofile(sound)
        args = ["ffmpeg", "-loglevel", "error", "-n", "-f", "rawvideo", "-pix_fmt", "bgr24",
                "-s", "960x540", "-r", str(fps), "-i", "pipe:0", "-f", "f32le",
                "-ar", str(fs), "-ac", "1", "-i", str(sound), "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(destination)]
        frames = read_frames(folder / "visible.mkv")
        last = -1
        with subprocess.Popen(args, stdin=subprocess.PIPE) as writer:
            for now, idx in zip(grid, indices):
                while last < idx:
                    frame = next(frames)
                    last += 1
                out = canvas.copy()
                u, v = origin
                patch = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
                out[v:v+size[1], u:u+size[0]] = cv2.cvtColor(patch, cv2.COLOR_GRAY2BGR)
                window = np.searchsorted(times, now - 2)
                for j in range(window, idx):
                    if valid[j] and valid[j+1]:
                        pts = np.round(xy[j:j+2] + [480, -12]).astype(int)
                        cv2.line(out, tuple(pts[0]), tuple(pts[1]), mint, 2, cv2.LINE_AA)
                if valid[idx]:
                    pt = np.round(xy[idx]).astype(int)
                    cv2.drawMarker(out, tuple(pt), mint, cv2.MARKER_CROSS, 20, 2)
                    cv2.circle(out, tuple(pt + [480, -12]), 5, (255, 255, 255), -1)
                else:
                    caption(out, "NO MATCH", (507, 78), (132, 174, 255))
                caption(out, f"PTS   {times[idx]:6.3f} s", (704, 392))
                cursor = 24 + round((now - start) * 911 / (stop - start))
                cv2.line(out, (cursor, 405), (cursor, 511), (242, 255, 255), 2)
                writer.stdin.write(out.tobytes())
            frames.close()
        if writer.returncode:
            raise RuntimeError("Preview encoding failed")
