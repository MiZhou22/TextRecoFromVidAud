import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from avhw.annotations import evaluate, read_labels, write_labels
from avhw.demo import demo, raster
from avhw.metrics import contact_metrics, ink_metrics, trajectory_metrics


class MetricsTest(unittest.TestCase):
    def test_velocity_respects_nonuniform_timestamps_and_gaps(self):
        gt = [[0, 0], [1, 0], [2, 0], [3, 0]]
        pred = [[0, 0], [0, 1], [np.nan, np.nan], [3, 0]]
        r = trajectory_metrics([0, .5, 1, 3], gt, pred)
        self.assertAlmostEqual(r["position_rmse"], np.sqrt(2/3))
        self.assertAlmostEqual(r["velocity_rmse"], np.sqrt(8))
        self.assertAlmostEqual(r["direction_mae_deg"], 90)
        self.assertEqual(r["coverage"], .75)

    def test_event_matching_and_merge_count(self):
        t = np.arange(8)/100
        gt = [0, 1, 1, 0, 0, 1, 1, 0]
        r = contact_metrics(t, gt, [0, 0, 1, 1, 1, 1, 1, 0])
        self.assertEqual(r["bridged_gaps"], 1)
        self.assertEqual(r["stroke_count_error"], -1)
        self.assertEqual(r["onset"]["matched"], 1)
        self.assertEqual(r["onset"]["missed"], 1)
        self.assertAlmostEqual(r["onset"]["mae_ms"], 10)
        self.assertAlmostEqual(r["f1"], 6/9)

    def test_missing_is_not_pen_up(self):
        r = contact_metrics([0, .01, .02], [1, np.nan, 1], [1, 0, 1])
        self.assertEqual(r["scored"], 2)
        self.assertIsNone(r["bridged_gaps"])
        self.assertEqual(r["onset"]["extra"], 0)
        self.assertIsNone(contact_metrics([0], [np.nan], [0])["accuracy"])
        with self.assertRaises(ValueError):
            contact_metrics([0], [2], [0])

    def test_no_lines_across_pen_lifts(self):
        coords = [[5, 10], [12, 10], [22, 10]]
        ink = raster(coords, [1, 0, 1], shape=(32, 32), thickness=1)
        self.assertFalse(ink[10, 12])
        shifted = np.roll(ink, 2, axis=0)
        self.assertEqual(ink_metrics(ink, ink)["iou"], 1)
        self.assertEqual(ink_metrics(ink, shifted)["chamfer_px"], 2)
        self.assertIsNone(ink_metrics(ink, np.zeros_like(ink))["chamfer_px"])

    def test_synthetic_roundtrip_and_reject_wrong_time(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            results = demo(out)
            gt, pred = out / "truth.csv", out / "prediction.csv"
            scores = evaluate(gt, pred, None, 50, out)
            cases = results["cases"]
            self.assertEqual(scores["contact"], cases["gated"]["contact"])
            self.assertEqual(scores["trajectory"], results["trajectory_px"])
            self.assertEqual(cases["continuous"]["contact"]["bridged_gaps"], 2)
            self.assertEqual(cases["gated"]["contact"]["bridged_gaps"], 0)
            self.assertGreaterEqual(cases["gated"]["contact"]["fn"], results["silent_contact_frames"])
            self.assertLess(cases["delayed_200ms"]["ink"]["iou"], cases["gated"]["ink"]["iou"])
            rows = read_labels(pred)
            rows[:, 1] += .01
            write_labels(pred, rows)
            with self.assertRaises(ValueError):
                evaluate(gt, pred, None, 50, out)
