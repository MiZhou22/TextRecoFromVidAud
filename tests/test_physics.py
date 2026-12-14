import unittest

import numpy as np

from avhw.audio import features, on_frames
from avhw.geometry import paper_map, project, transform_points
from avhw.media import check_clocks, checked_box, sync_model


class GeometryTest(unittest.TestCase):
    def test_fixed_tip_rotating_tail(self):
        tip = np.array([[0, 0, 500], [0, 0, 500]])
        tail = tip + np.array([[0, 0, -125], [75, 0, -100]])
        k = np.diag([1000, 1000, 1])
        np.testing.assert_allclose(np.linalg.norm(tail-tip, axis=1), 125)
        np.testing.assert_array_equal(project(tip, k), 0)
        self.assertAlmostEqual(project(tail, k)[1, 0], 187.5)

    def test_same_tail_and_axis_two_possible_tips(self):
        z = np.array([400., 420.])
        tail = np.column_stack([.2*z, z*0, z])
        x = .2*z - np.sqrt(125**2 - (500-z)**2)
        tip = np.column_stack([x, z*0, z*0+500])
        k = np.diag([1000, 1000, 1])
        np.testing.assert_allclose(project(tail, k), [[200, 0], [200, 0]])
        np.testing.assert_allclose(np.linalg.norm(tail-tip, axis=1), 125)
        self.assertTrue((project(tip, k)[:, 0] < 200).all())
        self.assertGreater(np.ptp(x), 17.)

    def test_plane_calibration_and_missing(self):
        h = paper_map([[10, 20], [210, 20], [180, 170], [40, 170]], [100, 80])
        xy = transform_points([[110, 20], [180, 170], [np.nan, np.nan]], h)
        np.testing.assert_allclose(xy[:2], [[50, 0], [100, 80]], atol=1e-9)
        self.assertTrue(np.isnan(xy[2]).all())
        with self.assertRaises(ValueError):
            paper_map([[0, 0]]*4, [10, 20])

    def test_crop_must_be_bounded(self):
        for crop in (None, [0, -1, 100, 50], [10, 10, 100, 40]):
            with self.assertRaises(ValueError):
                checked_box(crop, [100, 100])


class SignalTest(unittest.TestCase):
    cfg = {"window_ms": 25, "hop_ms": 10, "mel_bins": 32, "band_hz": [1000, 6000]}

    def test_clock_and_drift(self):
        fit = sync_model([[0., .03], [10., 10.04], [20., 20.05]])
        self.assertAlmostEqual(fit["scale"], 1.001)
        self.assertAlmostEqual(fit["offset_s"], .03)
        self.assertLess(fit["max_residual_s"], 1e-12)
        self.assertAlmostEqual(sync_model([[2, 1.98]])["offset_s"], -.02)
        with self.assertRaises(ValueError):
            sync_model([[1, 2], [1, 3]])

    def test_bad_pts_and_gap(self):
        for v, a in (([0, 0], [0, .01]), ([0, .03], [0, .02])):
            with self.assertRaises(ValueError):
                check_clocks(np.array(v), np.array(a), np.array([480, 480]), 48000, 1/48000)

    def test_sine_frequency_energy_and_frame_support(self):
        x = .2*np.sin(2*np.pi*2000*np.arange(16000)/16000)
        f = features(x, 16000, .011, sync_model([[1, 1.005]]), self.cfg)
        self.assertEqual(f["mel_db"].shape, (98, 32))
        self.assertEqual(f["freq_hz"][f["stft_db"][0].argmax()], 2000)
        np.testing.assert_allclose(f["band_dbfs"], 10*np.log10(.02), atol=.01)
        self.assertAlmostEqual(f["time_s"][0], .016 + 199.5/16000)
        y = on_frames(f["time_s"], f["rms_dbfs"], [0, .5, 1.2])
        self.assertTrue(np.isnan(y[[0, 2]]).all())
        self.assertAlmostEqual(y[1], 10*np.log10(.02), places=4)

    def test_silence(self):
        f = features(np.zeros(1600), 16000, 0., sync_model([]), self.cfg)
        self.assertTrue(all(np.isfinite(x).all() for x in f.values()))
        np.testing.assert_array_equal(f["positive_flux"], 0)
        with self.assertRaises(ValueError):
            features(np.zeros(5), 16000, 0., sync_model([]), self.cfg)
