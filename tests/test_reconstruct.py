"""Synthetic invariants for shaft tracking, lag convention and displayed ink."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from avhw.common import read_json
from avhw.friction import band_levels, filter_motion, gate, lag_scan
from avhw.ink_view import paths
from avhw.reconstruct import summarize, tables
from avhw.shaft import observe, relative_plane


CFG = read_json(Path(__file__).resolve().parents[1] / "configs" / "recon_phone01.json")


class TestShaft(unittest.TestCase):
    def test_slanted_barrel_with_clip(self):
        y, x = np.indices((600, 360))
        dist = x - (145 - .1 * (y-400))
        mask = (y >= 100) & (dist >= -28) & (dist < np.where(y < 400, 54, 28))
        image = np.where(mask, 78, 185).astype(np.uint8)
        result = observe(image, CFG["shaft"])
        self.assertIsNotNone(result)
        x, y, k, width, err = result
        self.assertAlmostEqual(x, 145, delta=1.)
        self.assertAlmostEqual(y, 395, delta=2.)
        self.assertAlmostEqual(k, -.1, delta=.005)
        self.assertAlmostEqual(width, 56, delta=2.)
        self.assertLess(err, CFG["shaft"]["max_fit_rms_px"])
        self.assertIsNone(observe(np.full_like(image, 185), CFG["shaft"]))

    def test_missing_frame_splits_smoothing(self):
        times = np.array([0, .02, .03, .04, .06])
        track = np.tile([130., 380., 0., 55., .2], (5, 1))
        track[2] = np.nan
        track[3:, 0] = 200.
        xy, image = relative_plane(times, track, 0, CFG["plane"])
        np.testing.assert_allclose(image[:, 0], [130., 130., np.nan, 200., 200.])
        self.assertTrue(np.isnan(xy[2]).all())
        with self.assertRaises(ValueError):
            relative_plane(times, track * np.nan, 0, CFG["plane"])


class TestSound(unittest.TestCase):
    def test_lag_sign_and_silence(self):
        t = np.arange(0, 5, .01)
        speed = np.random.default_rng(67).uniform(0., 11., len(t)-1)
        x = np.r_[0, np.cumsum(speed*np.diff(t))]
        image = np.column_stack((x, np.zeros_like(t)))
        ta = (t[:-1]+t[1:])/2 + .065
        lag, scores = lag_scan(t, image, ta, speed, CFG["sound"])
        self.assertEqual(lag, 65)
        self.assertGreater(np.max(scores[:, 1]), .99)
        self.assertEqual(lag_scan(t, image, ta, 0*speed, CFG["sound"])[0], 0)

    def test_band_bounds(self):
        with self.assertRaises(ValueError):
            band_levels({"freq_hz": np.arange(8001)}, CFG["sound"])

    def test_veto_and_unobserved_intervals(self):
        t = np.arange(0, 1., .01)
        points = np.zeros((len(t), 2))
        points[15] = np.nan
        levels = {name: np.zeros_like(t) for name in ("broad", "high", "mid")}
        levels["high"][:] = 7.
        levels["broad"][50] = 10.
        states = gate(t, points, t, levels, CFG["sound"], 65)
        self.assertEqual(states[5], 2)
        np.testing.assert_array_equal(states[14:16], [-1, -1])
        self.assertEqual(states[43], 0)
        self.assertEqual(states[-1], -1)

    def test_motion_filter_only_removes(self):
        # The first two weak edges have no high-band anchor on their observed run.
        states = np.array([2, 2, -1, 1, 1, 0, -1, 2, 2, 1, 1, 0, 2, 0])
        t = .03*np.arange(len(states)+1)
        points = np.zeros((len(t), 2))
        points[11:, 0] = 20.
        final = filter_motion(t, points, states, CFG["fusion"])
        np.testing.assert_array_equal(final, [2, 2, -1, 0, 0, 0, -1, 2, 2, 1, 0, 0, 0, 0])
        self.assertEqual(states[10], 1)


class TestInk(unittest.TestCase):
    def test_gaps_and_csv_endpoints(self):
        times = np.array([0., .03, .06, .09, .13, .16, .20])
        pts = np.array([[0., 0.], [2., 2.], [np.nan, np.nan], [9., 5.],
                        [15., 3.], [16., 5.], [18., 6.]])
        states = np.array([2, -1, -1, 0, 1, 2])
        curves = paths(times, pts, states)
        self.assertEqual(list(curves), [0, 4, 5])
        for i, path in curves.items():
            np.testing.assert_allclose(path[[0, -1]], pts[i:i+2])
        with self.assertRaises(ValueError):
            paths(times, pts, np.ones_like(states))
        info = summarize(times, states, pts)
        self.assertEqual(info["segments"], 2)
        self.assertAlmostEqual(info["duration_s"], .10)
        with TemporaryDirectory() as temp:
            out = Path(temp)
            tables(out, times, np.zeros((7, 5)), pts, pts, CFG, states, states)
            traj = np.genfromtxt(out / "trajectory.csv", delimiter=",", names=True)
            spans = np.genfromtxt(out / "strokes.csv", delimiter=",", names=True)
            np.testing.assert_array_equal(traj["candidate_to_next"], [1, 0, 0, 0, 2, 2, 0])
            np.testing.assert_array_equal(spans["last_frame"], [1, 6])
            self.assertAlmostEqual(sum(spans["duration_s"]), info["duration_s"])


if __name__ == "__main__":
    unittest.main()
