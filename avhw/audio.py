"""Mono PCM [-1,1] -> frame-major time-frequency arrays on the video clock."""

import numpy as np
from scipy.fft import rfft, rfftfreq
from scipy.signal.windows import hann


def db(power):
    """10 log10(power / 1), clipped at -120 dB for plotting."""
    return 10 * np.log10(np.maximum(power, 1e-12))


def mel_filters(freq_hz, count):
    """[mel bands, frequency bins] triangular weights, HTK frequency scale."""
    mel_max = 2595 * np.log10(1 + freq_hz[-1] / 700)
    edges = 700 * (10**(np.linspace(0, mel_max, count + 2) / 2595) - 1)
    slopes = (freq_hz[None, :] - edges[:, None]) / np.r_[np.diff(edges), 1][:, None]
    weights = np.maximum(0, np.minimum(slopes[:-2], 1 - slopes[1:-1]))
    if count < 1 or np.any(weights.sum(axis=1) == 0):
        raise ValueError("Reduce mel_bins or increase window_ms")
    return weights.astype(np.float32)


def features(audio, fs, first_s, sync, cfg):
    """No padding. Times refer to sample-centres at (window_samples - 1)/2."""
    n = round(cfg["window_ms"] * fs / 1000)
    hop = round(cfg["hop_ms"] * fs / 1000)
    low, high = cfg["band_hz"]
    if n < 4 or hop < 1 or n > len(audio) or not (0 <= low < high <= fs / 2):
        raise ValueError("Check window_ms, hop_ms, length and band_hz against sample rate")
    x = np.lib.stride_tricks.sliding_window_view(np.asarray(audio, np.float32), n)[::hop]
    t = first_s + (np.arange(len(x)) * hop + (n - 1) / 2) / fs
    window = hann(n, sym=False).astype(np.float32)
    nfft = 1 << (n - 1).bit_length()
    freq = rfftfreq(nfft, 1 / fs)
    # One-sided power per bin sums to window-weighted mean square (Parseval).
    power = np.abs(rfft(x * window, nfft, axis=1))**2 / (nfft * float(window @ window))
    power[:, 1:-1] *= 2
    bands = (freq >= low) & (freq < high)
    if not bands.any():
        raise ValueError("No frequency bins in band_hz")
    mel = power @ mel_filters(freq, cfg["mel_bins"]).T
    norm = power / np.maximum(power.sum(axis=1, keepdims=True), 1e-12)
    flux = np.linalg.norm(np.maximum(0, np.diff(norm, axis=0, prepend=norm[:1])), axis=1)
    # Unbiasedness is not assumed. Use a zero-padded linear autocorrelation at 1 ms.
    lag = round(fs / 1000)
    if not 0 < lag < n:
        raise ValueError("Expected a window longer than 1 ms")
    centered = x - x.mean(axis=1, keepdims=True)
    corr = np.sum(centered[:, lag:] * centered[:, :-lag], axis=1)
    corr /= np.maximum(np.sum(centered**2, axis=1), 1e-12)
    return {"time_s": sync["scale"] * t + sync["offset_s"], "freq_hz": freq,
            "stft_db": db(power), "mel_db": db(mel),
            "rms_dbfs": db(np.mean(x**2, axis=1)), "band_dbfs": db(power[:, bands].sum(axis=1)),
            "centroid_hz": norm @ freq, "positive_flux": flux, "acf_1ms": corr}


def on_frames(times_s, values, video_s):
    """Interpolate scalar features, never extrapolate past the valid window centres."""
    return np.interp(video_s, times_s, values, left=np.nan, right=np.nan)
