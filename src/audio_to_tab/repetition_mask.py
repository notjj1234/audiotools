"""Gated repetition mask for a loop under a changing line.

The mask is off unless ``LeadRhythmThresholds.allow_repetition_emit`` is set.
Gates are fixed: resample to 11025 Hz, STFT n_fft 2048 and hop 512, 30 s blocks
with 1 s overlap, lags 0.25–2.0 s, autocorrelation peak at least 0.5, at least
3 periods in the block, and each part at least 0.15 of the mixture RMS.
"""

from __future__ import annotations

import numpy as np

ANALYSIS_SR = 11025
N_FFT = 2048
HOP = 512
BLOCK_SEC = 30.0
OVERLAP_SEC = 1.0
LAG_MIN_SEC = 0.25
LAG_MAX_SEC = 2.0
AC_PEAK_MIN = 0.5
MIN_PERIODS = 3
RMS_FLOOR = 0.15


def repetition_mask(stereo: np.ndarray, sr: int) -> np.ndarray | None:
    """Gain in ``[0, 1]`` for the repeating part. The other part is ``1 - gain``.

    Returns ``None`` when no block has a stable period, at least 3 periods,
    both parts above the RMS floor, and a repeating part that is more periodic
    than the varying part.
    """
    import librosa

    mono = _mono(stereo)
    if mono is None or sr <= 0 or len(mono) < N_FFT:
        return None
    n = len(mono)
    if int(sr) == ANALYSIS_SR:
        y = mono
    else:
        y = np.asarray(
            librosa.resample(mono, orig_sr=int(sr), target_sr=ANALYSIS_SR),
            dtype=np.float32,
        )
    gain_y = _mask_blocks(y)
    if gain_y is None:
        return None
    if len(gain_y) == n:
        gain = gain_y
    else:
        gain = np.interp(
            np.linspace(0.0, 1.0, n, endpoint=False),
            np.linspace(0.0, 1.0, len(gain_y), endpoint=False),
            gain_y,
        ).astype(np.float32)
    return np.clip(gain, 0.0, 1.0).astype(np.float32)


def _mono(stereo: np.ndarray) -> np.ndarray | None:
    st = np.asarray(stereo, dtype=np.float32)
    if st.ndim == 1:
        return st
    if st.ndim == 2 and st.shape[1] >= 1:
        return st.mean(axis=1).astype(np.float32)
    return None


def _mask_blocks(y: np.ndarray) -> np.ndarray | None:
    """Same block/overlap advance as ``stft_mask_render`` (30 s, 1 s overlap)."""
    import librosa

    n = len(y)
    if n < N_FFT:
        return None
    block = max(int(BLOCK_SEC * ANALYSIS_SR), N_FFT * 4)
    ov = max(int(OVERLAP_SEC * ANALYSIS_SR), HOP * 2)
    acc = np.zeros(n, dtype=np.float64)
    weight = np.zeros(n, dtype=np.float64)
    any_ok = False
    start = 0
    while start < n:
        end = min(n, start + block + ov)
        seg = y[start:end]
        gain = _block_repeating_gain(seg, librosa)
        if gain is not None:
            any_ok = True
            seg_len = end - start
            g = np.asarray(gain[:seg_len], dtype=np.float64)
            w = np.ones(seg_len, dtype=np.float64)
            if start > 0:
                fade = min(ov, seg_len)
                w[:fade] = np.linspace(0.0, 1.0, fade)
            if end < n:
                fade = min(ov, seg_len)
                w[-fade:] = np.minimum(w[-fade:], np.linspace(1.0, 0.0, fade))
            acc[start:end] += w * g
            weight[start:end] += w
        if end >= n:
            break
        start += block
    if not any_ok:
        return None
    out = np.zeros(n, dtype=np.float32)
    covered = weight > 0
    out[covered] = (acc[covered] / weight[covered]).astype(np.float32)
    return np.clip(out, 0.0, 1.0)


def _block_repeating_gain(y: np.ndarray, librosa) -> np.ndarray | None:
    y = np.asarray(y, dtype=np.float32)
    if len(y) < N_FFT:
        return None
    mag = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=HOP))
    n_frames = int(mag.shape[1])
    lag_min, lag_max = _lag_bounds(n_frames)
    if lag_min > lag_max:
        return None
    ac, lags = _frame_magnitude_autocorr(mag, lag_min, lag_max)
    if ac.size == 0 or not np.any(np.isfinite(ac)):
        return None
    peak_i = int(np.argmax(ac))
    peak = float(ac[peak_i])
    if peak < AC_PEAK_MIN:
        return None
    period = int(lags[peak_i])
    period_sec = period * HOP / float(ANALYSIS_SR)
    duration = len(y) / float(ANALYSIS_SR)
    if duration < MIN_PERIODS * period_sec:
        return None
    repeating_mag = _median_folded(mag, period)
    soft = np.clip(repeating_mag / (mag + 1e-8), 0.0, 1.0)
    power = np.square(mag, dtype=np.float64)
    frame_gain = np.sum(soft * power, axis=0) / (np.sum(power, axis=0) + 1e-12)
    gain = _frames_to_samples(np.clip(frame_gain, 0.0, 1.0), len(y))
    mix_rms = _rms(y)
    if mix_rms <= 0.0:
        return None
    repeating = gain * y
    varying = (1.0 - gain) * y
    floor = RMS_FLOOR * mix_rms
    if _rms(repeating) < floor or _rms(varying) < floor:
        return None
    if _both_parts_vary(repeating, varying, librosa):
        return None
    return gain.astype(np.float32)


def _lag_bounds(n_frames: int) -> tuple[int, int]:
    hop_sec = HOP / float(ANALYSIS_SR)
    lag_min = max(1, int(np.ceil(LAG_MIN_SEC / hop_sec - 1e-12)))
    lag_max = int(np.floor(LAG_MAX_SEC / hop_sec + 1e-12))
    lag_max = min(lag_max, n_frames - 1)
    return lag_min, lag_max


def _frame_magnitude_autocorr(
    mag: np.ndarray, lag_min: int, lag_max: int
) -> tuple[np.ndarray, np.ndarray]:
    """Mean cosine similarity of magnitude frames at each lag."""
    m = np.asarray(mag, dtype=np.float64)
    norms = np.linalg.norm(m, axis=0) + 1e-12
    lags = np.arange(lag_min, lag_max + 1)
    ac = np.empty(lags.size, dtype=np.float64)
    for i, lag in enumerate(lags):
        num = np.sum(m[:, lag:] * m[:, :-lag], axis=0)
        ac[i] = float(np.mean(num / (norms[lag:] * norms[:-lag])))
    return ac, lags


def _median_folded(mag: np.ndarray, period: int) -> np.ndarray:
    """Median magnitude of frames folded by ``period`` (the repeating background)."""
    _freq, n_frames = mag.shape
    out = np.empty(mag.shape, dtype=np.float64)
    for phase in range(period):
        idx = np.arange(phase, n_frames, period)
        out[:, idx] = np.median(mag[:, idx], axis=1)[:, None]
    return out


def _frames_to_samples(frame_gain: np.ndarray, n: int) -> np.ndarray:
    frame_gain = np.asarray(frame_gain, dtype=np.float64).reshape(-1)
    if n <= 0 or frame_gain.size == 0:
        return np.zeros(max(n, 0), dtype=np.float64)
    if frame_gain.size == 1:
        return np.full(n, float(frame_gain[0]), dtype=np.float64)
    centers = np.arange(frame_gain.size, dtype=np.float64) * HOP
    return np.interp(np.arange(n, dtype=np.float64), centers, frame_gain)


def _both_parts_vary(repeating: np.ndarray, varying: np.ndarray, librosa) -> bool:
    """True when neither part keeps a stable period, or the varying part is as periodic."""
    peak_r = _period_peak(repeating, librosa)
    peak_v = _period_peak(varying, librosa)
    if peak_r < AC_PEAK_MIN and peak_v < AC_PEAK_MIN:
        return True
    return peak_v >= peak_r


def _period_peak(y: np.ndarray, librosa) -> float:
    y = np.asarray(y, dtype=np.float32)
    if len(y) < N_FFT or _rms(y) < 1e-8:
        return 0.0
    mag = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=HOP))
    lag_min, lag_max = _lag_bounds(int(mag.shape[1]))
    if lag_min > lag_max:
        return 0.0
    ac, _lags = _frame_magnitude_autocorr(mag, lag_min, lag_max)
    if ac.size == 0 or not np.any(np.isfinite(ac)):
        return 0.0
    return float(np.max(ac))


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(np.asarray(x, dtype=np.float64))) + 1e-12))
