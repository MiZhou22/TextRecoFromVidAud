"""Release invariants. No raw media, model files or network access required."""

import json
import re
import unittest
from pathlib import Path

import numpy as np

from avhw.common import read_json, sha256
from avhw.media import decode_audio, probe
from avhw.recognize import greedy_ctc, split_blocks
from tools.build_demo import pack

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "docs" / "sample"


class TextTest(unittest.TestCase):
    def test_ctc_repeated_letter_and_blank(self):
        probabilities = np.eye(3)[[1, 1, 0, 1, 2, 2, 0]]
        self.assertEqual(greedy_ctc(probabilities, ["", "l", "o"]), "llo")
        with self.assertRaises(ValueError):
            greedy_ctc(probabilities, ["", "x"])

    def test_time_split_uses_pts(self):
        times = np.array([0., .1, .2, .6, .7, .8, 1.8, 1.9, 2.])
        state = np.array([2, 2, 0, 2, 1, 0, 1, 1])
        self.assertEqual(split_blocks(times, state), [(0, 2), (3, 5), (6, 8)])
        with self.assertRaises(ValueError):
            split_blocks(times, np.zeros_like(state))

    def test_published_ocr_input(self):
        result = read_json(SAMPLE / "ocr.json")
        self.assertEqual(result["controls_sha256"], sha256(SAMPLE / "controls.npz"))
        with np.load(SAMPLE / "controls.npz") as d:
            groups = split_blocks(d["video_s"], d["filtered"])
        np.testing.assert_array_equal(result["bounds"], groups)
        for variant in result["variants"]:
            costs = [pair["distance"] for pair in variant["english_candidates"]]
            self.assertEqual(costs, sorted(costs))


class DemoTest(unittest.TestCase):
    def test_recording_uses_the_trajectory_clock(self):
        clip = ROOT / "docs/assets/pen.mp4"
        times, meta = probe(clip)
        with np.load(SAMPLE / "controls.npz", allow_pickle=False) as data:
            np.testing.assert_allclose(times, data["video_s"], atol=1/90000, rtol=0)
        self.assertEqual(meta["display_wh"], [504, 840])
        self.assertEqual((meta["fs_hz"], meta["channels"]), (48000, 1))
        pcm = decode_audio(clip, meta)
        self.assertTrue(0.01 < np.max(np.abs(pcm)) < 1)
        self.assertAlmostEqual(len(pcm)/meta["fs_hz"], times[-1], delta=.1)

    def test_page_photo_and_poster(self):
        for name in ("handwriting.jpg", "pen-poster.jpg"):
            jpeg = (ROOT / "docs/assets" / name).read_bytes()
            self.assertTrue(jpeg.startswith(b"\xff\xd8"))
            self.assertNotIn(b"Exif\x00\x00", jpeg)

    def test_public_data_and_replay(self):
        packaged = (ROOT / "docs/assets/sample.js").read_text(encoding="utf-8")
        payload = json.loads(packaged.split("window.INK_DATA=", 1)[1].strip().rstrip(";"))
        rebuilt = pack(SAMPLE)
        self.assertEqual(payload["frames"], rebuilt["frames"])
        self.assertEqual(payload["ocr"], rebuilt["ocr"])
        self.assertEqual(payload["starts"], rebuilt["starts"])
        self.assertEqual(len(payload["frames"]), 892)
        self.assertEqual(sum(f[1] is None for f in payload["frames"]), 34)
        np.testing.assert_allclose(payload["levels"], rebuilt["levels"], atol=.01)
        for saved, fresh in zip(payload["modes"], rebuilt["modes"]):
            np.testing.assert_allclose([p[:2] for p in saved], [p[:2] for p in fresh])
            np.testing.assert_allclose([p[2] for p in saved], [p[2] for p in fresh], atol=.001)
        with np.load(SAMPLE / "controls.npz", allow_pickle=False) as arrays:
            self.assertEqual(set(arrays.files), {"video_s", "relative_xy", "raw_original_pts",
                             "continuous", "original_pts", "aligned_audio", "filtered"})

    def test_repository_links(self):
        pages = [ROOT / "README.md", *ROOT.glob("docs/*.md")]
        for page in pages:
            for url in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if url.startswith(("https://", "http://", "#")):
                    continue
                path = (page.parent / url.split("#")[0]).resolve()
                self.assertNotIn(path.relative_to(ROOT).parts[0], ("materials", "outputs", "data"))
                self.assertTrue(path.exists(), (page.name, url))


if __name__ == "__main__":
    unittest.main()
