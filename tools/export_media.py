"""Export the reviewed Phone 01 media for the public player, separately from analysis.

Pixel rectangles are (left, top, width, height) on the original display. Only
the website uses this wider crop. Never run the preset blindly on a new clip.
"""

import subprocess
from pathlib import Path

from avhw.common import read_json, sha256


ROOT = Path(__file__).resolve().parents[1]
PHOTO_SHA256 = "eefc992169ffd8b03260d853201881f41b2ce6d033a3f622b5299a8dab1d8545"
VIDEO_CROP = (690, 0, 504, 840)
PHOTO_CROP = (810, 916, 2260, 1250)
GAIN_DB = 26.5


def crop(x, y, width, height):
    return f"crop={width}:{height}:{x}:{y}"


def export():
    video = ROOT / "materials/VideoPlusAudio.mp4"
    photo = ROOT / "materials/GroundTruth.jpg"
    info = read_json(ROOT / "docs/sample/summary.json")
    if sha256(video) != info["recording_sha256"] or sha256(photo) != PHOTO_SHA256:
        raise ValueError("New media needs a separate review of the framing and audio.")
    assets = ROOT / "docs/assets"

    def encode(source, dest, *args):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source),
                        "-map_metadata", "-1", "-map_chapters", "-1",
                        *args, str(assets / dest)], check=True)

    # Preserve the source frame timestamps. Pad to PTS zero for the late audio start.
    encode(video, "pen.mp4", "-map", "0:v:0", "-map", "0:a:0",
           "-vf", crop(*VIDEO_CROP), "-fps_mode", "passthrough", "-enc_time_base:v", "1:90000",
           "-video_track_timescale", "90000", "-c:v", "libx264", "-preset", "medium",
           "-crf", "23", "-pix_fmt", "yuv420p", "-g", "24",
           "-af", "aresample=48000:first_pts=0,pan=mono|c0=0.5*c0+0.5*c1,"
           f"volume={GAIN_DB}dB", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart")
    encode(assets / "pen.mp4", "pen-poster.jpg", "-frames:v", "1", "-an", "-q:v", "3")
    encode(photo, "handwriting.jpg", "-map", "0:v:0", "-vf", crop(*PHOTO_CROP),
           "-frames:v", "1", "-q:v", "3")


if __name__ == "__main__":
    export()
