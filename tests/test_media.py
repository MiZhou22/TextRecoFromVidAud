"""Round-trip VFR and offset AAC/PCM with real local FFmpeg executables."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from avhw.analysis import analyze
from avhw.annotations import initialize, read_labels
from avhw.common import run_media
from avhw.media import prepare, probe, read_frames


class MediaTest(unittest.TestCase):
    def test_variable_pts_and_fixed_mask_without_raw(self):
        cfg = {"seed": 42, "visible_xywh": [8, 4, 64, 48], "sync_pairs_s": [],
               "template_frame": 1, "template_xywh": [18, 8, 18, 20], "min_ncc": .8,
               "window_ms": 25, "hop_ms": 10, "mel_bins": 32, "band_hz": [1000, 6000],
               "preview_fps": 10, "quiet_interval_s": [.1, .4]}
        with TemporaryDirectory() as folder:
            out = Path(folder)
            masked = out / "processed"
            masked.mkdir()
            with TemporaryDirectory() as raw:
                source = Path(raw) / "录制 test.mkv"
                run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                           "testsrc2=size=120x80:rate=10:duration=1",
                           "-itsoffset", "0.05", "-f", "lavfi", "-i",
                           "sine=frequency=2000:sample_rate=16000:duration=0.8",
                           "-vf", "setpts=PTS+gte(N\\,5)", "-c:v", "ffv1",
                           "-fps_mode", "passthrough", "-c:a", "pcm_s16le", source])
                initialize(source, Path(raw), 3)
                labels = read_labels(Path(raw) / "labels.csv")
                self.assertTrue(np.isnan(labels[:, 2:]).all())
                envelope = np.loadtxt(Path(raw) / "sync_envelope.csv", delimiter=",", skiprows=1)
                self.assertEqual(envelope.shape, (800, 2))
                self.assertAlmostEqual(envelope[0, 0], .05 + 7.5/16000)
                manifest = prepare(source, cfg, masked)
                self.assertNotIn(source.name, str(manifest))
                meta = manifest["media"]
                self.assertEqual(meta["frames"], 10)
                self.assertEqual(meta["long_intervals"], 1)
                self.assertAlmostEqual(meta["first_audio_s"], .05)
                self.assertEqual(meta["samples"], 12800)
                with np.load(masked / "streams.npz") as streams:
                    times = streams["video_s"]
                np.testing.assert_allclose(times, [0, .1, .2, .3, .4, .6, .7, .8, .9, 1])
                np.testing.assert_array_equal(times, labels[:, 1])
                decoded = np.stack(list(read_frames(masked / "visible.mkv")))
                expected = run_media(["ffmpeg", "-v", "error", "-i", source,
                                      "-vf", "format=gray", "-fps_mode", "passthrough",
                                      "-f", "rawvideo", "pipe:1"])
                np.testing.assert_array_equal(decoded, np.frombuffer(expected, np.uint8)
                                              .reshape(10, 80, 120)[:, 4:52, 8:72])
            # No source file, raw frame or labels in scope during analysis.
            result = analyze(masked, cfg, out, movie=True)
            self.assertIsNone(result["tip_metrics"])
            self.assertGreater(result["quiet_reference"]["window_count"], 20)
            self.assertEqual(result["missing_audio_frames"], [0, 8, 9])
            self.assertEqual(probe(out / "review.mp4")[1]["frames"], 11)
            with self.assertRaises(ValueError):
                analyze(masked, dict(cfg, visible_xywh=[1, 2, 3, 4]), out)

    def test_phone_rotation_and_aac(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            clip, phone = root / "clip.mp4", root / "phone.mp4"
            run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                       "testsrc2=size=120x80:rate=30:duration=1", "-f", "lavfi", "-i",
                       "sine=frequency=1000:sample_rate=44100:duration=1",
                       "-c:v", "libx264", "-c:a", "aac", clip])
            run_media(["ffmpeg", "-v", "error", "-display_rotation:v:0", "90",
                       "-i", clip, "-c", "copy", phone])
            meta = prepare(phone, {"seed": 42, "visible_xywh": [0, 20, 64, 96],
                                   "sync_pairs_s": []}, root)["media"]
            self.assertEqual(meta["display_wh"], [80, 120])
            self.assertEqual(meta["samples"], 44100)
            self.assertEqual(np.stack(list(read_frames(root / "visible.mkv"))).shape, (30, 96, 64))

    def test_missing_track_fails_closed(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "silent.mkv"
            run_media(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                       "color=size=64x64:rate=10:duration=0.4", "-c:v", "ffv1", source])
            with self.assertRaisesRegex(ValueError, "both video and audio"):
                probe(source)
