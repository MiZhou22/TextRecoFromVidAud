"""Visible feature diagnostics. No conversion of barrel pixels into pen-tip positions."""

from contextlib import closing
from itertools import islice

import cv2
import numpy as np

from .media import checked_box, read_frames


def visible_track(folder, cfg, count):
    """[T,3] display x_px, y_px, template NCC. NaN coordinates on rejected frames."""
    x, y, w, h = cfg["visible_xywh"]
    box = cfg.get("template_xywh")
    track = np.full((count, 3), np.nan)
    snaps = {}
    selected = set(np.linspace(0, count - 1, 8, dtype=int))
    if box is not None:
        left, top, tw, th = box
        u, v = left - x, top - y
        checked_box([u, v, tw, th], (w, h))
        if not 0 < cfg["min_ncc"] <= 1:
            raise ValueError("min_ncc must be in (0,1]")
        ref = cfg.get("template_frame", 0)
        if not 0 <= ref < count:
            raise ValueError("template_frame is outside the video")
        with closing(read_frames(folder / "visible.mkv")) as frames:
            frame = next(islice(frames, ref, ref + 1), None)
        if frame is None:
            raise ValueError("Missing template frame")
        template = frame[v:v+th, u:u+tw].copy()
        if template.std() < 3:
            raise ValueError("Template has too little contrast")
    seen = 0
    for i, gray in enumerate(read_frames(folder / "visible.mkv")):
        if i >= count or gray.shape != (h, w):
            raise ValueError("Video frame dimensions/count disagree with manifest")
        seen += 1
        if i in selected:
            snaps[i] = gray
        if box is None:
            continue
        scores = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
        _, score, _, (px, py) = cv2.minMaxLoc(scores)
        track[i, 2] = score
        if score >= cfg["min_ncc"]:
            track[i, :2] = [x + px + (tw - 1) / 2, y + py + (th - 1) / 2]
    if seen != count:
        raise ValueError(f"Missing processed frames ({seen}/{count})")
    return track, snaps
