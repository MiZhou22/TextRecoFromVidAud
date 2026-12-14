"""Utilities for reproducible local experiments."""

import hashlib
import json
import platform
import random
import subprocess
from pathlib import Path

import cv2
import matplotlib
import numpy as np
import scipy


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False,
                                    allow_nan=False) + "\n", encoding="utf-8")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run_media(args):
    """Use local paths and argument lists, including for paths containing spaces."""
    try:
        result = subprocess.run([str(arg) for arg in args], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError as exc:
        raise RuntimeError(f"Missing {args[0]} on PATH") from exc
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace")[-1600:])
    return result.stdout


def environment(seed):
    random.seed(seed)
    np.random.seed(seed)
    cv2.setRNGSeed(seed)
    cv2.setNumThreads(1)
    code = sorted(Path(__file__).parent.glob("*.py"))
    return {
        "seed": seed, "python": platform.python_version(), "os": platform.platform(),
        "numpy": np.__version__, "scipy": scipy.__version__, "opencv": cv2.__version__,
        "matplotlib": matplotlib.__version__, "device": "cpu",
        "source_sha256": {p.name: sha256(p) for p in code},
        **{tool: run_media([tool, "-version"]).decode().splitlines()[0]
           for tool in ("ffmpeg", "ffprobe")},
    }
