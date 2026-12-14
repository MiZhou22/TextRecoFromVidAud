"""Optional offline OCR for the two-line phone sample. No media or transcript input."""

import argparse
import heapq
import importlib.util
import re
from pathlib import Path

import cv2
import numpy as np

from .common import sha256, write_json
from .ink_view import paths
from .shaft import runs


def split_blocks(times, state):
    """Assume two successive lines, the first containing two English words.

    Split on the longest pause, then the longest pause within line one.
    Return three half-open ranges of frame *intervals*. No language decoding here.
    """
    spans = runs(state > 0)
    if len(spans) < 3:
        raise ValueError("Need at least three visible ink spans")
    pauses = times[spans[1:, 0]] - times[spans[:-1, 1]]
    line = int(np.argmax(pauses)) + 1
    if line < 2:
        raise ValueError("Two first-line words cannot be separated by a pause")
    word = int(np.argmax(pauses[:line-1])) + 1
    return [(int(spans[i, 0]), int(spans[j-1, 1])) for i, j in
            [(0, word), (word, line), (line, len(spans))]]


def raster_curves(curves, bounds, width, aspect):
    """Black ink on white. 6 px per relative unit before horizontal rescaling."""
    segments = [v for i, v in curves.items() if bounds[0] <= i < bounds[1]]
    points = np.vstack(segments)
    low = points.min(axis=0)
    size = np.ptp(points, axis=0) * 6 + 46
    image = np.full((int(size[1]), int(size[0])), 255, np.uint8)
    lines = [np.int32((s-low)*6+23) for s in segments]
    cv2.polylines(image, lines, False, 0, round(width*6), cv2.LINE_AA)
    return cv2.resize(image, None, fx=aspect, fy=1.)


def greedy_ctc(output, alphabet):
    """Decode softmax [steps, classes] with blank at zero, merging adjacent repeats."""
    if output.ndim != 2 or output.shape[1] != len(alphabet):
        raise ValueError("Output and embedded vocabulary disagree")
    ids = output.argmax(axis=1)
    keep = (ids != 0) & (ids != np.r_[0, ids[:-1]])
    return "".join(alphabet[i] for i in ids[keep]).strip()


def decode(session, alphabet, image):
    """PP-OCR recognition input is float32 [1,3,48,W] in [-1,1]."""
    h, w = image.shape
    scaled = cv2.resize(image, (int(np.ceil(48*w/h)), 48), interpolation=cv2.INTER_AREA)
    tensor = np.repeat((scaled.astype("f")/127.5-1)[None, None], 3, axis=1)
    if tensor.shape[3] < 320:
        tensor = np.pad(tensor, ((0, 0), (0, 0), (0, 0), (0, 320-tensor.shape[3])))
    probs = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]
    return greedy_ctc(probs, alphabet)


def rank_pairs(words, source):
    """Mean normalized edit distance, breaking ties by corpus frequency."""
    from rapidfuzz.distance.Levenshtein import normalized_distance

    a, b = [re.sub("[^a-z]", "", word.lower()) for word in words]
    if not a or not b:
        return []
    def scores():
        for line in source:
            first, second, count = line.split()
            distance = (normalized_distance(a, first) + normalized_distance(b, second))/2
            yield distance, -int(count), first+" "+second

    return [{"text": phrase, "distance": round(d, 6)}
            for d, _, phrase in heapq.nsmallest(3, scores())]


def resource(package, name):
    spec = importlib.util.find_spec(package)
    if not spec or not spec.origin:
        raise RuntimeError("Install requirements-ocr.txt first")
    result = Path(spec.origin).parent / name
    if not result.is_file():
        raise FileNotFoundError(result)
    return result


def recognize(controls):
    import onnxruntime as ort

    model = resource("rapidocr", "models/PP-OCRv6_rec_small.onnx")
    lexicon = resource("symspellpy", "frequency_bigramdictionary_en_243_342.txt")
    session = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    alphabet = [""] + session.get_modelmeta().custom_metadata_map["character"].splitlines() + [" "]
    with np.load(controls, allow_pickle=False) as data:
        t, xy, state = (data[key] for key in ("video_s", "relative_xy", "filtered"))
    bounds = split_blocks(t, state)
    curves = paths(t, xy, state)
    variants = []
    for width, aspect in [(4.5, .75), (3.5, .60), (2.5, 1.)]:
        blocks = [decode(session, alphabet, raster_curves(curves, pair, width, aspect))
                  for pair in bounds]
        with lexicon.open(encoding="utf-8") as rows:
            ranking = rank_pairs(blocks[:2], rows)
        variants.append({"width_relative": width, "horizontal_scale": aspect,
                         "ocr": blocks, "english_candidates": ranking})
    return {"model": model.name, "model_sha256": sha256(model), "runtime": ort.__version__,
            "dictionary": lexicon.name, "dictionary_sha256": sha256(lexicon),
            "controls_sha256": sha256(controls), "bounds": bounds, "variants": variants,
            "assumptions": ["two sequential lines", "two English words on line one",
                            "exploratory, after inspecting this sample"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("controls", type=Path, help="controls.npz from avhw.reconstruct")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Use a new JSON output path")
    result = recognize(args.controls)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    write_json(args.out, result)
    print(result["variants"][0])


if __name__ == "__main__":
    main()
