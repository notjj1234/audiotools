"""Opt-in stem and lead/rhythm debug telemetry exporter (`DEBUG_STEM_TELEMETRY=1`).

Captures provenance/cache flags, stage timings, ITU-R BS.1770-4 LUFS and DSP
stem metrics, pairwise stem bleed estimates, lead/rhythm candidate + temporal
decision traces, Basic Pitch note/activation summaries, compact JSON waveform/
mel summaries, and Pillow PNG spectrograms into a redacted, size-capped ZIP
bundle (``debug_telemetry_bundle.zip``).

When ``DEBUG_STEM_TELEMETRY`` is unset or false, helpers do nothing.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import logging
import math
import os
import platform
import re
import shutil
import sys
import tempfile
import time
import zipfile
from collections.abc import Mapping
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import soundfile as sf

logger = logging.getLogger(__name__)

DEBUG_TELEMETRY_ENV = "DEBUG_STEM_TELEMETRY"
DEBUG_TELEMETRY_MAX_BYTES_ENV = "DEBUG_STEM_TELEMETRY_MAX_BYTES"
BUNDLE_FILENAME = "debug_telemetry_bundle.zip"
BUNDLE_SCHEMA_VERSION = "1.2"
DEFAULT_MAX_BYTES = 8_000_000
MIN_MAX_BYTES = 256_000
MAX_MAX_BYTES = 20_000_000
MAX_ANALYSIS_SECONDS = 900.0

_TRUTHY = frozenset({"1", "true", "yes", "on"})
_STEM_KEY_ORDER = (
    "vocals",
    "drums",
    "bass",
    "guitar",
    "lead_guitar",
    "rhythm_guitar",
    "piano",
    "other",
    "metronome",
)

# ITU-R BS.1770-4 K-weighting biquad coefficients at 48,000 Hz.
_K_STAGE1_B = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285], dtype=np.float64)
_K_STAGE1_A = np.array([1.0, -1.69065929318241, 0.73248077421585], dtype=np.float64)
_K_STAGE2_B = np.array([1.0, -2.0, 1.0], dtype=np.float64)
_K_STAGE2_A = np.array([1.0, -1.99004745483398, 0.99007225036621], dtype=np.float64)

_ABS_USER_PATH_RE = re.compile(
    r"(?:/Users/[^/\s\"']+|/home/[^/\s\"']+|[A-Za-z]:\\Users\\[^\\\s\"']+)(?:[/\\][^\s\"']*)*"
)
_ABS_TMP_PATH_RE = re.compile(r"(?:/var/folders/[^\s\"']+|/tmp/[^\s\"']+)")
_QUERY_SECRET_RE = re.compile(r"([?&](?:token|key|access_token|secret|sig|uid)=)[^&\s\"']+", re.IGNORECASE)
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)
_KV_SECRET_RE = re.compile(r"((?:password|secret|api_key|token)\s*=\s*)[^\s,;\"']+", re.IGNORECASE)


def is_stem_telemetry_enabled() -> bool:
    """Return True only when ``DEBUG_STEM_TELEMETRY`` is explicitly enabled."""
    raw = os.environ.get(DEBUG_TELEMETRY_ENV, "")
    return raw.strip().lower() in _TRUTHY


def debug_telemetry_max_bytes() -> int:
    """Configured ZIP size cap clamped to [256 KB, 20 MB]."""
    raw = os.environ.get(DEBUG_TELEMETRY_MAX_BYTES_ENV, "").strip()
    if not raw:
        return DEFAULT_MAX_BYTES
    try:
        parsed = int(raw)
    except ValueError:
        return DEFAULT_MAX_BYTES
    return max(MIN_MAX_BYTES, min(MAX_MAX_BYTES, parsed))


def redact_path_str(value: str | Path | None) -> str:
    """Replace absolute local/home paths with ``<redacted>/<basename>``."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    name = Path(text.replace("\\", "/")).name
    if text.startswith(("/", "\\")) or (len(text) >= 2 and text[1] == ":"):
        return f"<redacted>/{name}" if name else "<redacted>"
    return text


def redact_text(text: str) -> str:
    """Strip sensitive local paths, tokens, and credentials from strings."""
    if not text:
        return text

    def _replace_path(match: re.Match[str]) -> str:
        raw = match.group(0)
        base = Path(raw.replace("\\", "/")).name
        return f"<redacted>/{base}" if base else "<redacted>"

    out = _ABS_USER_PATH_RE.sub(_replace_path, text)
    out = _ABS_TMP_PATH_RE.sub(_replace_path, out)
    out = _QUERY_SECRET_RE.sub(r"\1<redacted>", out)
    out = _BEARER_RE.sub(r"\1<redacted>", out)
    out = _KV_SECRET_RE.sub(r"\1<redacted>", out)
    return out


def sanitize_json_value(obj: Any) -> Any:
    """Recursively make ``obj`` strict-JSON safe (no NaN/Inf/numpy, redacted strings)."""
    if obj is None or isinstance(obj, bool):
        return obj
    if isinstance(obj, Path):
        return redact_path_str(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return val if math.isfinite(val) else None
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, np.ndarray):
        return sanitize_json_value(obj.tolist())
    if is_dataclass(obj) and not isinstance(obj, type):
        return sanitize_json_value(asdict(obj))
    if isinstance(obj, dict):
        return {str(k): sanitize_json_value(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [sanitize_json_value(v) for v in obj]
    return redact_text(str(obj))


def _sha256_prefix(path: Path | None, length: int = 16) -> str | None:
    if path is None or not Path(path).is_file():
        return None
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()[:length]


def _load_audio_2d(path: Path, max_seconds: float | None = MAX_ANALYSIS_SECONDS) -> tuple[np.ndarray, int]:
    """Read audio as ``(frames, channels)`` float32, bounded for telemetry."""
    with sf.SoundFile(str(path)) as sf_file:
        sr = int(sf_file.samplerate)
        total_frames = int(sf_file.frames)
        if max_seconds is not None and max_seconds > 0 and sr > 0:
            cap = min(total_frames, int(max_seconds * sr))
        else:
            cap = total_frames
        data = sf_file.read(frames=cap, dtype="float32", always_2d=True)
    return np.asarray(data, dtype=np.float32), sr


def integrated_lufs(audio: np.ndarray, sr: int) -> float | None:
    """Compute ITU-R BS.1770-4 integrated loudness (LUFS).

    Returns ``None`` when the signal is shorter than a single 400 ms gating
    block or below the absolute -70 LUFS floor.
    """
    from scipy.signal import lfilter, resample_poly

    if sr <= 0:
        return None
    st = np.asarray(audio, dtype=np.float64)
    if st.ndim == 1:
        st = st.reshape(-1, 1)
    elif st.shape[1] > 2:
        st = st[:, :2]
    if st.shape[0] == 0 or not np.all(np.isfinite(st)):
        return None

    target_sr = 48_000
    if sr != target_sr:
        gcd = math.gcd(int(sr), target_sr)
        up = target_sr // gcd
        down = int(sr) // gcd
        st = np.column_stack(
            [resample_poly(st[:, ch], up, down) for ch in range(st.shape[1])]
        )

    block_len = int(0.4 * target_sr)  # 19,200 samples
    hop_len = int(0.1 * target_sr)  # 4,800 samples
    if len(st) < block_len:
        return None

    y1 = lfilter(_K_STAGE1_B, _K_STAGE1_A, st, axis=0)
    y2 = lfilter(_K_STAGE2_B, _K_STAGE2_A, y1, axis=0)
    sq = y2 * y2

    n_blocks = 1 + (len(sq) - block_len) // hop_len
    if n_blocks <= 0:
        return None
    csum = np.vstack([np.zeros((1, sq.shape[1]), dtype=np.float64), np.cumsum(sq, axis=0)])
    starts = np.arange(n_blocks, dtype=np.int64) * hop_len
    ends = starts + block_len
    block_ms = (csum[ends] - csum[starts]) / float(block_len)
    z = np.sum(block_ms, axis=1)  # G_i = 1.0 for L/R in stereo/mono

    valid = z > 1e-12
    if not np.any(valid):
        return None
    block_lufs = np.full(z.shape, -np.inf, dtype=np.float64)
    block_lufs[valid] = -0.691 + 10.0 * np.log10(z[valid])

    abs_mask = block_lufs > -70.0
    if not np.any(abs_mask):
        return None
    z_abs_mean = float(np.mean(z[abs_mask]))
    if z_abs_mean <= 0.0:
        return None
    gamma_r = (-0.691 + 10.0 * math.log10(z_abs_mean)) - 10.0

    rel_mask = abs_mask & (block_lufs > gamma_r)
    if not np.any(rel_mask):
        return None
    z_final = float(np.mean(z[rel_mask]))
    if z_final <= 0.0:
        return None
    return round(-0.691 + 10.0 * math.log10(z_final), 2)


def _resample_mono_11k(mono: np.ndarray, sr: int, target_sr: int = 11025) -> np.ndarray:
    import librosa

    m = np.asarray(mono, dtype=np.float32).reshape(-1)
    if sr == target_sr or sr <= 0 or m.size < 16:
        return m
    return np.asarray(librosa.resample(m, orig_sr=sr, target_sr=target_sr), dtype=np.float32)


def _stereo_metrics(st: np.ndarray) -> dict[str, Any]:
    if st.shape[1] < 2 or st.shape[0] < 16:
        return {
            "corr_lr": 1.0,
            "lr_balance_ratio": 1.0,
            "side_to_mid_ratio": 0.0,
            "pan_centroid": 0.0,
            "pan_spread": 0.0,
        }
    left = st[:, 0].astype(np.float64)
    right = st[:, 1].astype(np.float64)
    rms_l = float(np.sqrt(np.mean(left * left) + 1e-12))
    rms_r = float(np.sqrt(np.mean(right * right) + 1e-12))
    balance = min(rms_l, rms_r) / max(rms_l, rms_r, 1e-12)
    if np.std(left) < 1e-8 or np.std(right) < 1e-8:
        corr = 1.0 if abs(rms_l - rms_r) < 1e-7 else 0.0
    else:
        raw_corr = float(np.corrcoef(left, right)[0, 1])
        corr = raw_corr if math.isfinite(raw_corr) else 0.0
    mid = 0.5 * (left + right)
    side = 0.5 * (left - right)
    rms_mid = float(np.sqrt(np.mean(mid * mid) + 1e-12))
    rms_side = float(np.sqrt(np.mean(side * side) + 1e-12))
    side_mid = rms_side / max(rms_mid, 1e-9)

    win = min(len(left), 4096)
    pan_centroid = 0.0
    pan_spread = 0.0
    if win >= 256:
        spec_l = np.fft.rfft(left[:win] * np.hanning(win))
        spec_r = np.fft.rfft(right[:win] * np.hanning(win))
        mag_l = np.abs(spec_l)
        mag_r = np.abs(spec_r)
        energy = mag_l * mag_l + mag_r * mag_r
        keep = energy > (float(np.max(energy)) * 1e-4 if energy.size else 0.0)
        if np.any(keep):
            pan = (mag_l[keep] - mag_r[keep]) / (mag_l[keep] + mag_r[keep] + 1e-9)
            w = energy[keep]
            wsum = float(np.sum(w)) + 1e-12
            pan_centroid = float(np.sum(pan * w) / wsum)
            pan_spread = 2.0 * float(np.sum(np.abs(pan - pan_centroid) * w) / wsum)
    return {
        "corr_lr": round(corr, 4),
        "lr_balance_ratio": round(balance, 4),
        "side_to_mid_ratio": round(side_mid, 4),
        "pan_centroid": round(pan_centroid, 4),
        "pan_spread": round(pan_spread, 4),
    }


def _spectral_metrics(mono: np.ndarray, sr: int) -> dict[str, Any]:
    import librosa

    x = np.asarray(mono, dtype=np.float32).reshape(-1)
    if x.size < 256 or sr <= 0:
        return {
            "spectral_bands": {},
            "spectral_centroid_hz": 0.0,
            "guitar_band_centroid_hz": 0.0,
            "onset_density_per_sec": 0.0,
            "zero_crossing_rate": 0.0,
        }
    n_fft = 2048
    hop = 512
    stft_mag = np.abs(librosa.stft(x, n_fft=n_fft, hop_length=hop))
    power_mean = np.mean(stft_mag * stft_mag, axis=1)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    total_pow = float(np.sum(power_mean)) + 1e-12

    def _share(lo: float, hi: float | None) -> float:
        mask = freqs >= lo if hi is None else (freqs >= lo) & (freqs < hi)
        return round(float(np.sum(power_mean[mask]) / total_pow), 4)

    bands = {
        "sub_0_80hz": _share(0.0, 80.0),
        "low_80_250hz": _share(80.0, 250.0),
        "low_mid_250_950hz": _share(250.0, 950.0),
        "lead_mid_950_3400hz": _share(950.0, 3400.0),
        "high_3400_8000hz": _share(3400.0, 8000.0),
        "air_8000_plus_hz": _share(8000.0, None),
    }

    mag_mean = np.mean(stft_mag, axis=1)
    cent = float(np.sum(freqs * mag_mean) / (np.sum(mag_mean) + 1e-12))
    g_mask = (freqs >= 80.0) & (freqs <= 3600.0)
    g_cent = (
        float(np.sum(freqs[g_mask] * mag_mean[g_mask]) / (np.sum(mag_mean[g_mask]) + 1e-12))
        if np.any(g_mask)
        else cent
    )

    y11 = _resample_mono_11k(x, sr, 11025)
    onset_rate = 0.0
    if y11.size >= 1024:
        onsets = librosa.onset.onset_detect(y=y11, sr=11025, hop_length=256)
        dur_s = max(float(y11.size) / 11025.0, 1e-6)
        onset_rate = float(len(onsets)) / dur_s

    zcr = float(np.mean(librosa.feature.zero_crossing_rate(y=x, frame_length=1024, hop_length=512)))
    return {
        "spectral_bands": bands,
        "spectral_centroid_hz": round(cent, 1),
        "guitar_band_centroid_hz": round(g_cent, 1),
        "onset_density_per_sec": round(onset_rate, 3),
        "zero_crossing_rate": round(zcr, 4),
    }


def compute_stem_metrics(
    path: Path,
    *,
    max_seconds: float | None = MAX_ANALYSIS_SECONDS,
) -> tuple[dict[str, Any], np.ndarray, int]:
    """Compute time, loudness, stereo, and spectral metrics for an audio file.

    Returns ``(metrics_dict, loaded_stereo_float32, sample_rate)``.
    """
    st, sr = _load_audio_2d(Path(path), max_seconds=max_seconds)
    has_non_finite = bool(not np.all(np.isfinite(st))) if st.size else False
    clean = np.nan_to_num(st, nan=0.0, posinf=0.0, neginf=0.0) if has_non_finite else st
    mono = clean.mean(axis=1).astype(np.float32) if clean.size else np.zeros(0, dtype=np.float32)

    rms = float(np.sqrt(np.mean(np.square(mono, dtype=np.float64)))) if mono.size else 0.0
    peak = float(np.max(np.abs(clean))) if clean.size else 0.0
    rms_dbfs = round(20.0 * math.log10(max(rms, 1e-12)), 2)
    peak_dbfs = round(20.0 * math.log10(max(peak, 1e-12)), 2)
    crest_db = round(20.0 * math.log10((peak + 1e-12) / (rms + 1e-12)), 2) if rms > 1e-10 else 0.0
    dc_offset = round(float(np.mean(mono)), 6) if mono.size else 0.0
    clipping_fraction = round(float(np.mean(np.abs(clean) >= 0.999)), 6) if clean.size else 0.0

    is_silent = bool(rms_dbfs < -60.0 or mono.size == 0)
    lufs = None if is_silent else integrated_lufs(clean, sr)

    metrics = {
        "file_name": Path(path).name,
        "sha256_16": _sha256_prefix(Path(path)),
        "sample_rate": int(sr),
        "channels": int(clean.shape[1]) if clean.ndim == 2 else 1,
        "frames": int(clean.shape[0]),
        "duration_sec": round(float(clean.shape[0]) / float(max(sr, 1)), 3),
        "rms_dbfs": rms_dbfs,
        "peak_dbfs": peak_dbfs,
        "crest_factor_db": crest_db,
        "integrated_lufs": lufs,
        "dc_offset": dc_offset,
        "clipping_fraction": clipping_fraction,
        "is_silent": is_silent,
        "contains_nan_or_inf": has_non_finite,
        "stereo": _stereo_metrics(clean),
        **_spectral_metrics(mono, sr),
    }
    return metrics, clean, sr


def compute_pairwise_bleed(stems_mono_11k: dict[str, np.ndarray]) -> dict[str, dict[str, float]]:
    """Estimate spectral overlap & 50 ms RMS-envelope correlation across stems."""
    names = [n for n, y in stems_mono_11k.items() if y.size >= 512]
    if len(names) < 2:
        return {}

    mags: dict[str, np.ndarray] = {}
    envs: dict[str, np.ndarray] = {}
    hop = 551  # ~50 ms at 11025 Hz
    min_len = min(len(stems_mono_11k[n]) for n in names)
    for n in names:
        y = stems_mono_11k[n][:min_len]
        mags[n] = np.abs(np.fft.rfft(y))
        n_frames = max(1, min_len // hop)
        trimmed = y[: n_frames * hop].reshape(n_frames, hop)
        envs[n] = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)

    out: dict[str, dict[str, float]] = {}
    for target in names:
        target_mag = mags[target]
        target_denom = float(np.sum(target_mag)) + 1e-12
        target_env = envs[target]
        per_other: dict[str, float] = {}
        for other in names:
            if other == target:
                continue
            overlap = float(np.sum(np.minimum(target_mag, mags[other])) / target_denom)
            per_other[f"{other}_spectral_overlap"] = round(overlap, 4)
            if target_env.size >= 4 and np.std(target_env) > 1e-8 and np.std(envs[other]) > 1e-8:
                c = float(np.corrcoef(target_env, envs[other])[0, 1])
                per_other[f"{other}_env_corr"] = round(c if math.isfinite(c) else 0.0, 4)
            else:
                per_other[f"{other}_env_corr"] = 0.0
        out[target] = per_other
    return out


def compute_waveform_and_mel_summary(
    stereo: np.ndarray,
    sr: int,
    *,
    waveform_bins: int = 128,
    mel_bins: int = 32,
    mel_frames: int = 64,
    stereo_windows: int = 64,
) -> dict[str, Any]:
    """Build LLM-readable downsampled waveform, 32x64 mel matrix, and pan timeline."""
    import librosa

    st = np.asarray(stereo, dtype=np.float32)
    if st.ndim == 1:
        st = np.column_stack([st, st])
    n = int(st.shape[0])
    dur = float(n) / float(max(sr, 1))
    mono = st.mean(axis=1).astype(np.float32) if n else np.zeros(0, dtype=np.float32)

    # Waveform envelope (min/max/rms in `waveform_bins` uniform chunks).
    wf_out: list[dict[str, float]] = []
    if n > 0:
        edges = np.linspace(0, n, min(waveform_bins, n) + 1, dtype=int)
        for i in range(len(edges) - 1):
            a, b = int(edges[i]), int(edges[i + 1])
            seg = mono[a:b]
            if seg.size == 0:
                continue
            wf_out.append(
                {
                    "t_sec": round((0.5 * (a + b)) / max(sr, 1), 3),
                    "min": round(float(np.min(seg)), 4),
                    "max": round(float(np.max(seg)), 4),
                    "rms": round(float(np.sqrt(np.mean(seg * seg))), 4),
                }
            )

    # 32-band x 64-frame mel spectrogram in dB relative to peak.
    y11 = _resample_mono_11k(mono, sr, 11025)
    mel_matrix: list[list[float]] = []
    mel_stats: dict[str, float] = {"min_db": -80.0, "max_db": 0.0, "mean_db": -80.0, "std_db": 0.0}
    if y11.size >= 512:
        s_mel = librosa.feature.melspectrogram(
            y=y11,
            sr=11025,
            n_fft=1024,
            hop_length=256,
            n_mels=mel_bins,
            fmin=60.0,
            fmax=min(5500.0, 11025.0 * 0.49),
        )
        s_db = librosa.power_to_db(np.maximum(s_mel, 1e-12), ref=np.max, top_db=80.0)
        mel_stats = {
            "min_db": round(float(np.min(s_db)), 2),
            "max_db": round(float(np.max(s_db)), 2),
            "mean_db": round(float(np.mean(s_db)), 2),
            "std_db": round(float(np.std(s_db)), 2),
        }
        cols = s_db.shape[1]
        col_edges = np.linspace(0, cols, min(mel_frames, cols) + 1, dtype=int)
        ds_cols = []
        for i in range(len(col_edges) - 1):
            c0, c1 = int(col_edges[i]), max(int(col_edges[i]) + 1, int(col_edges[i + 1]))
            ds_cols.append(np.round(np.mean(s_db[:, c0:c1], axis=1), 1))
        if ds_cols:
            mel_matrix = np.column_stack(ds_cols).tolist()

    # Stereo / pan timeline.
    pan_timeline: list[dict[str, float]] = []
    if n >= 64 and st.shape[1] >= 2:
        edges = np.linspace(0, n, min(stereo_windows, max(1, n // 64)) + 1, dtype=int)
        for i in range(len(edges) - 1):
            a, b = int(edges[i]), int(edges[i + 1])
            if b - a < 16:
                continue
            l_seg = st[a:b, 0].astype(np.float64)
            r_seg = st[a:b, 1].astype(np.float64)
            rl = float(np.sqrt(np.mean(l_seg * l_seg) + 1e-12))
            rr = float(np.sqrt(np.mean(r_seg * r_seg) + 1e-12))
            mid = 0.5 * (l_seg + r_seg)
            side = 0.5 * (l_seg - r_seg)
            rmid = float(np.sqrt(np.mean(mid * mid) + 1e-12))
            rside = float(np.sqrt(np.mean(side * side) + 1e-12))
            if np.std(l_seg) > 1e-7 and np.std(r_seg) > 1e-7:
                c = float(np.corrcoef(l_seg, r_seg)[0, 1])
                corr = c if math.isfinite(c) else 0.0
            else:
                corr = 1.0
            pan_idx = (rl - rr) / (rl + rr + 1e-12)
            pan_timeline.append(
                {
                    "t_sec": round((0.5 * (a + b)) / max(sr, 1), 3),
                    "corr_lr": round(corr, 4),
                    "pan_index": round(pan_idx, 4),
                    "side_mid_ratio": round(rside / max(rmid, 1e-9), 4),
                }
            )

    return {
        "duration_sec": round(dur, 3),
        "waveform_envelope": wf_out,
        "mel_summary": {
            "n_mels": mel_bins,
            "n_frames_returned": len(mel_matrix[0]) if mel_matrix else 0,
            "fmin_hz": 60.0,
            "fmax_hz": min(5500.0, 11025.0 * 0.49),
            "stats": mel_stats,
            "matrix_db": mel_matrix,
        },
        "stereo_pan_timeline": pan_timeline,
    }


def _inferno_lut() -> np.ndarray:
    """256x3 uint8 colormap approximating perceptually uniform inferno."""
    anchors_x = np.array([0, 64, 128, 192, 255], dtype=np.float64)
    anchors_rgb = np.array(
        [
            [12, 10, 22],
            [86, 20, 110],
            [187, 55, 84],
            [246, 140, 35],
            [252, 255, 164],
        ],
        dtype=np.float64,
    )
    x = np.arange(256, dtype=np.float64)
    cols = [np.interp(x, anchors_x, anchors_rgb[:, c]) for c in range(3)]
    return np.clip(np.column_stack(cols), 0, 255).astype(np.uint8)


_LUT = _inferno_lut()


def _mel_png_bytes(
    mono: np.ndarray,
    sr: int,
    *,
    width: int = 640,
    height: int = 200,
    n_mels: int = 64,
) -> bytes:
    import librosa
    from PIL import Image

    y11 = _resample_mono_11k(mono, sr, 11025)
    if y11.size < 512:
        img = Image.new("RGB", (width, height), (20, 20, 24))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    s_mel = librosa.feature.melspectrogram(
        y=y11, sr=11025, n_fft=1024, hop_length=256, n_mels=n_mels, fmin=60.0, fmax=5400.0
    )
    s_db = librosa.power_to_db(np.maximum(s_mel, 1e-12), ref=np.max, top_db=80.0)
    norm = np.clip((s_db + 80.0) / 80.0, 0.0, 1.0)
    idx = np.clip((norm * 255.0).astype(np.int32), 0, 255)
    rgb = _LUT[idx][::-1]  # flip so low freqs sit at bottom
    img = Image.fromarray(rgb, mode="RGB").resize((width, height), Image.Resampling.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _waveform_roles_png_bytes(
    guitar_st: np.ndarray,
    sr: int,
    lead_rhythm_trace: dict[str, Any] | None,
    *,
    width: int = 800,
    height: int = 220,
) -> bytes:
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (width, height), (20, 20, 22))
    draw = ImageDraw.Draw(img)
    dur = float(len(guitar_st)) / float(max(sr, 1)) if len(guitar_st) else 0.0

    # Shaded temporal lead/rhythm spans if present.
    temporal = (lead_rhythm_trace or {}).get("temporal_trace") or {}
    segs = temporal.get("segments") or []
    if dur > 0 and segs:
        for seg in segs:
            x0 = int(max(0.0, min(1.0, float(seg.get("start", 0.0)) / dur)) * width)
            x1 = int(max(0.0, min(1.0, float(seg.get("end", 0.0)) / dur)) * width)
            fill = (68, 48, 22) if seg.get("role") == "lead" else (28, 36, 48)
            if x1 > x0:
                draw.rectangle([x0, 0, x1, height - 1], fill=fill)

    mid_y = height // 2
    draw.line([(0, mid_y), (width - 1, mid_y)], fill=(65, 65, 72), width=1)
    if len(guitar_st) > 0:
        mono = guitar_st.mean(axis=1)
        peak_global = max(float(np.max(np.abs(mono))), 1e-6)
        edges = np.linspace(0, len(mono), width + 1, dtype=int)
        half_h = height * 0.42
        for px in range(width):
            a, b = int(edges[px]), int(edges[px + 1])
            if b <= a:
                continue
            seg = mono[a:b]
            lo = float(np.min(seg)) / peak_global
            hi = float(np.max(seg)) / peak_global
            y0 = int(mid_y - hi * half_h)
            y1 = int(mid_y - lo * half_h)
            draw.line([(px, y0), (px, y1)], fill=(246, 173, 73), width=1)

    # Overlay temporal window lead-score curve if available.
    timeline = temporal.get("window_timeline") or []
    if dur > 0 and len(timeline) >= 2:
        scores = [float(w.get("score", 0.0)) for w in timeline if w.get("score") is not None]
        if scores:
            s_min, s_max = min(scores), max(scores)
            span = max(s_max - s_min, 1e-6)
            pts = []
            for w in timeline:
                if w.get("score") is None:
                    continue
                x = int(max(0.0, min(1.0, float(w.get("t_sec", 0.0)) / dur)) * (width - 1))
                norm_s = (float(w["score"]) - s_min) / span
                y = int((1.0 - norm_s) * (height - 20) + 10)
                pts.append((x, y))
            if len(pts) >= 2:
                draw.line(pts, fill=(90, 210, 250), width=2)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _stacked_mel_png_bytes(
    panels: list[tuple[str, np.ndarray, int]],
    *,
    width: int = 640,
    strip_height: int = 84,
) -> bytes:
    from PIL import Image, ImageDraw

    if not panels:
        img = Image.new("RGB", (width, 120), (20, 20, 24))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    pad = 4
    total_h = len(panels) * (strip_height + pad) - pad
    canvas = Image.new("RGB", (width, total_h), (16, 16, 18))
    draw = ImageDraw.Draw(canvas)
    for idx, (label, audio, sr) in enumerate(panels):
        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        strip_bytes = _mel_png_bytes(mono, sr, width=width, height=strip_height, n_mels=48)
        strip_img = Image.open(io.BytesIO(strip_bytes))
        y0 = idx * (strip_height + pad)
        canvas.paste(strip_img, (0, y0))
        draw.rectangle([4, y0 + 4, 10 + 7 * len(label), y0 + 20], fill=(16, 16, 18))
        draw.text((7, y0 + 6), label, fill=(245, 245, 247))
    buf = io.BytesIO()
    canvas.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_debug_visuals(
    loaded_stems: dict[str, tuple[np.ndarray, int]],
    lead_rhythm_trace: dict[str, Any] | None,
) -> dict[str, bytes]:
    """Render compact Pillow PNG visuals for an AI/engineer to inspect shapes."""
    visuals: dict[str, bytes] = {}
    if "guitar" in loaded_stems:
        g_st, g_sr = loaded_stems["guitar"]
        visuals["visuals/guitar_waveform_and_roles.png"] = _waveform_roles_png_bytes(
            g_st, g_sr, lead_rhythm_trace
        )
        visuals["visuals/guitar_mel_spectrogram.png"] = _mel_png_bytes(
            g_st.mean(axis=1), g_sr
        )

    overview_panels = [
        (name, loaded_stems[name][0], loaded_stems[name][1])
        for name in ("bass", "drums", "guitar", "vocals")
        if name in loaded_stems
    ]
    if overview_panels:
        visuals["visuals/stems_overview_mel.png"] = _stacked_mel_png_bytes(overview_panels)

    if "lead_guitar" in loaded_stems and "rhythm_guitar" in loaded_stems:
        lr_panels: list[tuple[str, np.ndarray, int]] = []
        if "guitar" in loaded_stems:
            lr_panels.append(("guitar", *loaded_stems["guitar"]))
        lr_panels.extend(
            [
                ("lead_guitar", *loaded_stems["lead_guitar"]),
                ("rhythm_guitar", *loaded_stems["rhythm_guitar"]),
            ]
        )
        visuals["visuals/lead_rhythm_comparison.png"] = _stacked_mel_png_bytes(
            lr_panels, strip_height=96
        )
    return visuals


def _json_bytes(obj: Any) -> bytes:
    cleaned = sanitize_json_value(obj)
    return (json.dumps(cleaned, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _extract_model_metadata(config: Any) -> dict[str, Any]:
    if config is None:
        return {}
    if is_dataclass(config) and not isinstance(config, type):
        raw = asdict(config)
    elif isinstance(config, dict):
        raw = dict(config)
    else:
        return {}
    # Keep serializable fields; thresholds dataclass converted cleanly.
    raw.pop("lead_rhythm_thresholds", None)
    return sanitize_json_value(raw)


def _checkpoint_provenance(config: Any) -> dict[str, Any]:
    model_id = str(getattr(config, "model", None) or (config.get("model") if isinstance(config, dict) else "") or "htdemucs_6s")
    guitar_ckpt = getattr(config, "guitar_checkpoint", None) if config is not None else None
    if isinstance(config, dict):
        guitar_ckpt = config.get("guitar_checkpoint")
    return {
        "stage1_model": model_id,
        "guitar_checkpoint": guitar_ckpt,
        "guitar_refine_enabled": bool(getattr(config, "guitar_refine", False) if not isinstance(config, dict) else config.get("guitar_refine", False)),
        "two_pass_enabled": bool(getattr(config, "two_pass", False) if not isinstance(config, dict) else config.get("two_pass", False)),
        "guitar_ensemble_enabled": bool(getattr(config, "guitar_ensemble", False) if not isinstance(config, dict) else config.get("guitar_ensemble", False)),
        "checkpoint_sha256_pins": "enforced_for_downloaded_weights",
    }


def _compact_analysis_excerpt(analysis_path: Path) -> dict[str, Any] | None:
    if not analysis_path.is_file():
        return None
    raw = _read_json_safe(analysis_path)
    if not raw:
        return None
    chords = raw.get("chords") if isinstance(raw.get("chords"), list) else []
    confs = [
        float(c["confidence"])
        for c in chords
        if isinstance(c, dict) and isinstance(c.get("confidence"), (int, float))
    ]
    beats = raw.get("beats") if isinstance(raw.get("beats"), list) else []
    downbeats = raw.get("downbeats") if isinstance(raw.get("downbeats"), list) else []
    lyrics = raw.get("lyrics") if isinstance(raw.get("lyrics"), list) else []
    sections = raw.get("sections") if isinstance(raw.get("sections"), list) else []
    out: dict[str, Any] = {
        "schema_version": raw.get("schema_version"),
        "duration_sec": raw.get("duration_sec"),
        "bpm": raw.get("bpm"),
        "bpm_confidence": raw.get("bpm_confidence"),
        "key": raw.get("key"),
        "key_confidence": raw.get("key_confidence"),
        "beats_per_measure": raw.get("beats_per_measure"),
        "beat_count": len(beats),
        "downbeat_count": len(downbeats),
        "chord_count": len(chords),
        "chord_confidence_mean": round(sum(confs) / len(confs), 4) if confs else None,
        "chord_confidence_p10": round(float(np.percentile(confs, 10)), 4) if confs else None,
        "section_count": len(sections),
        "sections": sections[:24],
        "lyric_line_count": len(lyrics),
        "lyrics_language": raw.get("lyrics_language"),
        "models": raw.get("models"),
        "warnings": raw.get("warnings"),
        "chords_first_32": chords[:32],
        "beats_first_32": beats[:32],
        "lyrics_first_16": [
            {"start": ln.get("start"), "end": ln.get("end"), "text": ln.get("text")}
            for ln in lyrics[:16]
            if isinstance(ln, dict)
        ],
    }
    return sanitize_json_value(out)


def _compact_tab_summary(run_dir: Path) -> dict[str, Any] | None:
    tab_dir = run_dir / "tab"
    if not tab_dir.is_dir():
        return None
    tab_json = _read_json_safe(tab_dir / "tab.json")
    measures = tab_json.get("measures") if isinstance(tab_json.get("measures"), list) else []
    note_count = 0
    for m in measures:
        if isinstance(m, dict) and isinstance(m.get("events"), list):
            note_count += len(m["events"])
    summary = {
        "has_pdf": (tab_dir / "transcription.pdf").is_file(),
        "has_midi": (tab_dir / "transcription.mid").is_file(),
        "has_ascii_tab": (tab_dir / "transcription.tab").is_file(),
        "has_tab_json": (tab_dir / "tab.json").is_file(),
        "tuning": tab_json.get("tuning"),
        "capo": tab_json.get("capo"),
        "measure_count": len(measures),
        "event_count": note_count,
        "measures_first_16": measures[:16],
    }
    return sanitize_json_value(summary)


def _collect_raw_diagnostics(out_dir: Path, artifacts: dict[str, Any]) -> dict[str, Any]:
    raw: dict[str, Any] = {}
    known_files = (
        "meta.json",
        "guitar_split_diagnostics.json",
        "guitar_stem_quality.json",
        "bass_bleed_diagnostics.json",
        "low_end_recovery_diagnostics.json",
        "fold_other_diagnostics.json",
        "bleed_gate_diagnostics.json",
        "ensemble_guitar_diagnostics.json",
        "stem_presence.json",
        "metronome_diagnostics.json",
        "analysis_diagnostics.json",
        "project.json",
        "studio.json",
    )
    seen_names: set[str] = set()
    for fname in known_files:
        p = out_dir / fname
        if p.is_file():
            seen_names.add(fname)
            try:
                raw[fname] = sanitize_json_value(json.loads(p.read_text(encoding="utf-8")))
            except Exception as exc:
                raw[fname] = {"parse_error": redact_text(str(exc))}

    for key, val in (artifacts or {}).items():
        if not val or not key.endswith("_diagnostics"):
            continue
        p = Path(val)
        if p.is_file() and p.name not in seen_names:
            seen_names.add(p.name)
            try:
                raw[p.name] = sanitize_json_value(json.loads(p.read_text(encoding="utf-8")))
            except Exception as exc:
                raw[p.name] = {"parse_error": redact_text(str(exc))}

    if analysis_ex := _compact_analysis_excerpt(out_dir / "analysis.json"):
        raw["analysis_excerpt.json"] = analysis_ex
    if tab_sum := _compact_tab_summary(out_dir):
        raw["tab_summary.json"] = tab_sum
    return raw


def _write_zip_payload(zip_path: Path, entries: dict[str, bytes]) -> int:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = zip_path.with_name(zip_path.name + ".tmp")
    with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for arcname, payload in entries.items():
            zf.writestr(arcname, payload)
    os.replace(tmp_path, zip_path)
    return zip_path.stat().st_size


def _backend_availability_flags() -> dict[str, Any]:
    flags: dict[str, Any] = {}
    with contextlib.suppress(Exception):
        from audio_to_tab.separate import guitar_ft_weights_cached, is_demucs_available

        flags["demucs"] = bool(is_demucs_available())
        flags["guitar_ft_cached"] = bool(guitar_ft_weights_cached())
    with contextlib.suppress(Exception):
        from audio_to_tab.roformer import is_guitar_refine_available, is_roformer_backend_available

        flags["roformer"] = bool(is_roformer_backend_available())
        flags["guitar_refine"] = bool(is_guitar_refine_available())
    with contextlib.suppress(Exception):
        from audio_to_tab.scnet import is_scnet_available

        flags["scnet"] = bool(is_scnet_available())
    with contextlib.suppress(Exception):
        from audio_to_tab.transcribe import basic_pitch_model_path

        bp_path = Path(str(basic_pitch_model_path()))
        flags["basic_pitch_model"] = bp_path.name
    with contextlib.suppress(Exception):
        from audio_to_tab.lyrics import default_model_dir

        ldir = Path(default_model_dir())
        flags["faster_whisper_cached"] = bool(ldir.is_dir() and any(ldir.iterdir()))
    with contextlib.suppress(Exception):
        from audio_to_tab.chord_neural import btc_weights_cached

        flags["btc_chord_cached"] = bool(btc_weights_cached())
    return flags


def _read_log_tail(log_paths: list[Path] | None = None, *, max_lines: int = 200, max_chars: int = 32768) -> dict[str, Any]:
    candidates: list[Path] = list(log_paths or [])
    if not candidates:
        candidates = [
            Path.home() / "Library" / "Application Support" / "AudioTools" / "logs" / "server.log",
            Path.home() / ".local" / "share" / "audio-tools" / "logs" / "server.log",
        ]
    for path in candidates:
        p = Path(path)
        try:
            if not p.is_file():
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        raw_lines = [ln for ln in text.splitlines() if "missing ScriptRunContext!" not in ln]
        lines = raw_lines[-max_lines:]
        tail = "\n".join(lines)
        if len(tail) > max_chars:
            tail = tail[-max_chars:]
        return {
            "log_file": p.name,
            "line_count": len(lines),
            "tail": redact_text(tail),
        }
    return {"log_file": None, "line_count": 0, "tail": ""}


def _find_matching_job(jobs: list[dict[str, Any]], run_dir: Path | None) -> dict[str, Any] | None:
    if run_dir is None or not jobs:
        return jobs[0] if jobs else None
    name = run_dir.name
    for job in jobs:
        if str(job.get("run_dir_basename") or "") == name or str(job.get("output_dir_basename") or "") == name:
            return job
    return None


def collect_environment_and_jobs_snapshot(
    data_dir: str | Path | None = None,
    *,
    ui_session_summary: dict[str, Any] | None = None,
    log_paths: list[Path] | None = None,
    page_error_tb: str | None = None,
) -> dict[str, Any]:
    """Capture app version, hardware probe, backends, recent jobs/runs, and log tail."""
    version = "unknown"
    with contextlib.suppress(Exception):
        from audio_to_tab import __version__

        version = str(__version__)

    edition = "cpu"
    with contextlib.suppress(Exception):
        from audio_to_tab.edition import desktop_edition

        edition = str(desktop_edition())

    hw: dict[str, Any] = {}
    with contextlib.suppress(Exception):
        from audio_to_tab.hardware import get_desktop_probe, lite_auto_choice

        probe = get_desktop_probe()
        hw = {
            "probe": asdict(probe),
            "lite_auto_choice": lite_auto_choice(probe),
        }

    recent_jobs: list[dict[str, Any]] = []
    recent_runs: list[dict[str, Any]] = []
    if data_dir is not None:
        ddir = Path(data_dir)
        with contextlib.suppress(OSError):
            if ddir.is_dir():
                jobs_dir = ddir / "isolate_jobs"
                jobs_children: list[Path] = []
                with contextlib.suppress(OSError):
                    if jobs_dir.is_dir():
                        jobs_children = list(jobs_dir.iterdir())
                for child in jobs_children:
                    try:
                        if not child.is_dir():
                            continue
                    except OSError:
                        continue
                    status = _read_json_safe(child / "status.json")
                    spec = _read_json_safe(child / "spec.json")
                    if not status and not spec:
                        continue
                    out_dir_str = str(status.get("run_dir") or spec.get("output_dir") or "")
                    row = {
                        "id": str(status.get("id") or spec.get("id") or child.name),
                        "title": status.get("title") or spec.get("title"),
                        "status": status.get("status") or "unknown",
                        "stage": status.get("stage"),
                        "message": status.get("message"),
                        "progress": status.get("progress"),
                        "created_at": status.get("created_at") or spec.get("created_at") or 0.0,
                        "started_at": status.get("started_at"),
                        "finished_at": status.get("finished_at"),
                        "model": status.get("model") or spec.get("model"),
                        "quality": status.get("quality") or spec.get("quality"),
                        "device": status.get("device") or spec.get("device"),
                        "audio_duration_sec": status.get("audio_duration_sec") or spec.get("audio_duration_sec"),
                        "source_kind": spec.get("source_kind"),
                        "source_audio_basename": Path(str(spec.get("audio_path") or "")).name if spec.get("audio_path") else None,
                        "output_dir_basename": Path(out_dir_str).name if out_dir_str else None,
                        "run_dir_basename": Path(str(status.get("run_dir") or "")).name if status.get("run_dir") else None,
                        "completed_stages": status.get("completed_stages"),
                        "error": status.get("error"),
                        "traceback": status.get("traceback"),
                        "analysis_warning": status.get("analysis_warning"),
                        "tab_warning": status.get("tab_warning"),
                        "spec_options": {
                            k: spec.get(k)
                            for k in (
                                "start_sec",
                                "max_duration_sec",
                                "two_stems",
                                "guitar_checkpoint",
                                "two_pass",
                                "guitar_refine",
                                "emit_stems",
                                "custom_stems",
                                "fold_other_into_guitar",
                                "fold_other_mode",
                                "lead_rhythm",
                                "lead_rhythm_mode",
                                "low_end_restore_db",
                                "sub_bass_debleed",
                                "adaptive_fold_gain",
                                "bleed_gate",
                                "bass_bleed_mitigation",
                                "guitar_ensemble",
                            )
                            if k in spec
                        },
                    }
                    recent_jobs.append(row)
                recent_jobs.sort(key=lambda r: float(r.get("created_at") or 0.0), reverse=True)
                recent_jobs = recent_jobs[:15]

                data_children: list[Path] = []
                with contextlib.suppress(OSError):
                    data_children = list(ddir.iterdir())
                for child in data_children:
                    try:
                        if not child.is_dir() or child.name in ("isolate_jobs", "library_trash", "region_previews"):
                            continue
                    except OSError:
                        continue
                    meta = _read_json_safe(child / "meta.json")
                    if not meta:
                        continue
                    recent_runs.append(
                        {
                            "run_basename": child.name,
                            "title": meta.get("title"),
                            "page": meta.get("page"),
                            "created_at": meta.get("created_at") or 0.0,
                            "source_kind": meta.get("source_kind"),
                            "config": meta.get("config"),
                            "analysis_summary": meta.get("analysis"),
                        }
                    )
                recent_runs.sort(key=lambda r: float(r.get("created_at") or 0.0), reverse=True)
                recent_runs = recent_runs[:15]

    snapshot = {
        "app_version": version,
        "edition": edition,
        "platform": platform.platform(),
        "python_version": sys.version.split()[0],
        "hardware": hw,
        "backends": _backend_availability_flags(),
        "ui_session": ui_session_summary or {},
        "page_error_traceback": redact_text(page_error_tb) if page_error_tb else None,
        "recent_jobs": recent_jobs,
        "recent_runs": recent_runs,
        "server_log": _read_log_tail(log_paths),
    }
    return sanitize_json_value(snapshot)


def _step_record(
    step_number: int,
    step_id: str,
    title: str,
    *,
    status: str,
    owned_by_files: list[str],
    duration_sec: float | None = None,
    config: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
) -> dict[str, Any]:
    return sanitize_json_value(
        {
            "step_number": step_number,
            "step_id": step_id,
            "title": title,
            "status": status,
            "duration_sec": round(float(duration_sec), 3) if duration_sec is not None else None,
            "config": config or {},
            "metrics": metrics or {},
            "warnings": [w for w in (warnings or []) if w],
            "errors": [e for e in (errors or []) if e],
            "owned_by_files": owned_by_files,
        }
    )


def build_general_pipeline_steps(
    run_dir: str | Path | None,
    *,
    artifacts: Mapping[str, Any] | None = None,
    env_snapshot: dict[str, Any] | None = None,
    matching_job: dict[str, Any] | None = None,
    stem_metrics: dict[str, Any] | None = None,
    bleed: dict[str, Any] | None = None,
    autopsy: dict[str, Any] | None = None,
    lr_trace: dict[str, Any] | None = None,
    stage_timings_sec: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Construct chronological Steps 1-9 across the entire app pipeline."""
    rdir = Path(run_dir) if run_dir is not None else None
    raw_diags = _collect_raw_diagnostics(rdir, dict(artifacts or {})) if rdir and rdir.is_dir() else {}
    meta = raw_diags.get("meta.json") if isinstance(raw_diags.get("meta.json"), dict) else {}
    meta_cfg = meta.get("config") if isinstance(meta.get("config"), dict) else {}
    job = matching_job or {}
    timings = stage_timings_sec or {}
    sm = stem_metrics or {}

    env = env_snapshot or {}
    hw_probe = (env.get("hardware") or {}).get("probe") or {}
    ui_sess = env.get("ui_session") or {}
    steps: list[dict[str, Any]] = []

    steps.append(
        _step_record(
            1,
            "environment_hardware",
            "Environment, Hardware & App Mode",
            status="warning" if env.get("page_error_traceback") else "ok",
            owned_by_files=["src/audio_to_tab/hardware.py", "src/audio_to_tab/edition.py", "ui/app.py"],
            config={
                "app_version": env.get("app_version"),
                "edition": env.get("edition"),
                "ui_mode": ui_sess.get("ui_mode"),
                "debug_scope": ui_sess.get("debug_scope"),
            },
            metrics={
                "platform": env.get("platform"),
                "ram_gb": hw_probe.get("ram_gb"),
                "device_available": (
                    (hw_probe.get("cuda") if "cuda" in hw_probe else hw_probe.get("cuda_available"))
                    or (hw_probe.get("mps") if "mps" in hw_probe else hw_probe.get("mps_available"))
                ),
                "backends": env.get("backends"),
            },
            errors=[str(env["page_error_traceback"]).splitlines()[-1]] if env.get("page_error_traceback") else [],
        )
    )

    in_m = sm.get("input_mix") or {}
    steps.append(
        _step_record(
            2,
            "ingest_and_trim",
            "Audio Ingest & Region Trim",
            status="ok" if (rdir or job.get("audio_duration_sec") or in_m) else "skipped",
            duration_sec=timings.get("ingest"),
            owned_by_files=["src/audio_to_tab/ingest.py", "src/audio_to_tab/isolate.py"],
            config={
                "source_kind": meta.get("source_kind") or job.get("source_kind"),
                "source_audio_basename": job.get("source_audio_basename"),
                "start_sec": (job.get("spec_options") or {}).get("start_sec", 0.0),
                "max_duration_sec": (job.get("spec_options") or {}).get("max_duration_sec"),
            },
            metrics={
                "audio_duration_sec": in_m.get("duration_sec") or job.get("audio_duration_sec"),
                "rms_dbfs": in_m.get("rms_dbfs"),
                "integrated_lufs": in_m.get("integrated_lufs"),
                "clipping_fraction": in_m.get("clipping_fraction"),
            },
        )
    )

    j_status = str(job.get("status") or ("succeeded" if rdir and any(k in sm for k in ("guitar", "vocals", "drums", "bass")) else "unknown"))
    sep_status = "failed" if j_status == "failed" else ("ok" if rdir or j_status == "succeeded" else "skipped")
    sep_errs = [str(job["error"])] if job.get("error") else []
    job_dur = None
    if timings.get("separate") is not None:
        job_dur = float(timings["separate"])
    elif job.get("started_at") and job.get("finished_at"):
        job_dur = max(0.0, float(job["finished_at"]) - float(job["started_at"]))
    steps.append(
        _step_record(
            3,
            "queue_and_separation",
            "Queue & Stage-1 Stem Separation",
            status=sep_status,
            duration_sec=job_dur,
            owned_by_files=["ui/isolate_jobs.py", "src/audio_to_tab/isolate.py", "src/audio_to_tab/separate.py", "src/audio_to_tab/roformer.py"],
            config={
                "model": meta_cfg.get("model") or job.get("model"),
                "quality": meta_cfg.get("quality") or job.get("quality"),
                "device": meta_cfg.get("device") or job.get("device"),
                "two_pass": meta_cfg.get("two_pass"),
                "guitar_checkpoint": meta_cfg.get("guitar_checkpoint"),
            },
            metrics={
                "job_id": job.get("id"),
                "job_status": j_status,
                "stage": job.get("stage"),
                "completed_stages": job.get("completed_stages"),
            },
            errors=sep_errs,
        )
    )

    stem_summary = {
        name: {
            "rms_dbfs": m.get("rms_dbfs"),
            "lufs": m.get("integrated_lufs"),
            "corr_lr": (m.get("stereo") or {}).get("corr_lr"),
            "side_mid": (m.get("stereo") or {}).get("side_to_mid_ratio"),
        }
        for name, m in sm.items()
        if name != "input_mix"
    }
    stem_warns: list[str] = []
    if sm and all(m.get("is_silent") for k, m in sm.items() if k != "input_mix"):
        stem_warns.append("All separated stems are silent.")
    steps.append(
        _step_record(
            4,
            "stems_and_bleed",
            "Emitted Stems, Loudness & Cross-Bleed",
            status="warning" if stem_warns else ("ok" if stem_summary else "skipped"),
            owned_by_files=["src/audio_to_tab/isolate.py", "src/audio_to_tab/mixer.py"],
            metrics={
                "stems": stem_summary,
                "guitar_bleed_overlap": (bleed or {}).get("guitar"),
                "stem_presence": raw_diags.get("stem_presence.json"),
            },
            warnings=stem_warns,
        )
    )

    bb = raw_diags.get("bass_bleed_diagnostics.json") if isinstance(raw_diags.get("bass_bleed_diagnostics.json"), dict) else {}
    gsq = raw_diags.get("guitar_stem_quality.json") if isinstance(raw_diags.get("guitar_stem_quality.json"), dict) else {}
    fold = raw_diags.get("fold_other_diagnostics.json") if isinstance(raw_diags.get("fold_other_diagnostics.json"), dict) else {}
    ler = raw_diags.get("low_end_recovery_diagnostics.json") if isinstance(raw_diags.get("low_end_recovery_diagnostics.json"), dict) else {}
    gpp_warns = [str(bb["reason"])] if bb.get("flagged") and bb.get("reason") else []
    steps.append(
        _step_record(
            5,
            "guitar_post_processing",
            "Guitar Post-Processing (Refine, Fold & De-bleed)",
            status="warning" if gpp_warns else ("ok" if (bb or gsq or fold or ler) else "skipped"),
            duration_sec=timings.get("guitar_refine"),
            owned_by_files=["src/audio_to_tab/isolate.py", "ui/guitar_fixup.py"],
            config={
                "guitar_refine": meta_cfg.get("guitar_refine"),
                "fold_other_mode": meta_cfg.get("fold_other_mode"),
                "bleed_gate": meta_cfg.get("bleed_gate"),
                "sub_bass_debleed": meta_cfg.get("sub_bass_debleed"),
                "low_end_restore_db": meta_cfg.get("low_end_restore_db"),
            },
            metrics={
                "bass_bleed_share": bb.get("low_band_energy_share"),
                "guitar_quality": gsq,
                "fold_other": fold,
                "low_end_recovery": ler,
            },
            warnings=gpp_warns,
        )
    )

    diag_s = (autopsy or {}).get("diagnostics_summary") or raw_diags.get("guitar_split_diagnostics.json") or {}
    anomalies = (autopsy or {}).get("anomaly_flags") or []
    lr_warns = [str(a.get("summary") or a.get("code")) for a in anomalies]
    lr_status = "skipped"
    if diag_s or (lr_trace and lr_trace.get("final_decision")):
        high_anom = any(a.get("severity") == "high" for a in anomalies)
        lr_status = "warning" if (high_anom or diag_s.get("outcome") != "lead_rhythm") else "ok"
    steps.append(
        _step_record(
            6,
            "lead_rhythm_split",
            "Lead vs. Rhythm Guitar Split",
            status=lr_status,
            duration_sec=timings.get("lead_rhythm"),
            owned_by_files=["src/audio_to_tab/lead_rhythm.py", "src/audio_to_tab/repetition_mask.py"],
            config={
                "emit_mode": (lr_trace or {}).get("emit_mode") or (job.get("spec_options") or {}).get("lead_rhythm_mode"),
                "use_basic_pitch": (lr_trace or {}).get("use_basic_pitch"),
            },
            metrics={
                "outcome": diag_s.get("outcome"),
                "method": diag_s.get("method"),
                "reason_code": diag_s.get("reason_code"),
                "lead_energy_share": (autopsy or {}).get("lead_energy_share"),
                "rhythm_energy_share": (autopsy or {}).get("rhythm_energy_share"),
                "energy_ratio_db": (autopsy or {}).get("energy_ratio_db"),
                "playing_level_gap_db": (autopsy or {}).get("playing_level_gap_db"),
                "duty_cycle": (autopsy or {}).get("duty_cycle"),
                "guitar_corr_lr": (autopsy or {}).get("guitar_corr_lr"),
                "guitar_side_to_mid_ratio": (autopsy or {}).get("guitar_side_to_mid_ratio"),
            },
            warnings=lr_warns,
        )
    )

    metro = raw_diags.get("metronome_diagnostics.json") if isinstance(raw_diags.get("metronome_diagnostics.json"), dict) else {}
    if not metro and isinstance(meta.get("metronome"), dict):
        metro = dict(meta["metronome"])
    steps.append(
        _step_record(
            7,
            "metronome_and_tempo",
            "Metronome & Adaptive Beat Tracking",
            status="ok" if metro else "skipped",
            owned_by_files=["src/audio_to_tab/metronome.py", "src/audio_to_tab/tempo.py"],
            metrics=metro,
        )
    )

    an_diag = raw_diags.get("analysis_diagnostics.json") if isinstance(raw_diags.get("analysis_diagnostics.json"), dict) else {}
    an_ex = raw_diags.get("analysis_excerpt.json") if isinstance(raw_diags.get("analysis_excerpt.json"), dict) else {}
    an_warns: list[str] = []
    if job.get("analysis_warning"):
        an_warns.append(str(job["analysis_warning"]))
    if isinstance(an_ex.get("warnings"), list):
        an_warns.extend(str(w) for w in an_ex["warnings"])
    an_warns = list(dict.fromkeys(w for w in an_warns if w))
    steps.append(
        _step_record(
            8,
            "song_analysis",
            "Song Analysis (BPM, Key, Chords, Sections & Lyrics)",
            status="warning" if an_warns else ("ok" if (an_ex or an_diag) else "skipped"),
            owned_by_files=["src/audio_to_tab/analysis.py", "src/audio_to_tab/chords.py", "src/audio_to_tab/key.py", "src/audio_to_tab/sections.py", "src/audio_to_tab/lyrics.py"],
            metrics={
                "bpm": an_ex.get("bpm"),
                "key": an_ex.get("key"),
                "beat_count": an_ex.get("beat_count"),
                "chord_count": an_ex.get("chord_count"),
                "chord_confidence_mean": an_ex.get("chord_confidence_mean"),
                "section_count": an_ex.get("section_count"),
                "lyric_line_count": an_ex.get("lyric_line_count"),
                "models": an_ex.get("models"),
                "diagnostics": an_diag,
            },
            warnings=an_warns,
        )
    )

    tab_sum = raw_diags.get("tab_summary.json") if isinstance(raw_diags.get("tab_summary.json"), dict) else {}
    proj = raw_diags.get("project.json") if isinstance(raw_diags.get("project.json"), dict) else {}
    tab_warns = [str(job["tab_warning"])] if job.get("tab_warning") else []
    steps.append(
        _step_record(
            9,
            "tab_and_mixer_state",
            "Tab Transcription & Mixer Project State",
            status="warning" if tab_warns else ("ok" if (tab_sum or proj or ui_sess.get("live_mixer_state")) else "skipped"),
            owned_by_files=["src/audio_to_tab/tab_generate.py", "src/audio_to_tab/transcribe.py", "ui/project.py", "ui/pages/isolate.py"],
            metrics={
                "tab_summary": {k: v for k, v in tab_sum.items() if k != "measures_first_16"},
                "project_mixer": proj.get("mixer") if isinstance(proj, dict) else None,
                "live_mixer_state": ui_sess.get("live_mixer_state"),
            },
            warnings=tab_warns,
        )
    )
    return steps


def render_agent_report_markdown(
    *,
    debug_mode_scope: str,
    tester_note: str,
    focus_timestamp: str,
    target_title: str,
    pipeline_steps: list[dict[str, Any]],
    env_snapshot: dict[str, Any],
    autopsy: dict[str, Any],
    bundle_members: list[str],
) -> str:
    """Create a human/LLM-ready markdown summary of everything that happened."""
    ui_sess = env_snapshot.get("ui_session") or {}
    lines = [
        f"# Debug Pack Report: {target_title or 'Audio Tools Session'}",
        "",
        f"- **Generated (UTC):** {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"- **Debug scope:** `{debug_mode_scope}`",
        f"- **App version / edition:** `{env_snapshot.get('app_version')}` (`{env_snapshot.get('edition')}`)",
        f"- **Active page / UI mode:** `{ui_sess.get('active_page') or 'unknown'}` / `{ui_sess.get('ui_mode') or 'unknown'}`",
        "",
        "## 1. User Problem Description",
        "",
        f"- **Focus timestamp:** `{focus_timestamp.strip() or 'none provided'}`",
        f"- **Tester description:** {tester_note.strip() or '(No description entered)'}",
        "",
        "## 2. Auto-Detected Warnings, Errors & Anomalies",
        "",
    ]

    issues: list[str] = []
    if env_snapshot.get("page_error_traceback"):
        issues.append("- **[PAGE ERROR]** Unhandled page traceback captured in `environment_and_recent_jobs.json`.")
    for fl in (autopsy.get("anomaly_flags") or []):
        issues.append(f"- **[{fl.get('severity', 'info').upper()} · {fl.get('code')}]** {fl.get('summary')}")
    for stp in pipeline_steps:
        for err in stp.get("errors") or []:
            issues.append(f"- **[STEP {stp.get('step_number')} ERROR · {stp.get('step_id')}]** {err}")
        for warn in stp.get("warnings") or []:
            if not any(warn in item for item in issues):
                issues.append(f"- **[STEP {stp.get('step_number')} WARN · {stp.get('step_id')}]** {warn}")
    for job in (env_snapshot.get("recent_jobs") or [])[:5]:
        if job.get("status") in ("failed", "cancelled"):
            issues.append(
                f"- **[RECENT JOB {str(job.get('status')).upper()}]** `{job.get('title')}` ({job.get('id')}): {job.get('error') or job.get('message')}"
            )
    if issues:
        lines.extend(issues)
    else:
        lines.append("- None auto-flagged.")

    lines.extend(["", "## 3. Step-by-Step Pipeline Execution (Steps 1-9)", ""])
    for stp in pipeline_steps:
        dur_str = f" ({stp['duration_sec']} s)" if stp.get("duration_sec") is not None else ""
        lines.append(
            f"### Step {stp['step_number']}: {stp['title']} — `{str(stp['status']).upper()}`{dur_str}"
        )
        if stp.get("config"):
            lines.append(f"- **Config:** `{json.dumps(stp['config'], ensure_ascii=False)}`")
        if stp.get("metrics"):
            compact = json.dumps(stp["metrics"], ensure_ascii=False)
            if len(compact) > 600:
                compact = compact[:597] + "..."
            lines.append(f"- **Metrics:** `{compact}`")
        if stp.get("warnings"):
            lines.append(f"- **Warnings:** {'; '.join(stp['warnings'])}")
        if stp.get("errors"):
            lines.append(f"- **Errors:** {'; '.join(stp['errors'])}")
        lines.append(f"- **Source files:** {', '.join(f'`{f}`' for f in stp.get('owned_by_files') or [])}")
        lines.append("")

    lines.extend(["## 4. Environment & Recent Jobs", ""])
    hw = (env_snapshot.get("hardware") or {}).get("probe") or {}
    mps_avail = hw.get("mps") if "mps" in hw else hw.get("mps_available")
    cuda_avail = hw.get("cuda") if "cuda" in hw else hw.get("cuda_available")
    lines.append(
        f"- **Platform:** `{env_snapshot.get('platform')}` | **Python:** `{env_snapshot.get('python_version')}` | "
        f"**RAM GB:** `{hw.get('ram_gb')}` | **MPS/CUDA:** `{mps_avail}` / `{cuda_avail}`"
    )
    lines.append(f"- **Backends:** `{json.dumps(env_snapshot.get('backends') or {})}`")
    lines.append(f"- **Recent jobs tracked:** `{len(env_snapshot.get('recent_jobs') or [])}` (see `environment_and_recent_jobs.json`)")
    lines.extend(["", "## 5. Bundle File Map", ""])
    for member in sorted(bundle_members):
        lines.append(f"- `{member}`")

    return redact_text("\n".join(lines) + "\n")


def parse_timestamp_sec(raw: str | float | int | None) -> float | None:
    """Parse ``mm:ss``, ``h:mm:ss``, ``0:20-0:35`` (start), or float seconds."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        val = float(raw)
        return max(0.0, val) if math.isfinite(val) else None
    text = str(raw).strip()
    if not text:
        return None
    token = re.split(r"[\s\-–,]+", text, maxsplit=1)[0].strip()
    if ":" in token:
        parts = token.split(":")
        try:
            nums = [float(p) for p in parts]
        except ValueError:
            return None
        if len(nums) == 2:
            return max(0.0, nums[0] * 60.0 + nums[1])
        if len(nums) == 3:
            return max(0.0, nums[0] * 3600.0 + nums[1] * 60.0 + nums[2])
        return None
    match = re.search(r"(\d+(?:\.\d+)?)", token)
    if match:
        val = float(match.group(1))
        return max(0.0, val) if math.isfinite(val) else None
    return None


def collect_all_run_artifacts(
    run_dir: str | Path,
    extra_artifacts: Mapping[str, Any] | None = None,
) -> dict[str, Path]:
    """Discover all WAV stems and diagnostics on disk in ``run_dir`` (ignoring view filter)."""
    rdir = Path(run_dir)
    out: dict[str, Path] = {}

    meta_path = rdir / "meta.json"
    if meta_path.is_file():
        with contextlib.suppress(OSError, json.JSONDecodeError, TypeError):
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            arts = meta.get("artifacts") if isinstance(meta, dict) else None
            if isinstance(arts, dict):
                for k, v in arts.items():
                    if not v:
                        continue
                    p = Path(str(v))
                    if p.is_file():
                        out[str(k)] = p

    for k, v in (extra_artifacts or {}).items():
        if not v:
            continue
        p = Path(str(v))
        if p.is_file():
            out[str(k)] = p

    if rdir.is_dir():
        for stem_name in (
            *_STEM_KEY_ORDER,
            "guitar_original",
            "guitar_prerefine",
            "guitar_refined",
        ):
            cand = rdir / f"{stem_name}.wav"
            if cand.is_file() and stem_name not in out:
                out[stem_name] = cand
        diag_map = {
            "guitar_split_diagnostics": "guitar_split_diagnostics.json",
            "guitar_stem_quality_diagnostics": "guitar_stem_quality.json",
            "bass_bleed_diagnostics": "bass_bleed_diagnostics.json",
            "low_end_recovery_diagnostics": "low_end_recovery_diagnostics.json",
            "fold_other_diagnostics": "fold_other_diagnostics.json",
            "bleed_gate_diagnostics": "bleed_gate_diagnostics.json",
            "ensemble_guitar_diagnostics": "ensemble_guitar_diagnostics.json",
            "stem_presence_diagnostics": "stem_presence.json",
            "metronome_diagnostics": "metronome_diagnostics.json",
        }
        for key, fname in diag_map.items():
            cand = rdir / fname
            if cand.is_file() and key not in out:
                out[key] = cand
    return out


def _read_json_safe(path: Path) -> dict[str, Any]:
    try:
        if not path.is_file():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _detect_split_anomalies(
    autopsy: dict[str, Any],
    lead_rhythm_trace: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Flag concrete structural failures explaining weak Lead/Rhythm separation."""
    flags: list[dict[str, str]] = []
    if autopsy.get("has_split"):
        lead_share = float(autopsy.get("lead_energy_share") or 0.0)
        rhythm_share = float(autopsy.get("rhythm_energy_share") or 0.0)
        gap_db = autopsy.get("playing_level_gap_db")
        ratio_db = autopsy.get("energy_ratio_db")
        duty = autopsy.get("duty_cycle") or {}
        lead_pct = float(duty.get("lead_active_pct") or 0.0)
        rhythm_pct = float(duty.get("rhythm_active_pct") or 0.0)

        if max(lead_share, rhythm_share) >= 0.85:
            dom = "lead_guitar" if lead_share >= rhythm_share else "rhythm_guitar"
            flags.append(
                {
                    "code": "DOMINANT_STEM_ENERGY_IMBALANCE",
                    "severity": "high",
                    "summary": (
                        f"{dom} holds {max(lead_share, rhythm_share) * 100:.1f}% of guitar energy "
                        f"({lead_share * 100:.1f}% lead vs {rhythm_share * 100:.1f}% rhythm; "
                        f"ratio={ratio_db} dB)."
                    ),
                }
            )
        if min(lead_pct, rhythm_pct) < 20.0 and max(lead_pct, rhythm_pct) > 55.0:
            starved = "rhythm_guitar" if rhythm_pct <= lead_pct else "lead_guitar"
            flags.append(
                {
                    "code": "DUTY_CYCLE_STARVATION",
                    "severity": "high",
                    "summary": (
                        f"{starved} is active in only {min(lead_pct, rhythm_pct):.1f}% of active guitar "
                        f"windows (lead={lead_pct:.1f}%, rhythm={rhythm_pct:.1f}%)."
                    ),
                }
            )
        if (
            gap_db is not None
            and ratio_db is not None
            and abs(float(ratio_db)) >= 10.0
            and float(gap_db) <= 12.0
        ):
            flags.append(
                {
                    "code": "PLAYING_RMS_GATE_BYPASSED_BY_BRIEF_SPIKE",
                    "severity": "high",
                    "summary": (
                        f"Total energy gap is {abs(float(ratio_db)):.1f} dB, yet _playing_rms saw "
                        f"only {float(gap_db):.1f} dB (<=12 dB cap) due to brief loud transients."
                    ),
                }
            )

    corr_lr = autopsy.get("guitar_corr_lr")
    side_mid = autopsy.get("guitar_side_to_mid_ratio")
    if corr_lr is not None and float(corr_lr) > 0.985 and (side_mid is None or float(side_mid) < 0.06):
        flags.append(
            {
                "code": "STAGE1_STEREO_NARROW",
                "severity": "medium",
                "summary": (
                    f"Separated guitar stem is nearly mono/centered (corr_lr={corr_lr}, "
                    f"side/mid={side_mid}), blocking spatial (>0.985) and weakening midside."
                ),
            }
        )

    diag = autopsy.get("diagnostics_summary") or {}
    if diag.get("method") == "midside":
        r_share = float(autopsy.get("rhythm_energy_share") or 0.0)
        l_share = float(autopsy.get("lead_energy_share") or 0.0)
        if diag.get("reason_code") == "split" and (r_share < 0.12 or l_share < 0.12):
            flags.append(
                {
                    "code": "CENTER_MASK_STARVATION",
                    "severity": "high",
                    "summary": (
                        "Mid/Side coherence mask collapsed nearly all audio into one stream "
                        f"(lead={l_share * 100:.1f}%, rhythm={r_share * 100:.1f}%)."
                    ),
                }
            )

    if lead_rhythm_trace:
        tt = lead_rhythm_trace.get("temporal_trace") or {}
        if tt and not tt.get("confident"):
            fg = ", ".join(str(x) for x in (tt.get("failed_gates") or []))
            if fg:
                flags.append(
                    {
                        "code": "TEMPORAL_NOT_CONFIDENT",
                        "severity": "info",
                        "summary": f"Temporal segmentation did not pass ({fg}).",
                    }
                )
        for c in lead_rhythm_trace.get("simultaneous_candidates") or []:
            if c.get("method") == "midside" and c.get("center_energy_share") is not None:
                ce = float(c["center_energy_share"])
                if ce > 0.90 or ce < 0.10:
                    flags.append(
                        {
                            "code": "CENTER_MASK_EXTREME_ROUTING",
                            "severity": "high",
                            "summary": f"_center_mask routed {ce * 100:.1f}% of STFT power to centered stream.",
                        }
                    )
    return flags


def _block_rms_series(audio: np.ndarray, hop_samples: int) -> np.ndarray:
    if audio.size == 0 or hop_samples <= 0:
        return np.zeros(0, dtype=np.float64)
    mono = audio.mean(axis=1) if audio.ndim == 2 else audio.reshape(-1)
    n_blocks = max(1, len(mono) // hop_samples)
    trimmed = mono[: n_blocks * hop_samples].reshape(n_blocks, hop_samples).astype(np.float64)
    return np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)


def _playing_rms_fast(audio: np.ndarray, sr: int) -> float:
    rms_50ms = _block_rms_series(audio, max(1, int(0.05 * max(sr, 1))))
    if rms_50ms.size == 0:
        return 0.0
    peak = float(np.max(rms_50ms))
    if peak < 1e-8:
        return 0.0
    floor = peak * (10.0 ** (-12.0 / 20.0))
    active = rms_50ms[rms_50ms >= floor]
    return float(np.sqrt(np.mean(np.square(active)))) if active.size else peak


def compute_quick_split_autopsy(
    run_dir: str | Path,
    artifacts: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Fast (<0.2 s) energy, duty-cycle, stereo, and gate autopsy for live UI display."""
    rdir = Path(run_dir)
    all_arts = collect_all_run_artifacts(rdir, artifacts)
    g_path = all_arts.get("guitar")
    l_path = all_arts.get("lead_guitar")
    r_path = all_arts.get("rhythm_guitar")
    diag_raw = _read_json_safe(all_arts.get("guitar_split_diagnostics") or (rdir / "guitar_split_diagnostics.json"))
    feat = diag_raw.get("features") if isinstance(diag_raw.get("features"), dict) else {}

    out: dict[str, Any] = {
        "has_guitar": bool(g_path and g_path.is_file()),
        "has_split": bool(l_path and l_path.is_file() and r_path and r_path.is_file()),
        "diagnostics_summary": {
            "outcome": diag_raw.get("outcome"),
            "method": diag_raw.get("method"),
            "reason_code": diag_raw.get("reason_code"),
            "reason": diag_raw.get("reason"),
            "separability_score": diag_raw.get("separability_score"),
            "role_confidence": diag_raw.get("role_confidence"),
            "correlation": diag_raw.get("correlation"),
            "balance_ratio": diag_raw.get("balance_ratio"),
            "forced_emit": diag_raw.get("forced_emit"),
            "low_confidence": diag_raw.get("low_confidence"),
            "labels_swapped": bool(feat.get("labels_swapped")),
            "level_gap_db_recorded": feat.get("level_gap_db"),
        }
        if diag_raw
        else {},
        "anomaly_flags": [],
    }
    if not g_path or not g_path.is_file():
        return out

    g_st, sr = _load_audio_2d(g_path)
    out["duration_sec"] = round(float(len(g_st)) / float(max(sr, 1)), 3)
    st_m = _stereo_metrics(g_st)
    out["guitar_corr_lr"] = st_m["corr_lr"]
    out["guitar_side_to_mid_ratio"] = st_m["side_to_mid_ratio"]
    out["guitar_rms_dbfs"] = round(
        20.0 * math.log10(max(float(np.sqrt(np.mean(np.square(g_st.mean(axis=1), dtype=np.float64)))), 1e-12)),
        2,
    )

    if out["has_split"] and l_path is not None and r_path is not None:
        l_st, l_sr = _load_audio_2d(l_path)
        r_st, r_sr = _load_audio_2d(r_path)
        n = min(len(g_st), len(l_st), len(r_st))
        if n > 0:
            g_mono = g_st[:n].mean(axis=1).astype(np.float64)
            l_mono = l_st[:n].mean(axis=1).astype(np.float64)
            r_mono = r_st[:n].mean(axis=1).astype(np.float64)
            e_l = float(np.sum(l_mono * l_mono))
            e_r = float(np.sum(r_mono * r_mono))
            e_tot = e_l + e_r + 1e-12
            out["lead_energy_share"] = round(e_l / e_tot, 4)
            out["rhythm_energy_share"] = round(e_r / e_tot, 4)
            out["energy_ratio_db"] = round(10.0 * math.log10((e_l + 1e-12) / (e_r + 1e-12)), 2)

            p_l = _playing_rms_fast(l_st[:n], l_sr)
            p_r = _playing_rms_fast(r_st[:n], r_sr)
            out["playing_level_gap_db"] = round(
                20.0 * math.log10((max(p_l, p_r) + 1e-12) / (min(p_l, p_r) + 1e-12)),
                2,
            )
            g_rms = float(np.sqrt(np.mean(g_mono * g_mono) + 1e-12))
            res = g_st[:n] - (l_st[:n] + r_st[:n])
            res_rms = float(np.sqrt(np.mean(res.astype(np.float64) ** 2) + 1e-12))
            out["reconstruction_residual_ratio"] = round(res_rms / max(g_rms, 1e-9), 4)

            win_n = max(1, int(0.5 * max(sr, 1)))
            g_w = _block_rms_series(g_mono, win_n)
            l_w = _block_rms_series(l_mono, win_n)
            r_w = _block_rms_series(r_mono, win_n)
            m = min(g_w.size, l_w.size, r_w.size)
            if m > 0:
                g_w, l_w, r_w = g_w[:m], l_w[:m], r_w[:m]
                g_ref = float(np.percentile(g_w, 95)) + 1e-12
                g_act = g_w >= g_ref * (10.0 ** (-35.0 / 20.0))
                n_act = int(np.sum(g_act))
                win_sec = float(win_n) / float(max(sr, 1))
                l_act = g_act & (l_w >= g_ref * (10.0 ** (-35.0 / 20.0))) & (l_w >= 0.15 * g_w)
                r_act = g_act & (r_w >= g_ref * (10.0 ** (-35.0 / 20.0))) & (r_w >= 0.15 * g_w)
                denom = max(n_act, 1)
                out["duty_cycle"] = {
                    "window_sec": round(win_sec, 3),
                    "guitar_active_sec": round(n_act * win_sec, 2),
                    "lead_active_sec": round(int(np.sum(l_act)) * win_sec, 2),
                    "rhythm_active_sec": round(int(np.sum(r_act)) * win_sec, 2),
                    "lead_active_pct": round(100.0 * float(np.sum(l_act)) / denom, 1),
                    "rhythm_active_pct": round(100.0 * float(np.sum(r_act)) / denom, 1),
                    "both_active_pct": round(100.0 * float(np.sum(l_act & r_act)) / denom, 1),
                    "lead_only_pct": round(100.0 * float(np.sum(l_act & ~r_act)) / denom, 1),
                    "rhythm_only_pct": round(100.0 * float(np.sum(r_act & ~l_act)) / denom, 1),
                }

    out["anomaly_flags"] = _detect_split_anomalies(out)
    return out


def compute_full_split_autopsy(
    run_dir: str | Path,
    loaded_stems: Mapping[str, tuple[np.ndarray, int]],
    lead_rhythm_trace: dict[str, Any] | None = None,
    artifacts: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Deep full-song autopsy including aligned multi-stem 2 s window timeline."""
    autopsy = compute_quick_split_autopsy(run_dir, artifacts=artifacts)
    g_entry = loaded_stems.get("guitar")
    if not g_entry:
        autopsy["anomaly_flags"] = _detect_split_anomalies(autopsy, lead_rhythm_trace)
        return autopsy

    g_st, g_sr = g_entry
    n_g = len(g_st)
    dur = float(n_g) / float(max(g_sr, 1))
    win_sec = max(2.0, dur / 240.0) if dur > 0 else 2.0
    n_win = max(1, min(240, math.ceil(dur / win_sec))) if dur > 0 else 0
    if n_win == 0 or n_g < 16:
        autopsy["anomaly_flags"] = _detect_split_anomalies(autopsy, lead_rhythm_trace)
        return autopsy

    t_rows: list[dict[str, Any]] = []
    worst_score = -1.0
    worst_sec: float | None = None

    def _seg_dbfs(key: str, i0_frac: float, i1_frac: float) -> float | None:
        entry = loaded_stems.get(key)
        if not entry:
            return None
        arr, _ = entry
        m = len(arr)
        a = int(i0_frac * m)
        b = max(a + 1, int(i1_frac * m))
        seg = arr[a:b]
        if seg.size == 0:
            return None
        rms = float(np.sqrt(np.mean(np.square(seg.mean(axis=1), dtype=np.float64))))
        return round(20.0 * math.log10(max(rms, 1e-12)), 2)

    temporal_timeline = ((lead_rhythm_trace or {}).get("temporal_trace") or {}).get("window_timeline") or []
    t_centers = np.array([float(w.get("t_sec", 0.0)) for w in temporal_timeline], dtype=np.float64)

    edges = np.linspace(0.0, 1.0, n_win + 1)
    has_lr = "lead_guitar" in loaded_stems and "rhythm_guitar" in loaded_stems
    for idx in range(n_win):
        f0, f1 = float(edges[idx]), float(edges[idx + 1])
        t_mid = round(0.5 * (f0 + f1) * dur, 2)
        ga, gb = int(f0 * n_g), max(int(f0 * n_g) + 16, int(f1 * n_g))
        g_seg = g_st[ga:min(gb, n_g)]
        st_m = _stereo_metrics(g_seg)
        g_db = _seg_dbfs("guitar", f0, f1)
        row: dict[str, Any] = {
            "t_sec": t_mid,
            "guitar_dbfs": g_db,
            "vocals_dbfs": _seg_dbfs("vocals", f0, f1),
            "bass_dbfs": _seg_dbfs("bass", f0, f1),
            "drums_dbfs": _seg_dbfs("drums", f0, f1),
            "guitar_corr_lr": st_m["corr_lr"],
            "guitar_side_mid": st_m["side_to_mid_ratio"],
        }
        if has_lr:
            l_db = _seg_dbfs("lead_guitar", f0, f1)
            r_db = _seg_dbfs("rhythm_guitar", f0, f1)
            row["lead_dbfs"] = l_db
            row["rhythm_dbfs"] = r_db
            if l_db is not None and r_db is not None:
                el = 10.0 ** (l_db / 10.0)
                er = 10.0 ** (r_db / 10.0)
                share = el / (el + er + 1e-12)
                row["lead_energy_share"] = round(share, 4)
                if g_db is not None and g_db > -40.0:
                    imbalance = abs(share - 0.5) * 2.0
                    cand_score = (g_db + 60.0) * imbalance
                    if cand_score > worst_score:
                        worst_score = cand_score
                        worst_sec = t_mid

        if t_centers.size > 0:
            nearest = int(np.argmin(np.abs(t_centers - t_mid)))
            tw = temporal_timeline[nearest]
            row["pyin_voiced_prob"] = tw.get("voiced_prob")
            row["pyin_f0_midi"] = tw.get("register_midi")
            row["chroma_conc"] = tw.get("chroma_conc")
            row["temporal_score"] = tw.get("score")
            row["temporal_is_lead"] = tw.get("is_lead")
        t_rows.append(row)

    autopsy["aligned_2s_timeline"] = t_rows
    autopsy["worst_anomaly_sec"] = worst_sec
    autopsy["anomaly_flags"] = _detect_split_anomalies(autopsy, lead_rhythm_trace)
    return autopsy


def collect_readonly_lead_rhythm_trace(
    run_dir: str | Path,
    artifacts: Mapping[str, Any] | None = None,
    *,
    use_basic_pitch: bool = True,
) -> dict[str, Any]:
    """Run ``split_lead_rhythm_guitar`` into a temp directory for full decision telemetry."""
    from audio_to_tab.lead_rhythm import split_lead_rhythm_guitar

    rdir = Path(run_dir)
    all_arts = collect_all_run_artifacts(rdir, artifacts)
    guitar_path = all_arts.get("guitar")
    on_disk_diag = _read_json_safe(
        all_arts.get("guitar_split_diagnostics") or (rdir / "guitar_split_diagnostics.json")
    )
    if not guitar_path or not guitar_path.is_file():
        return {"trace_origin": "skipped_no_guitar", "on_disk_diagnostics": on_disk_diag}

    trace: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            split_lead_rhythm_guitar(
                guitar_path,
                Path(tmp),
                use_basic_pitch=use_basic_pitch,
                emit_mode="prefer_split",
                vocals_path=all_arts.get("vocals"),
                bass_path=all_arts.get("bass"),
                drums_path=all_arts.get("drums"),
                telemetry_out=trace,
            )
        except Exception as exc:
            trace["error"] = redact_text(f"{type(exc).__name__}: {exc}")
    trace["trace_origin"] = "readonly_reanalysis"
    if on_disk_diag:
        trace["on_disk_diagnostics"] = sanitize_json_value(on_disk_diag)
    return trace


def build_audio_probe_clips(
    loaded_stems: Mapping[str, tuple[np.ndarray, int]],
    *,
    focus_sec: float | None = None,
    autopsy: dict[str, Any] | None = None,
    window_sec: float = 12.0,
    target_sr: int = 22050,
) -> dict[str, bytes]:
    """Extract compact 12 s 22 kHz mono PCM_16 probe WAVs for listening inspection."""
    import librosa

    g_entry = loaded_stems.get("guitar")
    if not g_entry:
        return {}
    g_arr, g_sr = g_entry
    dur = float(len(g_arr)) / float(max(g_sr, 1))
    if dur < 0.5:
        return {}

    half = window_sec * 0.5
    centers: list[tuple[str, float]] = []
    if focus_sec is not None:
        centers.append(("focus", max(0.0, min(dur, float(focus_sec)))))
    anom = (autopsy or {}).get("worst_anomaly_sec")
    if anom is not None:
        af = max(0.0, min(dur, float(anom)))
        if focus_sec is None or abs(af - centers[0][1]) >= 6.0:
            centers.append(("anomaly", af))
    if not centers:
        centers.append(("mid", min(dur, max(0.0, dur * 0.5))))

    probes: dict[str, bytes] = {}
    probe_stems = ("guitar", "lead_guitar", "rhythm_guitar", "vocals", "bass")
    for tag, center in centers[:2]:
        t0 = max(0.0, min(max(0.0, dur - window_sec), center - half))
        t1 = min(dur, t0 + window_sec)
        if t1 - t0 < 0.4:
            continue
        label_span = f"{round(t0)}s_{round(t1)}s"
        for name in probe_stems:
            entry = loaded_stems.get(name)
            if not entry:
                continue
            arr, sr = entry
            if sr <= 0 or arr.size == 0:
                continue
            i0 = round(t0 * sr)
            i1 = min(len(arr), round(t1 * sr))
            if i1 <= i0 + 64:
                continue
            mono = arr[i0:i1].mean(axis=1).astype(np.float32)
            if sr != target_sr:
                mono = np.asarray(
                    librosa.resample(mono, orig_sr=sr, target_sr=target_sr), dtype=np.float32
                )
            mono = np.clip(mono, -1.0, 1.0)
            buf = io.BytesIO()
            sf.write(buf, mono, target_sr, format="WAV", subtype="PCM_16")
            probes[f"audio_probes/{tag}_{label_span}_{name}.wav"] = buf.getvalue()
    return probes


def _build_session_context(
    run_dir: Path | None,
    *,
    live_mixer_state: dict[str, Any] | None = None,
    tester_note: str = "",
    focus_timestamp: str = "",
) -> dict[str, Any]:
    ctx: dict[str, Any] = {}
    if run_dir is not None and Path(run_dir).is_dir():
        rdir = Path(run_dir)
        meta = _read_json_safe(rdir / "meta.json")
        if meta:
            meta_clean = dict(meta)
            meta_clean.pop("artifacts", None)
            ctx["meta"] = sanitize_json_value(meta_clean)
        analysis = _read_json_safe(rdir / "analysis.json")
        if analysis:
            ctx["analysis_summary"] = sanitize_json_value(
                {
                    "bpm": analysis.get("bpm"),
                    "bpm_confidence": analysis.get("bpm_confidence"),
                    "key": analysis.get("key"),
                    "key_confidence": analysis.get("key_confidence"),
                    "duration_sec": analysis.get("duration_sec"),
                    "chord_count": len(analysis.get("chords") or []),
                    "section_count": len(analysis.get("sections") or []),
                    "sections": analysis.get("sections"),
                }
            )
        project = _read_json_safe(rdir / "project.json")
        if project:
            ctx["project_mixer"] = sanitize_json_value(project.get("mixer"))
    if live_mixer_state:
        ctx["live_mixer_state"] = sanitize_json_value(live_mixer_state)
    if tester_note.strip() or focus_timestamp.strip():
        ctx["tester_feedback"] = sanitize_json_value(
            {
                "note": tester_note.strip(),
                "focus_timestamp": focus_timestamp.strip(),
                "focus_sec": parse_timestamp_sec(focus_timestamp or tester_note),
            }
        )
    return ctx


def write_debug_telemetry_bundle(
    *,
    output_dir: str | Path,
    input_audio_path: str | Path | None = None,
    original_source_path: str | Path | None = None,
    config: Any = None,
    artifacts: dict[str, Any] | None = None,
    completed_stages: list[str] | None = None,
    stage_timings_sec: dict[str, float] | None = None,
    lead_rhythm_trace: dict[str, Any] | None = None,
    precomputed_input_metrics: dict[str, Any] | None = None,
    precomputed_input_summary: dict[str, Any] | None = None,
    split_autopsy: dict[str, Any] | None = None,
    session_context: dict[str, Any] | None = None,
    audio_probes: dict[str, bytes] | None = None,
    pipeline_steps: list[dict[str, Any]] | None = None,
    env_and_jobs_snapshot: dict[str, Any] | None = None,
    agent_report_md: str | None = None,
    debug_scope: str = "lead_rhythm",
    bundle_filename: str = BUNDLE_FILENAME,
    max_bytes: int | None = None,
) -> Path:
    """Build and write ``debug_telemetry_bundle.zip`` inside ``output_dir``."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    budget = int(max_bytes if max_bytes is not None else debug_telemetry_max_bytes())

    stem_metrics: dict[str, Any] = {}
    loaded_stems: dict[str, tuple[np.ndarray, int]] = {}
    stems_mono_11k: dict[str, np.ndarray] = {}
    summaries: dict[str, Any] = {}

    if precomputed_input_metrics is not None:
        stem_metrics["input_mix"] = precomputed_input_metrics
    elif input_audio_path is not None and Path(input_audio_path).is_file():
        m, st, sr = compute_stem_metrics(Path(input_audio_path))
        stem_metrics["input_mix"] = m
        summaries["input_mix"] = compute_waveform_and_mel_summary(st, sr)

    if precomputed_input_summary is not None and "input_mix" not in summaries:
        summaries["input_mix"] = precomputed_input_summary

    artifact_map = dict(artifacts or {})
    ordered_keys = [k for k in _STEM_KEY_ORDER if k in artifact_map] + [
        k
        for k in sorted(artifact_map)
        if k not in _STEM_KEY_ORDER
        and not k.endswith("_diagnostics")
        and k not in ("debug_telemetry_bundle", "zip", "guitar_prerefine", "guitar_refined")
    ]
    for stem_name in ordered_keys:
        p = Path(artifact_map[stem_name])
        if not p.is_file() or p.suffix.lower() != ".wav":
            continue
        metrics, st, sr = compute_stem_metrics(p)
        stem_metrics[stem_name] = metrics
        loaded_stems[stem_name] = (st, sr)
        stems_mono_11k[stem_name] = _resample_mono_11k(st.mean(axis=1), sr, 11025)
        if stem_name in ("bass", "drums", "guitar", "lead_guitar", "rhythm_guitar", "vocals"):
            summaries[stem_name] = compute_waveform_and_mel_summary(st, sr)

    bleed = compute_pairwise_bleed(stems_mono_11k)
    src_ref = Path(original_source_path) if original_source_path else (Path(input_audio_path) if input_audio_path else None)
    raw_diags = _collect_raw_diagnostics(out_dir, artifact_map)

    lr_trace = dict(lead_rhythm_trace or {})
    if not lr_trace and "guitar_split_diagnostics.json" in raw_diags:
        lr_trace = {"diagnostics_fallback": raw_diags["guitar_split_diagnostics.json"]}

    autopsy_payload = (
        split_autopsy
        if split_autopsy is not None
        else compute_full_split_autopsy(out_dir, loaded_stems, lr_trace, artifacts=artifact_map)
    )
    ctx_payload = session_context if session_context is not None else _build_session_context(out_dir)
    env_payload = env_and_jobs_snapshot if env_and_jobs_snapshot is not None else collect_environment_and_jobs_snapshot()
    match_job = _find_matching_job(env_payload.get("recent_jobs") or [], out_dir)
    steps_payload = (
        pipeline_steps
        if pipeline_steps is not None
        else build_general_pipeline_steps(
            out_dir,
            artifacts=artifact_map,
            env_snapshot=env_payload,
            matching_job=match_job,
            stem_metrics=stem_metrics,
            bleed=bleed,
            autopsy=autopsy_payload,
            lr_trace=lr_trace,
            stage_timings_sec=stage_timings_sec,
        )
    )

    manifest: dict[str, Any] = {
        "schema_version": BUNDLE_SCHEMA_VERSION,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "feature_flag": DEBUG_TELEMETRY_ENV,
        "debug_scope": debug_scope,
        "provenance_and_leakage_audit": {
            "source_basename": src_ref.name if src_ref else None,
            "source_sha256_16": _sha256_prefix(src_ref),
            "normalized_input_sha256_16": _sha256_prefix(Path(input_audio_path)) if input_audio_path else None,
            "cache_and_lookup_flags": {
                "track_hash_lookup_used": False,
                "metadata_shortcut_used": False,
                "youtube_id_conditioned_separation": False,
                "resume_checkpoint_used": bool(completed_stages),
                "completed_stages_resumed": list(completed_stages or []),
                "analysis_cache_scope": "chords_sections_lyrics_only_not_separation",
            },
            "config": _extract_model_metadata(config),
            "models": _checkpoint_provenance(config),
            "stage_timings_sec": {
                str(k): round(float(v), 3) for k, v in (stage_timings_sec or {}).items()
            },
        },
        "song_and_session_context": ctx_payload,
        "pipeline_steps_summary": [
            {"step": s.get("step_number"), "id": s.get("step_id"), "status": s.get("status")}
            for s in steps_payload
        ],
        "stem_metrics": stem_metrics,
        "bleed_estimates": bleed,
        "split_autopsy": autopsy_payload,
        "lead_rhythm_trace": lr_trace,
        "artifact_inventory": {
            k: redact_path_str(v) for k, v in sorted(artifact_map.items()) if k != "debug_telemetry_bundle"
        },
        "bundle_budget": {
            "max_bytes": budget,
            "truncated_fields": [],
        },
    }

    visuals = render_debug_visuals(loaded_stems, lr_trace)
    probes = dict(audio_probes or {})
    zip_path = out_dir / bundle_filename

    fb = ctx_payload.get("tester_feedback") if isinstance(ctx_payload, dict) else {}
    target_title = str((ctx_payload.get("meta") or {}).get("title") or (src_ref.name if src_ref else out_dir.name))
    report_md = agent_report_md

    def _build_entries() -> dict[str, bytes]:
        planned_members = [
            "AGENT_REPORT.md",
            "manifest.json",
            "pipeline_steps.json",
            "environment_and_recent_jobs.json",
            "summaries/waveforms_and_spectra.json",
            *(f"raw_diagnostics/{fn}" for fn in raw_diags),
            *visuals.keys(),
            *probes.keys(),
        ]
        md_text = (
            report_md
            if report_md is not None
            else render_agent_report_markdown(
                debug_mode_scope=debug_scope,
                tester_note=str((fb or {}).get("note") or ""),
                focus_timestamp=str((fb or {}).get("focus_timestamp") or ""),
                target_title=target_title,
                pipeline_steps=steps_payload,
                env_snapshot=env_payload,
                autopsy=autopsy_payload,
                bundle_members=planned_members,
            )
        )
        entries: dict[str, bytes] = {
            "AGENT_REPORT.md": redact_text(md_text).encode("utf-8"),
            "manifest.json": _json_bytes(manifest),
            "pipeline_steps.json": _json_bytes(steps_payload),
            "environment_and_recent_jobs.json": _json_bytes(env_payload),
            "summaries/waveforms_and_spectra.json": _json_bytes(summaries),
        }
        for fname, payload in raw_diags.items():
            entries[f"raw_diagnostics/{fname}"] = _json_bytes(payload)
        for vname, png_bytes in visuals.items():
            entries[vname] = png_bytes
        for pname, wav_bytes in probes.items():
            entries[pname] = wav_bytes
        return entries

    truncated: list[str] = []
    size_bytes = _write_zip_payload(zip_path, _build_entries())

    if size_bytes > budget and probes:
        for pname in list(probes.keys()):
            if size_bytes <= budget:
                break
            probes.pop(pname, None)
            truncated.append(pname)
            manifest["bundle_budget"]["truncated_fields"] = list(truncated)
            size_bytes = _write_zip_payload(zip_path, _build_entries())

    if size_bytes > budget and visuals:
        for vname in list(visuals.keys()):
            if size_bytes <= budget:
                break
            visuals.pop(vname, None)
            truncated.append(vname)
            manifest["bundle_budget"]["truncated_fields"] = list(truncated)
            size_bytes = _write_zip_payload(zip_path, _build_entries())

    if size_bytes > budget:
        for key in list(summaries.keys()):
            if isinstance(summaries[key], dict) and "mel_summary" in summaries[key]:
                summaries[key]["mel_summary"] = {"truncated": True}
                truncated.append(f"summaries.{key}.mel_summary")
        manifest["bundle_budget"]["truncated_fields"] = list(truncated)
        size_bytes = _write_zip_payload(zip_path, _build_entries())

    if size_bytes > budget:
        if isinstance(autopsy_payload, dict) and "aligned_2s_timeline" in autopsy_payload:
            autopsy_payload["aligned_2s_timeline"] = []
            truncated.append("split_autopsy.aligned_2s_timeline")
        temporal = lr_trace.get("temporal_trace") if isinstance(lr_trace, dict) else None
        if isinstance(temporal, dict) and "window_timeline" in temporal:
            temporal["window_timeline"] = []
            truncated.append("lead_rhythm_trace.temporal_trace.window_timeline")
        role_cls = lr_trace.get("role_classification") if isinstance(lr_trace, dict) else None
        if isinstance(role_cls, dict):
            for sk in ("stream_a_midi", "stream_b_midi"):
                if isinstance(role_cls.get(sk), dict) and "sample_notes" in role_cls[sk]:
                    role_cls[sk]["sample_notes"] = []
                    truncated.append(f"lead_rhythm_trace.role_classification.{sk}.sample_notes")
        for key in list(summaries.keys()):
            if isinstance(summaries[key], dict):
                summaries[key]["waveform_envelope"] = []
                summaries[key]["stereo_pan_timeline"] = []
                truncated.append(f"summaries.{key}.waveforms")
        manifest["bundle_budget"]["truncated_fields"] = list(truncated)
        size_bytes = _write_zip_payload(zip_path, _build_entries())

    if size_bytes > budget:
        raw_diags.clear()
        if isinstance(env_payload.get("server_log"), dict):
            env_payload["server_log"]["tail"] = "(truncated)"
        truncated.append("raw_diagnostics/*")
        manifest["bundle_budget"]["truncated_fields"] = list(truncated)
        _write_zip_payload(zip_path, _build_entries())

    return zip_path


def _copy_export_zip(src_zip: Path, export_dir: str | Path, base_name: str, suffix_tag: str) -> Path:
    edir = Path(export_dir)
    edir.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (base_name or "").strip()) or "stems"
    safe = safe[:80].rstrip(" .")
    candidate = edir / f"{safe}_{suffix_tag}.zip"
    idx = 2
    while candidate.exists():
        candidate = edir / f"{safe}_{suffix_tag} ({idx}).zip"
        idx += 1
    shutil.copy2(src_zip, candidate)
    return candidate


def export_run_debug_bundle(
    run_dir: str | Path | None,
    *,
    export_dir: str | Path | None = None,
    data_dir: str | Path | None = None,
    base_name: str = "song",
    artifacts: Mapping[str, Any] | None = None,
    live_mixer_state: dict[str, Any] | None = None,
    ui_session_summary: dict[str, Any] | None = None,
    tester_note: str = "",
    focus_timestamp: str = "",
    include_audio_probes: bool = True,
    use_basic_pitch: bool = True,
    scope: Literal["general", "lead_rhythm"] = "lead_rhythm",
    log_paths: list[Path] | None = None,
    page_error_tb: str | None = None,
) -> dict[str, Any]:
    """One-call exporter supporting both song runs and session-only / failed-job packs."""
    rdir = Path(run_dir) if run_dir is not None else None
    all_arts = collect_all_run_artifacts(rdir, artifacts) if (rdir and rdir.is_dir()) else {}
    inferred_data_dir = Path(data_dir) if data_dir is not None else (rdir.parent if rdir else None)

    ui_summary = dict(ui_session_summary or {})
    ui_summary["debug_scope"] = scope
    if live_mixer_state:
        ui_summary["live_mixer_state"] = live_mixer_state

    env_snapshot = collect_environment_and_jobs_snapshot(
        inferred_data_dir,
        ui_session_summary=ui_summary,
        log_paths=log_paths,
        page_error_tb=page_error_tb,
    )

    lr_trace: dict[str, Any] = {}
    if rdir and rdir.is_dir() and all_arts.get("guitar"):
        lr_trace = collect_readonly_lead_rhythm_trace(
            rdir, all_arts, use_basic_pitch=use_basic_pitch
        )

    loaded_stems: dict[str, tuple[np.ndarray, int]] = {}
    for stem_name in ("guitar", "lead_guitar", "rhythm_guitar", "vocals", "bass", "drums"):
        sp = all_arts.get(stem_name)
        if sp and sp.is_file():
            with contextlib.suppress(Exception):
                st, sr = _load_audio_2d(sp)
                loaded_stems[stem_name] = (st, sr)

    autopsy = (
        compute_full_split_autopsy(rdir, loaded_stems, lr_trace, artifacts=all_arts)
        if (rdir and rdir.is_dir())
        else {"has_guitar": False, "has_split": False, "anomaly_flags": []}
    )
    session_ctx = _build_session_context(
        rdir,
        live_mixer_state=live_mixer_state,
        tester_note=tester_note,
        focus_timestamp=focus_timestamp,
    )
    meta_cfg = (session_ctx.get("meta") or {}).get("config")
    focus_sec = parse_timestamp_sec(focus_timestamp or tester_note)
    probes = (
        build_audio_probe_clips(loaded_stems, focus_sec=focus_sec, autopsy=autopsy)
        if (include_audio_probes and loaded_stems)
        else {}
    )

    src_audio = (session_ctx.get("meta") or {}).get("source_audio_path")
    src_path = Path(str(src_audio)) if src_audio and Path(str(src_audio)).is_file() else None
    suffix_tag = "debug_pack" if scope == "general" else "debug_telemetry"

    if rdir is not None and rdir.is_dir():
        bundle_path = write_debug_telemetry_bundle(
            output_dir=rdir,
            input_audio_path=src_path,
            original_source_path=src_path or (rdir / str(base_name)),
            config=meta_cfg,
            artifacts={k: str(v) for k, v in all_arts.items()},
            lead_rhythm_trace=lr_trace,
            split_autopsy=autopsy,
            session_context=session_ctx,
            audio_probes=probes,
            env_and_jobs_snapshot=env_snapshot,
            debug_scope=scope,
        )
        exported_path = (
            _copy_export_zip(bundle_path, export_dir, base_name, suffix_tag)
            if export_dir is not None
            else None
        )
    else:
        with tempfile.TemporaryDirectory() as tmp:
            bundle_tmp = write_debug_telemetry_bundle(
                output_dir=Path(tmp),
                config=meta_cfg,
                artifacts={},
                lead_rhythm_trace=lr_trace,
                split_autopsy=autopsy,
                session_context=session_ctx,
                audio_probes=probes,
                env_and_jobs_snapshot=env_snapshot,
                debug_scope=scope,
            )
            if export_dir is not None:
                exported_path = _copy_export_zip(bundle_tmp, export_dir, base_name, suffix_tag)
                bundle_path = exported_path
            elif inferred_data_dir is not None:
                inferred_data_dir.mkdir(parents=True, exist_ok=True)
                bundle_path = inferred_data_dir / BUNDLE_FILENAME
                shutil.copy2(bundle_tmp, bundle_path)
                exported_path = None
            else:
                raise ValueError("export_dir or data_dir required when run_dir is None")

    report = validate_debug_telemetry_bundle(bundle_path)
    return {
        "bundle_path": bundle_path,
        "exported_path": exported_path,
        "size_bytes": report["size_bytes"],
        "members": report["members"],
        "autopsy": autopsy,
        "manifest": report["manifest"],
        "env_snapshot": env_snapshot,
    }


def export_general_debug_pack(
    *,
    run_dir: str | Path | None = None,
    export_dir: str | Path | None = None,
    data_dir: str | Path | None = None,
    base_name: str = "session",
    artifacts: Mapping[str, Any] | None = None,
    live_mixer_state: dict[str, Any] | None = None,
    ui_session_summary: dict[str, Any] | None = None,
    tester_note: str = "",
    focus_timestamp: str = "",
    include_audio_probes: bool = True,
    use_basic_pitch: bool = False,
    log_paths: list[Path] | None = None,
    page_error_tb: str | None = None,
) -> dict[str, Any]:
    """Export a complete General (Steps 1-9 + jobs + logs + AGENT_REPORT.md) Debug Pack."""
    return export_run_debug_bundle(
        run_dir,
        export_dir=export_dir,
        data_dir=data_dir,
        base_name=base_name,
        artifacts=artifacts,
        live_mixer_state=live_mixer_state,
        ui_session_summary=ui_session_summary,
        tester_note=tester_note,
        focus_timestamp=focus_timestamp,
        include_audio_probes=include_audio_probes,
        use_basic_pitch=use_basic_pitch,
        scope="general",
        log_paths=log_paths,
        page_error_tb=page_error_tb,
    )


def validate_debug_telemetry_bundle(
    zip_path: str | Path,
    *,
    max_bytes: int | None = None,
) -> dict[str, Any]:
    """Verify ZIP integrity, schema completeness, redaction, and size limit."""
    p = Path(zip_path)
    if not p.is_file():
        raise FileNotFoundError(f"Debug telemetry bundle not found: {p}")
    size_bytes = p.stat().st_size
    if size_bytes <= 0:
        raise ValueError("Debug telemetry bundle is empty")
    budget = int(max_bytes if max_bytes is not None else debug_telemetry_max_bytes())
    if size_bytes > budget:
        raise ValueError(f"Debug telemetry bundle exceeds budget ({size_bytes} > {budget})")

    with zipfile.ZipFile(p, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise ValueError(f"Corrupted ZIP member: {bad}")
        names = set(zf.namelist())
        if "manifest.json" not in names or "summaries/waveforms_and_spectra.json" not in names:
            raise ValueError(f"Missing required bundle files; found {sorted(names)}")

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        for required_key in (
            "schema_version",
            "provenance_and_leakage_audit",
            "stem_metrics",
            "bleed_estimates",
            "lead_rhythm_trace",
            "bundle_budget",
        ):
            if required_key not in manifest:
                raise ValueError(f"manifest.json missing required key: {required_key}")

        for member in sorted(names):
            raw = zf.read(member)
            if member.endswith(".json"):
                text = raw.decode("utf-8")
                json.loads(text)
                if _ABS_USER_PATH_RE.search(text) or _ABS_TMP_PATH_RE.search(text):
                    raise ValueError(f"Unredacted absolute path found in {member}")
            elif member.endswith(".md"):
                text = raw.decode("utf-8")
                if _ABS_USER_PATH_RE.search(text) or _ABS_TMP_PATH_RE.search(text):
                    raise ValueError(f"Unredacted absolute path found in {member}")
            elif member.endswith(".png"):
                if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise ValueError(f"Invalid PNG header in {member}")
            elif member.endswith(".wav"):
                if not raw.startswith(b"RIFF") or len(raw) <= 44:
                    raise ValueError(f"Invalid WAV probe header/payload in {member}")

    return {
        "valid": True,
        "size_bytes": size_bytes,
        "members": sorted(names),
        "manifest": manifest,
    }
