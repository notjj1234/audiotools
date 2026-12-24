"""Lead vs Rhythm guitar post-process for Demucs guitar stems.

Spatial + register (STFT band) candidates, then Basic Pitch role features with a
confidence gate. HPSS spectral pairs are kept for diagnostics only and never
emitted as Lead/Rhythm. A high-versus-low register pair is still computed and
then withheld; it is never written as Lead and Rhythm. Emits lead_guitar /
rhythm_guitar only when confident; always keeps the original guitar stem when
attempted. A split whose two parts differ by more than
``LEVEL_BALANCE_MAX_DB`` while each is actually playing is withheld in every
emit mode; that gap is a leftover, not a second guitar.

Root cause (2026-07-17): most real two-guitar mixes are not hard-panned to
opposite channels (that is a stylistic choice, not the norm), yet
``build_spatial_pair``'s admission gate was a single raw L/R sample-correlation
ceiling (``SPATIAL_CORR_MAX``). Raw correlation of a stereo mix of two
*independent* sources panned with coefficients (p, 1-p) is ``2p(1-p) /
(p^2 + (1-p)^2)`` — it rises toward 1.0 as panning approaches center
*regardless of how different the underlying content is* (e.g. two fully
independent tones panned 55/45 already correlate ~0.98). So the old gate
conflated "one guitar duplicated identically into both channels" (corr -> 1.0,
truly inseparable) with "two genuinely distinct guitars mixed with mild/no hard
panning" (corr can also land at 0.92-0.99, but the channels are NOT identical).
Everything short of hard panning was rejected before role classification ever
ran, matching the eval README's documented ambiguous cases.

Published solo/accompaniment guitar research (Foulon et al. 2013, "Automatic
Classification of Guitar Playing Modes"; Pati & Lerch 2017, "A Dataset and
Method for Electric Guitar Solo Detection in Rock Music") shows that
predominant-pitch strength/confidence, computed directly on a signal, reliably
discriminates a foregrounded melodic (lead) voice from denser/chordal
(rhythm) material *without first splitting the audio into two streams* via
panning or spectral means. That evidence is independent of how the mix is
panned, so it can rescue exactly the high-correlation-but-genuinely-distinct
case above: ``build_spatial_pair`` now allows a higher correlation ceiling
(``SPATIAL_CORR_RELAXED_MAX``) only when each channel's dominant spectral peak
("predominant pitch" proxy; no split required) diverges by at least
``PITCH_DIVERGENCE_SEMITONES_MIN`` semitones and at least one channel has a
clear-enough peak (``PITCH_CONFIDENCE_MIN``). Identical/near-identical channels
(mono duplicated into both) always show zero divergence, so they remain
rejected — the existing "prefer ambiguous over wrong" guarantee is unchanged:
this only widens *evidence* for admitting a candidate pair, the separability
floor and role-margin gates downstream still decide whether to actually emit.
No new dependency was added: the peak-picking helper is plain FFT (same style
as ``score_candidate_pair`` / ``_spectral_centroid_hz`` already in this file).
True same-register, fully-simultaneous, dead-centered (identical L=R) overlap
of two guitars remains architecturally unsolvable without a trained source
separator — that case correctly stays ``ambiguous`` (out of scope here; adding
such a model was explicitly excluded).

v2 (2026-11-24, REVIEW_AND_PLAN.md LR-1/LR-2):

- Every emitted stem is **stereo** and covers the **whole song**. Candidate
  streams are rendered with STFT masks in 30 s blocks (bounded RAM), never by
  per-sample L/R switching (which distorted hard-panned parts) and never by
  padding a 90 s analysis window with silence.
- Spatial = per-bin pan-index mask; Mid/Side = per-bin "centered and in phase"
  mask applied to both channels (the rhythm keeps its width).
- New **temporal** method: short windows are scored lead-like or rhythm-like
  from predominant-pitch confidence (pYIN), pitch-class concentration, register,
  pitch movement (bends/vibrato), with vocal energy (from the vocal stem) blocking
  pitch credit, then smoothed into sections. Lead = guitar during lead sections, Rhythm = the rest,
  so Lead + Rhythm sums back to the guitar stem. When a confident simultaneous
  (spatial / mid-side) split exists, it is used inside lead sections.
- Near-silent guitar stems are skipped. Every outcome carries a ``reason_code``
  and a plain ``user_message`` the UI shows when the guitar is kept whole.
"""

from __future__ import annotations

import contextlib
import itertools
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

import numpy as np
import soundfile as sf

Outcome = Literal["lead_rhythm", "ambiguous", "skipped"]
Method = Literal[
    "spatial", "midside", "register", "spectral", "temporal", "repetition", "melody", "none"
]
# confident:    emit only when every gate passes.
# prefer_split: what the app uses when the person ticks "Split lead and rhythm":
#               emit whenever two distinct parts were found, even if which one is
#               the lead is a best guess (flagged, and swappable in the mixer).
#               Still keeps one Guitar when there is only one part.
# best_effort:  still writes a left/right or center/wide split that missed the
#               confidence gate. A high-versus-low register cut is withheld.
EmitMode = Literal["confident", "prefer_split", "best_effort"]
EMIT_MODES = ("confident", "prefer_split", "best_effort")


def resolve_lead_rhythm_mode(
    lead_rhythm_mode: str | None = None,
    *,
    lead_rhythm: bool = False,
) -> EmitMode:
    """Map API/UI flags to emit policy. Default is confident-only emit."""
    if lead_rhythm_mode is not None and str(lead_rhythm_mode).strip():
        mode = str(lead_rhythm_mode).strip().lower()
        if mode not in EMIT_MODES:
            raise ValueError(
                f"lead_rhythm_mode must be one of {', '.join(EMIT_MODES)}, got {lead_rhythm_mode!r}"
            )
        return mode  # type: ignore[return-value]
    if lead_rhythm:
        return "best_effort"
    return "confident"

SEPARABILITY_FLOOR = 0.22
ROLE_MARGIN_MIN = 0.18
# HPSS harmonic/residual is not musically Lead/Rhythm; spectral pairs are
# diagnostics-only (never emitted) unless allow_spectral_emit is explicitly on.
SPECTRAL_SEPARABILITY_FLOOR = 0.55
SPECTRAL_ROLE_MARGIN_MIN = 0.28
REGISTER_SEPARABILITY_FLOOR = 0.28
MIDSIDE_SEPARABILITY_FLOOR = 0.22
ANALYZE_WINDOW_SEC = 90.0
SPATIAL_BALANCE_MIN = 0.12
SPATIAL_CORR_MAX = 0.92
REGISTER_CROSSOVER_HZ = 400.0
# Side channel must carry some energy vs Mid (rejects true mono / L≡R).
MIDSIDE_SIDE_RATIO_MIN = 0.04

# Pitch-divergence evidence (spatial-split-independent) that can rescue a
# mildly-panned-but-genuinely-distinct pair above SPATIAL_CORR_MAX — see the
# module docstring "Root cause" note. Never overrides SPATIAL_CORR_RELAXED_MAX,
# so identical/near-identical channels (mono duplicated) are still rejected.
SPATIAL_CORR_RELAXED_MAX = 0.985
PITCH_DIVERGENCE_SEMITONES_MIN = 3.0
PITCH_CONFIDENCE_MIN = 0.08
PITCH_PROXY_FMIN_HZ = 70.0
PITCH_PROXY_FMAX_HZ = 1500.0

# Below this mean level the guitar stem is treated as absent (no split attempt).
GUITAR_PRESENT_DBFS_MIN = -50.0
# Pan-index clusters closer than this carry no usable left/right evidence.
SPATIAL_PAN_SPREAD_MIN = 0.05
# Width of the pan-index sigmoid as a fraction of the cluster spread.
SPATIAL_SOFTNESS_FRACTION = 0.1
# STFT render settings (blocks bound RAM on long songs).
RENDER_N_FFT = 2048
RENDER_HOP = 512
RENDER_BLOCK_SEC = 30.0
RENDER_OVERLAP_SEC = 1.0
# A rendered stream quieter than this vs the source counts as empty.
STREAM_EMPTY_RATIO = 0.02
# Playing-level gap (active frames only). Wider than this, the quieter stream
# is a leftover and the split is withheld in every emit mode.
LEVEL_BALANCE_MAX_DB = 12.0
# Simultaneous (spatial / mid-side) splits: both parts play all song long, so
# the quieter stream must carry a real share of the guitar energy. Measured on
# real runs (2026-12-18 debug pack): leftover splits sat at 2-5 %, genuine
# two-guitar splits at 22-26 %. Brief bursts can keep the playing-level gap
# under LEVEL_BALANCE_MAX_DB, so this catches the leftover case that gap misses.
SIMULTANEOUS_MIN_ENERGY_SHARE = 0.08
# Transcription mask for a near-mono guitar (no usable left/right or center/wide
# split). Split pitch is MIDI 58. A real lead is many moving upper notes, and
# it has to carry a few percent of the stem or the mask is just a leftover.
MELODY_SPLIT_MIDI = 58
MELODY_MIN_UPPER_EVENTS = 20
MELODY_MIN_PITCH_SPAN = 2
MELODY_MIN_PART_ENERGY_SHARE = 0.03
# Share of the input, during the lead notes only, that the lead stem must capture.
# A short solo is a small fraction of a long song, so this is not a whole-song floor.
MELODY_MIN_ACTIVE_SHARE = 0.15
# A vocal this present in the guitar stem will be transcribed as the lead line.
MELODY_VOCAL_OVERLAP_MAX = 0.45
# Lead and rhythm pitch ranges closer than this, while both are playing, are one part.
MELODY_SAME_REGISTER_SEMITONES = 4
MELODY_CHUNK_SEC = 60.0
MELODY_CONTOUR_BINS = 264
MELODY_MIDI_ORIGIN = 21
MELODY_FPS = 22050 / 256
_MELODY_COMBS: dict[tuple[int, int, float], np.ndarray] = {}

# Temporal (who-plays-when) segmentation.
TEMPORAL_ANALYSIS_SR = 11025
# pYIN at 11 kHz: 1024-sample frame (~93 ms < 1 vibrato period) and 512-sample
# hop (~46 ms, ~21.5 Hz frame rate, ~10.8 Hz Nyquist) so 4.5–7.5 Hz guitar vibrato
# and bends are not smeared inside one frame or aliased away, at fast CPU cost.
TEMPORAL_ANALYSIS_FRAME = 1024
TEMPORAL_ANALYSIS_HOP = 512
TEMPORAL_WIN_SEC = 2.0
TEMPORAL_HOP_SEC = 1.0
# Pati and Lerch closing; C3-E3 in MIDI, where register alone does not mark Lead.
TEMPORAL_LOW_REG_MIDI = (48.0, 52.0)
TEMPORAL_FADE_SEC = 0.15
TEMPORAL_MIN_ROLE_SEC = 6.0
TEMPORAL_MIN_ROLE_SHARE = 0.05
# Between-cluster share of lead-score variance (1D 2-means). A single
# Gaussian gives ~0.64, so this asks for genuinely two-sided material.
TEMPORAL_R2_MIN = 0.7
# Lead sections must sound clearly more single-voiced than rhythm sections.
TEMPORAL_LEAD_VOICED_MIN = 0.3
TEMPORAL_VOICED_GAP_MIN = 0.08
TEMPORAL_ACTIVE_DB = -35.0


@dataclass
class LeadRhythmThresholds:
    """Tunable gates for eval/CLI ablation (defaults match module constants)."""

    separability_floor: float = SEPARABILITY_FLOOR
    role_margin_min: float = ROLE_MARGIN_MIN
    spectral_separability_floor: float = SPECTRAL_SEPARABILITY_FLOOR
    spectral_role_margin_min: float = SPECTRAL_ROLE_MARGIN_MIN
    register_separability_floor: float = REGISTER_SEPARABILITY_FLOOR
    midside_separability_floor: float = MIDSIDE_SEPARABILITY_FLOOR
    midside_side_ratio_min: float = MIDSIDE_SIDE_RATIO_MIN
    analyze_window_sec: float = ANALYZE_WINDOW_SEC
    # Spectral emit quarantined by default (HPSS ≠ Lead/Rhythm).
    allow_spectral_emit: bool = False
    # Repetition (loop under a changing line) stays off unless asked.
    allow_repetition_emit: bool = False
    spatial_balance_min: float = SPATIAL_BALANCE_MIN
    spatial_corr_max: float = SPATIAL_CORR_MAX
    spatial_corr_relaxed_max: float = SPATIAL_CORR_RELAXED_MAX
    pitch_divergence_semitones_min: float = PITCH_DIVERGENCE_SEMITONES_MIN
    pitch_confidence_min: float = PITCH_CONFIDENCE_MIN
    guitar_present_dbfs_min: float = GUITAR_PRESENT_DBFS_MIN
    temporal_enabled: bool = True
    temporal_r2_min: float = TEMPORAL_R2_MIN
    temporal_min_role_sec: float = TEMPORAL_MIN_ROLE_SEC
    temporal_min_role_share: float = TEMPORAL_MIN_ROLE_SHARE
    level_balance_max_db: float = LEVEL_BALANCE_MAX_DB
    simultaneous_min_energy_share: float = SIMULTANEOUS_MIN_ENERGY_SHARE

    @classmethod
    def from_env(cls, base: LeadRhythmThresholds | None = None) -> LeadRhythmThresholds:
        """Overlay ATT_LR_* environment variables onto defaults or ``base``."""
        t = base or cls()
        mapping = {
            "ATT_LR_SEPARABILITY_FLOOR": ("separability_floor", float),
            "ATT_LR_ROLE_MARGIN_MIN": ("role_margin_min", float),
            "ATT_LR_SPECTRAL_SEPARABILITY_FLOOR": ("spectral_separability_floor", float),
            "ATT_LR_SPECTRAL_ROLE_MARGIN_MIN": ("spectral_role_margin_min", float),
            "ATT_LR_REGISTER_SEPARABILITY_FLOOR": ("register_separability_floor", float),
            "ATT_LR_MIDSIDE_SEPARABILITY_FLOOR": ("midside_separability_floor", float),
            "ATT_LR_MIDSIDE_SIDE_RATIO_MIN": ("midside_side_ratio_min", float),
            "ATT_LR_ANALYZE_WINDOW_SEC": ("analyze_window_sec", float),
            "ATT_LR_ALLOW_SPECTRAL_EMIT": ("allow_spectral_emit", _env_bool),
            "ATT_LR_ALLOW_REPETITION": ("allow_repetition_emit", _env_bool),
            "ATT_LR_SPATIAL_CORR_RELAXED_MAX": ("spatial_corr_relaxed_max", float),
            "ATT_LR_PITCH_DIVERGENCE_SEMITONES_MIN": (
                "pitch_divergence_semitones_min",
                float,
            ),
            "ATT_LR_PITCH_CONFIDENCE_MIN": ("pitch_confidence_min", float),
            "ATT_LR_GUITAR_PRESENT_DBFS_MIN": ("guitar_present_dbfs_min", float),
            "ATT_LR_TEMPORAL_ENABLED": ("temporal_enabled", _env_bool),
            "ATT_LR_TEMPORAL_R2_MIN": ("temporal_r2_min", float),
            "ATT_LR_TEMPORAL_MIN_ROLE_SEC": ("temporal_min_role_sec", float),
            "ATT_LR_LEVEL_BALANCE_MAX_DB": ("level_balance_max_db", float),
            "ATT_LR_SIMULTANEOUS_MIN_ENERGY_SHARE": ("simultaneous_min_energy_share", float),
        }
        updates: dict[str, Any] = {}
        for env_key, (field_name, caster) in mapping.items():
            raw = os.environ.get(env_key)
            if raw is None or raw == "":
                continue
            updates[field_name] = caster(raw)
        return replace(t, **updates) if updates else t


def _env_bool(raw: str) -> bool:
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class LeadRhythmDiagnostics:
    """Diagnostics for an attempted lead/rhythm split."""

    outcome: Outcome
    reason: str
    attempted: bool = True
    separability_score: float | None = None
    role_confidence: float | None = None
    method: Method = "none"
    correlation: float | None = None
    balance_ratio: float | None = None
    # True when Lead/Rhythm WAVs were written despite failed gates (best-effort).
    forced_emit: bool = False
    low_confidence: bool = False
    features: dict[str, Any] = field(default_factory=dict)
    # Short machine code + plain sentence for the mixer (see user_message_for).
    reason_code: str = ""
    user_message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def write_json(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not self.reason_code:
            self.reason_code = _infer_reason_code(self)
        if not self.user_message:
            self.user_message = user_message_for(
                self.reason_code,
                method=self.method,
                features=self.features,
            )
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return path


REASON_CODES = (
    "missing",
    "not_present",
    "too_short",
    "one_part",
    "overlap",
    "unclear_roles",
    "split",
    "split_low_confidence",
    "split_labels_unsure",
    "register_withheld",
    "level_imbalance",
    "vocal_overlap",
    "same_register",
)
SPLIT_REASON_CODES = frozenset({"split", "split_low_confidence", "split_labels_unsure"})

_METHOD_PHRASE = {
    "temporal": "when each part plays",
    "spatial": "where each guitar sits left and right in the mix",
    "midside": "centered versus wide placement in the mix",
    "register": "high versus low range",
    "spectral": "tone (experimental)",
    "repetition": "a repeating part under a changing line",
    "melody": "the notes each part plays",
}


def _format_mmss(seconds: float) -> str:
    seconds = max(0, round(float(seconds)))
    return f"{seconds // 60}:{seconds % 60:02d}"


def lead_section_summary(features: dict[str, Any] | None, *, limit: int = 3) -> str:
    """'1:12–1:40, 3:05–3:30' for temporal splits; empty otherwise."""
    temporal = (features or {}).get("temporal") or {}
    if temporal.get("confident") is False:
        return ""
    spans = [
        s for s in temporal.get("segments", []) if isinstance(s, dict) and s.get("role") == "lead"
    ]
    parts = [f"{_format_mmss(s['start'])}–{_format_mmss(s['end'])}" for s in spans[:limit]]
    if len(spans) > limit:
        parts.append(f"+{len(spans) - limit} more")
    return ", ".join(parts)


def user_message_for(
    reason_code: str,
    *,
    method: str = "none",
    features: dict[str, Any] | None = None,
) -> str:
    """Plain-language sentence shown in the mixer for a split outcome."""
    if reason_code == "missing":
        return "No guitar track was made for this song, so there was nothing to split."
    if reason_code == "not_present":
        return "The guitar track is almost silent, so it was kept as one Guitar track."
    if reason_code == "too_short":
        return "The guitar part is too short to tell lead from rhythm, so it was kept as one Guitar track."
    if reason_code == "one_part":
        return "Only one guitar part was found, so it was kept as one Guitar track."
    if reason_code == "unclear_roles":
        return (
            "Two guitar parts were found, but it wasn't clear which one is the lead, "
            "so they were kept together as one Guitar track."
        )
    if reason_code == "overlap":
        return (
            "Both guitars are in the center and playing at the same time. "
            "Splitting them would add clicks, dropouts, and musical noise, which is "
            "worse for practice than still hearing the other part. This stays one Guitar track."
        )
    if reason_code == "register_withheld":
        return (
            "A high-versus-low cut was not used as Lead and Rhythm, so this stays one Guitar track."
        )
    if reason_code == "level_imbalance":
        feats = features or {}
        gap = feats.get("level_gap_db")
        minority = feats.get("minority_energy_share")
        if (
            minority is not None
            and gap is not None
            and float(minority) < SIMULTANEOUS_MIN_ENERGY_SHARE
            and float(gap) < LEVEL_BALANCE_MAX_DB
        ):
            return (
                "The quieter part was leftover stereo width, not a second guitar, "
                "so this stays one Guitar track."
            )
        return (
            "One part was much quieter than the other while it was playing, "
            "so this stays one Guitar track."
        )
    if reason_code == "vocal_overlap":
        return (
            "The vocal is too present in the guitar track, so it stays one Guitar track."
        )
    if reason_code == "same_register":
        return (
            "Both parts sit in the same range in the center, so this stays one Guitar track."
        )
    phrase = _METHOD_PHRASE.get(str(method), "the guitar's playing style")
    simultaneous = (features or {}).get("simultaneous_method")
    if method == "temporal" and simultaneous in _METHOD_PHRASE:
        phrase = f"{phrase} and {_METHOD_PHRASE[simultaneous]}"
    sections = lead_section_summary(features) if method == "temporal" else ""
    where = f" Lead found at {sections}." if sections else ""
    if reason_code == "split_labels_unsure":
        return (
            f"Two guitar parts were found and split (by {phrase}). It wasn't certain "
            "which one is the lead, so the labels are a best guess: use Swap if "
            f"they're the wrong way round.{where}"
        )
    if reason_code == "split_low_confidence":
        return (
            f"Split into Lead and Rhythm as a best guess (by {phrase}); the labels may "
            f"be wrong.{where}"
        )
    return f"Split into Lead and Rhythm by {phrase}.{where}"


def infer_reason_code(
    outcome: str,
    method: str,
    *,
    forced_emit: bool = False,
    low_confidence: bool = False,
) -> str:
    """Reason code for diagnostics written before ``reason_code`` existed."""
    if outcome == "lead_rhythm":
        return "split_low_confidence" if (forced_emit or low_confidence) else "split"
    if method == "register":
        return "register_withheld"
    if outcome == "skipped":
        return "missing"
    if method in ("spatial", "midside"):
        return "overlap"
    return "one_part"


def _infer_reason_code(diag: LeadRhythmDiagnostics) -> str:
    return infer_reason_code(
        diag.outcome,
        diag.method,
        forced_emit=diag.forced_emit,
        low_confidence=diag.low_confidence,
    )


@dataclass
class _CandidatePair:
    method: Method
    a: np.ndarray  # mono float32
    b: np.ndarray
    sr: int
    separability: float
    correlation: float | None = None
    balance_ratio: float | None = None
    detail: str = ""
    pitch_evidence: dict[str, float] | None = None
    # Full-length (n, 2) renders written as the stems; a/b above are analysis
    # monos (first analyze window). ``render`` produces the full-length pair on
    # demand, so only the chosen candidate is rendered for the whole song.
    a_stereo: np.ndarray | None = None
    b_stereo: np.ndarray | None = None
    render: Any = None

    def full_stereo(self) -> tuple[np.ndarray, np.ndarray]:
        if self.render is not None:
            self.a_stereo, self.b_stereo = self.render()
            self.render = None
        a = self.a_stereo if self.a_stereo is not None else _mono_to_stereo(self.a)
        b = self.b_stereo if self.b_stereo is not None else _mono_to_stereo(self.b)
        return np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)


def _stratified_slices(data: np.ndarray, sr: int, window_sec: float) -> list[tuple[int, int]]:
    """(start, end) sample spans across ``data`` within ``window_sec`` budget."""
    budget = max(int(max(0.5, float(window_sec)) * sr), 1024)
    n = len(data)
    if n <= budget:
        return [(0, n)]
    min_chunk = max(RENDER_N_FFT * 4, sr // 2)
    n_strata = min(6, max(1, budget // min_chunk))
    if n_strata <= 1:
        return [(0, budget)]
    chunk = budget // n_strata
    step = max(1, chunk // 4)
    spans: list[tuple[int, int]] = []
    for i in range(n_strata):
        s0 = (i * n) // n_strata
        s1 = ((i + 1) * n) // n_strata
        if s1 - s0 <= chunk:
            spans.append((s0, s1))
        else:
            best_start = s0
            best_e = -1.0
            for pos in range(s0, s1 - chunk + 1, step):
                e = float(np.mean(np.square(data[pos : pos + chunk], dtype=np.float64)))
                if e > best_e:
                    best_e = e
                    best_start = pos
            spans.append((best_start, best_start + chunk))
    return spans


def _join_spans(data: np.ndarray, spans: list[tuple[int, int]], sr: int) -> np.ndarray:
    if len(spans) == 1:
        s0, s1 = spans[0]
        return data[s0:s1]
    n_strata = len(spans)
    slices: list[np.ndarray] = []
    for i, (s0, s1) in enumerate(spans):
        seg = data[s0:s1].copy()
        fade = min(max(16, int(0.01 * sr)), max(1, len(seg) // 8))
        if fade > 1 and len(seg) > 2 * fade:
            ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade, dtype=np.float32))
            shape = (-1, 1) if seg.ndim == 2 else (-1,)
            if i > 0:
                seg[:fade] *= ramp.reshape(shape)
            if i < n_strata - 1:
                seg[-fade:] *= ramp[::-1].reshape(shape)
        slices.append(seg)
    return np.concatenate(slices, axis=0)


def _sample_across_track(data: np.ndarray, sr: int, window_sec: float) -> np.ndarray:
    """Stratified active slices across ``data`` within ``window_sec`` budget."""
    return _join_spans(data, _stratified_slices(data, sr, window_sec), sr)


def _analysis_window(data: np.ndarray, sr: int, thr: LeadRhythmThresholds) -> np.ndarray:
    return _sample_across_track(data, sr, thr.analyze_window_sec)


def _mean_spectrum(mono: np.ndarray, sr: int, max_frames: int = 32) -> tuple[np.ndarray, np.ndarray]:
    """Mean Hann FFT magnitude across strided frames spanning ``mono``."""
    x = np.asarray(mono, dtype=np.float32).reshape(-1)
    n = len(x)
    win = min(n, max(2048, min(16384, int(sr))))
    if win < 64:
        return np.zeros(0, dtype=np.float64), np.zeros(0, dtype=np.float64)
    freqs = np.fft.rfftfreq(win, 1.0 / sr)
    hann = np.hanning(win).astype(np.float32)
    if n <= win:
        return np.abs(np.fft.rfft(x * hann)), freqs
    n_frames = min(max_frames, max(2, n // (win // 2)))
    starts = np.linspace(0, n - win, n_frames, dtype=int)
    frames = np.stack([x[s : s + win] for s in starts], axis=0) * hann[None, :]
    mags = np.abs(np.fft.rfft(frames, axis=1))
    weights = np.sqrt(np.mean(np.square(frames, dtype=np.float64), axis=1)) + 1e-12
    spec = np.sum(mags * weights[:, None], axis=0) / float(np.sum(weights))
    return spec, freqs


def _stereo_analysis_mono(stereo: np.ndarray) -> np.ndarray:
    """Mono view for scoring: Mid, or Side when the stream is mostly out of phase."""
    st = np.asarray(stereo, dtype=np.float32)
    mid = (st[:, 0] + st[:, 1]) * 0.5
    side = (st[:, 0] - st[:, 1]) * 0.5
    return (mid if _rms(mid) >= _rms(side) else side).astype(np.float32)


def stft_mask_render(
    stereo: np.ndarray,
    sr: int,
    mask_fn: Any,
    *,
    n_fft: int = RENDER_N_FFT,
    hop: int = RENDER_HOP,
    block_sec: float = RENDER_BLOCK_SEC,
    overlap_sec: float = RENDER_OVERLAP_SEC,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Split a stereo signal into two stereo streams with a soft STFT mask.

    ``mask_fn(spec_left, spec_right, freqs) -> mask_a`` (values in [0, 1]). The
    same mask is applied to both channels, so each stream keeps its stereo
    placement, and ``a + b`` reconstructs the input. Processed in overlapping
    blocks with linear crossfades so long songs never hold a full-song STFT.
    """
    import librosa

    st = np.asarray(stereo, dtype=np.float32)
    n = len(st)
    out_a = np.zeros((n, 2), dtype=np.float32)
    out_b = np.zeros((n, 2), dtype=np.float32)
    weight = np.zeros(n, dtype=np.float32)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    block = max(int(block_sec * sr), n_fft * 4)
    ov = max(int(overlap_sec * sr), hop * 2)
    start = 0
    while start < n:
        end = min(n, start + block + ov)
        seg = st[start:end]
        seg_len = len(seg)
        if seg_len < n_fft:
            seg = np.pad(seg, ((0, n_fft - seg_len), (0, 0)))
        spec_l = librosa.stft(seg[:, 0], n_fft=n_fft, hop_length=hop)
        spec_r = librosa.stft(seg[:, 1], n_fft=n_fft, hop_length=hop)
        mask = np.clip(np.asarray(mask_fn(spec_l, spec_r, freqs), dtype=np.float32), 0.0, 1.0)
        a_l = librosa.istft(spec_l * mask, hop_length=hop, length=len(seg))[:seg_len]
        a_r = librosa.istft(spec_r * mask, hop_length=hop, length=len(seg))[:seg_len]
        # The masks sum to 1 and the ISTFT is linear, so the second stream is
        # the input minus the first: half the inverse transforms, exact sum.
        b_l = seg[:seg_len, 0] - a_l
        b_r = seg[:seg_len, 1] - a_r
        w = np.ones(seg_len, dtype=np.float32)
        if start > 0:
            w[:ov] = np.linspace(0.0, 1.0, ov, dtype=np.float32)
        if end < n:
            w[-ov:] = np.minimum(w[-ov:], np.linspace(1.0, 0.0, ov, dtype=np.float32))
        out_a[start:end] += w[:, None] * np.column_stack([a_l, a_r])
        out_b[start:end] += w[:, None] * np.column_stack([b_l, b_r])
        weight[start:end] += w
        if end >= n:
            break
        start += block
    weight = np.maximum(weight, 1e-6)[:, None]
    return out_a / weight, out_b / weight


def _weighted_two_means(values: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    """1D weighted 2-means; returns (low_center, high_center)."""
    v = np.asarray(values, dtype=np.float64).reshape(-1)
    w = np.asarray(weights, dtype=np.float64).reshape(-1)
    if v.size == 0 or float(np.sum(w)) <= 0:
        return 0.0, 0.0
    lo, hi = float(np.percentile(v, 25)), float(np.percentile(v, 75))
    for _ in range(25):
        mid = 0.5 * (lo + hi)
        low_sel = v <= mid
        high_sel = ~low_sel
        w_lo = float(np.sum(w[low_sel]))
        w_hi = float(np.sum(w[high_sel]))
        new_lo = float(np.sum(v[low_sel] * w[low_sel]) / w_lo) if w_lo > 0 else lo
        new_hi = float(np.sum(v[high_sel] * w[high_sel]) / w_hi) if w_hi > 0 else hi
        if abs(new_lo - lo) < 1e-6 and abs(new_hi - hi) < 1e-6:
            break
        lo, hi = new_lo, new_hi
    return lo, hi


def _pan_index(spec_l: np.ndarray, spec_r: np.ndarray) -> np.ndarray:
    mag_l = np.abs(spec_l)
    mag_r = np.abs(spec_r)
    return (mag_l - mag_r) / (mag_l + mag_r + 1e-9)


def _estimate_pan_split(stereo: np.ndarray, sr: int, window_sec: float) -> tuple[float, float, float]:
    """(split point, softness, cluster spread) of energy-weighted per-bin pan index."""
    import librosa

    st = _sample_across_track(stereo, sr, max(1.0, window_sec))
    spec_l = librosa.stft(st[:, 0], n_fft=RENDER_N_FFT, hop_length=RENDER_HOP * 2)
    spec_r = librosa.stft(st[:, 1], n_fft=RENDER_N_FFT, hop_length=RENDER_HOP * 2)
    pan = _pan_index(spec_l, spec_r).reshape(-1)
    energy = (np.abs(spec_l) ** 2 + np.abs(spec_r) ** 2).reshape(-1)
    # Ignore faint window-leakage bins: their pan index is noise.
    keep = energy > (np.max(energy) * 1e-4 if energy.size else 0.0)
    if not np.any(keep):
        return 0.0, 0.01, 0.0
    lo, hi = _weighted_two_means(pan[keep], energy[keep])
    split = 0.5 * (lo + hi)
    # Energy-weighted distance from the split point: ~c for two clusters at
    # split±c, ~0 when the energy sits at one pan position (centered or
    # polarity-inverted material, which per-bin pan cannot separate).
    w = energy[keep]
    wsum = float(np.sum(w)) + 1e-12
    center = float(np.sum(pan[keep] * w) / wsum)
    spread = 2.0 * float(np.sum(np.abs(pan[keep] - center) * w) / wsum)
    return split, max(0.01, SPATIAL_SOFTNESS_FRACTION * spread), spread


# Tuned 2026-11-24 on synthetic doubled-rhythm + centered-lead clips (see
# eval/lead_rhythm/README.md): ~128 ms smoothing and a strict coherence floor
# took lead/rhythm SI-SDR from ~7/3.5 dB (mid/side ratio mask) to ~12/10 dB.
# 0.85 scored slightly higher but would push more of a real lead's stereo
# echo into the rhythm stem.
CENTER_SMOOTH_FRAMES = 11
CENTER_MASK_FLOOR = 0.8
CENTER_MASK_SPAN = 0.18


def _smooth_tf(x: np.ndarray, frames: int) -> np.ndarray:
    """Moving average along time (and ±1 frequency bin) of a (freq, time) array."""
    from scipy.ndimage import uniform_filter

    if np.iscomplexobj(x):
        return _smooth_tf(x.real, frames) + 1j * _smooth_tf(x.imag, frames)
    return uniform_filter(x, size=(3, max(1, frames)), mode="nearest")


MONO_MAKER_GATE_HZ = 240.0


def _center_mask(spec_l: np.ndarray, spec_r: np.ndarray, freqs: np.ndarray) -> np.ndarray:
    """
    1 for centered, in-phase, coherent bins (one source sent equally to L and R);
    0 for one-sided, out-of-phase or decorrelated bins (panned or doubled parts).

    Uses short-time inter-channel coherence (primary/ambient-style center
    extraction): |<L R*>| / sqrt(<|L|²><|R|²>), times level balance and phase
    alignment, smoothed over ~80 ms. Two separately played takes panned left and
    right drift in timing and pitch, so their coherence is low even in bins
    where their instantaneous levels happen to match; a single centered part
    stays coherent. A plain mid/side energy ratio could not tell those apart.

    Bins below ``MONO_MAKER_GATE_HZ`` require harmonic coherence support above
    240 Hz so studio M/S Side high-pass filters ("mono-makers" on double-tracked
    rhythm guitars) do not leak wide rhythm low-end chugs into the centered Lead.
    """
    cross = _smooth_tf(spec_l * np.conj(spec_r), CENTER_SMOOTH_FRAMES)
    pl = _smooth_tf(np.abs(spec_l) ** 2, CENTER_SMOOTH_FRAMES)
    pr = _smooth_tf(np.abs(spec_r) ** 2, CENTER_SMOOTH_FRAMES)
    geo = np.sqrt(pl * pr) + 1e-12
    coherence = np.clip(np.abs(cross) / geo, 0.0, 1.0)
    balance = 2.0 * geo / (pl + pr + 1e-12)
    phase = np.clip(np.real(cross) / (np.abs(cross) + 1e-12), 0.0, 1.0)
    score = coherence * balance * phase
    mask = np.clip((score - CENTER_MASK_FLOOR) / CENTER_MASK_SPAN, 0.0, 1.0)

    f = np.asarray(freqs, dtype=np.float64).reshape(-1)
    n_bins = mask.shape[0]
    if f.size == n_bins and n_bins >= 16:
        total_p = pl + pr
        low_band = (f >= 40.0) & (f < MONO_MAKER_GATE_HZ)
        upper_band = (f >= MONO_MAKER_GATE_HZ) & (f <= 1600.0)
        if np.any(low_band) and np.any(upper_band):
            low_e = np.sum(total_p[low_band], axis=0)
            up_e = np.sum(total_p[upper_band], axis=0)
            has_harmonics = up_e > 0.02 * low_e
            if np.any(has_harmonics):
                gated = mask.copy()
                for i in np.where(low_band)[0]:
                    if i <= 0 or f[i] <= 0.0:
                        continue
                    k1 = max(2, int(np.ceil(MONO_MAKER_GATE_HZ / f[i])))
                    support = np.zeros(mask.shape[1], dtype=mask.dtype)
                    for k in (k1, k1 + 1):
                        half_w = k + 1
                        j_lo = max(0, k * int(i) - half_w)
                        j_hi = min(n_bins, k * int(i) + half_w + 1)
                        if j_lo < n_bins:
                            support = np.maximum(support, np.max(mask[j_lo:j_hi], axis=0))
                    gated[i, has_harmonics] = np.minimum(
                        gated[i, has_harmonics],
                        np.clip(support[has_harmonics] / 0.4, 0.0, 1.0),
                    )
                mask = gated
    return mask


def _stream_is_empty(stream: np.ndarray, source: np.ndarray) -> bool:
    return _rms(stream) < STREAM_EMPTY_RATIO * max(_rms(source), 1e-9)


def _load_stereo(path: Path) -> tuple[np.ndarray, int]:
    data, sr = sf.read(str(path), always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    return data.astype(np.float32), int(sr)


def _mono_to_stereo(mono: np.ndarray) -> np.ndarray:
    m = np.asarray(mono, dtype=np.float32).reshape(-1)
    return np.column_stack([m, m])


def _rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(x)) + 1e-12))


def _playing_rms(x: np.ndarray, sr: int) -> float:
    """RMS of frames within ``LEVEL_BALANCE_MAX_DB`` of this stem's sustained peak.

    Uses 250 ms frames and a 90th-percentile anchor over audible frames (when
    at least 8 audible frames exist) so a single 50 ms transient spike cannot
    mask a quiet leftover while a short 1 s solo still keeps its true level.
    """
    st = np.asarray(x, dtype=np.float64)
    if st.ndim == 1:
        st = st.reshape(-1, 1)
    if st.shape[0] == 0:
        return 0.0
    frame = max(1, min(st.shape[0], int(0.25 * sr)))
    n_frames = max(1, st.shape[0] // frame)
    trimmed = st[: n_frames * frame].reshape(n_frames, -1)
    frame_rms = np.sqrt(np.mean(trimmed * trimmed, axis=1))
    abs_peak = float(np.max(frame_rms))
    if abs_peak < 1e-8:
        return 0.0
    audible = frame_rms[frame_rms >= abs_peak * 1e-2]
    ref_peak = float(np.percentile(audible, 90)) if audible.size >= 8 else abs_peak
    floor = ref_peak * 10.0 ** (-LEVEL_BALANCE_MAX_DB / 20.0)
    active = audible[audible >= floor]
    if active.size == 0:
        return ref_peak
    return float(np.sqrt(np.mean(np.square(active))))


def playing_level_gap_db(lead: np.ndarray, rhythm: np.ndarray, sr: int) -> float:
    """Absolute dB gap between the loud playing of two stems."""
    a = _playing_rms(lead, sr)
    b = _playing_rms(rhythm, sr)
    return float(20.0 * np.log10((max(a, b) + 1e-12) / (min(a, b) + 1e-12)))


def _level_imbalance(
    lead: np.ndarray,
    rhythm: np.ndarray,
    sr: int,
    thr: LeadRhythmThresholds,
    features: dict[str, Any],
    *,
    method: Method,
    min_energy_share: float | None = None,
) -> LeadRhythmDiagnostics | None:
    """Withhold a split whose playing levels are too far apart. None means emit.

    ``min_energy_share`` (simultaneous splits only) also withholds a split whose
    quieter stream holds too little of the total energy: that stream is the
    other part's leftover (reverb / width), not a second guitar.
    """
    gap = playing_level_gap_db(lead, rhythm, sr)
    features["level_gap_db"] = round(gap, 2)
    e_lead = float(np.sum(np.square(lead, dtype=np.float64)))
    e_rhythm = float(np.sum(np.square(rhythm, dtype=np.float64)))
    minority = min(e_lead, e_rhythm) / (e_lead + e_rhythm + 1e-18)
    features["minority_energy_share"] = round(minority, 4)
    too_far = gap > thr.level_balance_max_db
    too_small = min_energy_share is not None and minority < float(min_energy_share)
    if not too_far and not too_small:
        return None
    features["skipped_emit"] = True
    if too_far:
        why = f"level gap {gap:.1f} dB exceeds {thr.level_balance_max_db:.1f}"
    else:
        why = (
            f"quieter part holds {minority:.1%} of the guitar energy "
            f"(< {float(min_energy_share):.0%}); it is a leftover, not a second part"
        )
    return LeadRhythmDiagnostics(
        outcome="ambiguous",
        reason=f"{why}; combined Guitar kept",
        method=method,
        features=features,
        reason_code="level_imbalance",
    )


def _dominant_pitch_estimate(mono: np.ndarray, sr: int) -> tuple[float, float]:
    """
    Cheap "predominant pitch + confidence" proxy computed directly on one
    channel — no spatial/spectral split required (see module docstring).

    Approximates the predominant-pitch features used by solo/accompaniment
    guitar classifiers (Pati & Lerch 2017; Foulon et al. 2013): the strongest
    spectral peak in the guitar-relevant band stands in for predominant pitch,
    and its share of total spectral magnitude stands in for confidence (a
    clear, foregrounded single-note voice concentrates energy into one peak;
    denser/chordal or noisy content spreads it out). Plain FFT peak-picking —
    same style as ``score_candidate_pair`` / ``_spectral_centroid_hz`` already
    in this module — so it adds no new dependency and works even without
    librosa.

    Returns (peak_freq_hz, confidence) or (0.0, 0.0) if the signal is too
    short/quiet to estimate.
    """
    x = np.asarray(mono, dtype=np.float32).reshape(-1)
    if len(x) < 256:
        return 0.0, 0.0
    spectrum, freqs = _mean_spectrum(x, sr)
    if spectrum.size == 0:
        return 0.0, 0.0
    band = (freqs >= PITCH_PROXY_FMIN_HZ) & (freqs <= PITCH_PROXY_FMAX_HZ)
    total = float(np.sum(spectrum)) + 1e-12
    if not np.any(band) or total <= 1e-9:
        return 0.0, 0.0
    band_spectrum = spectrum[band]
    band_freqs = freqs[band]
    idx = int(np.argmax(band_spectrum))
    return float(band_freqs[idx]), float(band_spectrum[idx] / total)


def _pitch_divergence_semitones(freq_a: float, freq_b: float) -> float:
    if freq_a <= 0.0 or freq_b <= 0.0:
        return 0.0
    return float(abs(12.0 * np.log2(freq_a / freq_b)))


def _trace_set(trace: dict[str, Any] | None, **kwargs: Any) -> None:
    if trace is not None:
        trace.update(kwargs)


def build_spatial_pair(
    guitar_path: Path,
    *,
    thresholds: LeadRhythmThresholds | None = None,
    trace: dict[str, Any] | None = None,
) -> _CandidatePair | None:
    """L/R dominance pair when stereo gate passes (evolved dual-guitar heuristic)."""
    thr = thresholds or LeadRhythmThresholds()
    _trace_set(trace, method="spatial", status="rejected")
    if not guitar_path.exists():
        _trace_set(trace, rejection_reason="guitar_file_missing")
        return None
    data, sr = _load_stereo(guitar_path)
    if data.shape[1] < 2 or len(data) < 1024:
        _trace_set(trace, rejection_reason="too_short_or_mono", frames=len(data), sr=int(sr))
        return None

    left = data[:, 0]
    right = data[:, 1]
    rms_l = _rms(left)
    rms_r = _rms(right)
    max_rms = max(rms_l, rms_r, 1e-9)
    balance = min(rms_l, rms_r) / max_rms
    _trace_set(trace, rms_l=round(rms_l, 6), rms_r=round(rms_r, 6), balance_ratio=round(balance, 4))
    if balance < thr.spatial_balance_min:
        _trace_set(trace, rejection_reason="balance_below_min", balance_min=thr.spatial_balance_min)
        return None
    if np.std(left) < 1e-6 or np.std(right) < 1e-6:
        _trace_set(trace, rejection_reason="channel_std_too_low")
        return None

    corr = float(np.corrcoef(left, right)[0, 1])
    if not np.isfinite(corr):
        _trace_set(trace, rejection_reason="non_finite_corr")
        return None
    _trace_set(trace, corr_lr=round(corr, 5))

    pitch_evidence: dict[str, float] | None = None
    detail = "stereo L/R dominance"
    if corr > thr.spatial_corr_max:
        # Raw correlation alone conflates "one guitar duplicated identically
        # into both channels" (corr -> 1.0) with "two genuinely distinct
        # guitars mixed with mild/no hard panning" (also corr ~0.92-0.99, but
        # NOT identical content). See module docstring "Root cause". Only look
        # for spatial-independent pitch-divergence evidence to rescue the
        # latter — never for correlations near-indistinguishable from a true
        # duplicate.
        if corr > thr.spatial_corr_relaxed_max:
            _trace_set(
                trace,
                rejection_reason="corr_above_relaxed_max",
                spatial_corr_max=thr.spatial_corr_max,
                spatial_corr_relaxed_max=thr.spatial_corr_relaxed_max,
            )
            return None
        freq_l, conf_l = _dominant_pitch_estimate(left, sr)
        freq_r, conf_r = _dominant_pitch_estimate(right, sr)
        divergence = _pitch_divergence_semitones(freq_l, freq_r)
        pitch_evidence = {
            "left_hz": freq_l,
            "right_hz": freq_r,
            "divergence_semitones": divergence,
            "left_confidence": conf_l,
            "right_confidence": conf_r,
        }
        _trace_set(trace, pitch_evidence=pitch_evidence)
        if (
            divergence < thr.pitch_divergence_semitones_min
            or max(conf_l, conf_r) < thr.pitch_confidence_min
        ):
            _trace_set(
                trace,
                rejection_reason="pitch_divergence_or_conf_below_min",
                pitch_divergence_min=thr.pitch_divergence_semitones_min,
                pitch_confidence_min=thr.pitch_confidence_min,
            )
            return None
        detail = (
            "stereo L/R dominance (mild pan; admitted via pitch-divergence "
            f"evidence, Δ={divergence:.1f} semitones)"
        )

    try:
        import librosa  # noqa: F401
    except ImportError:
        _trace_set(trace, rejection_reason="librosa_missing")
        return None
    # Per-bin pan index (ADRess-style): every time-frequency bin goes to the
    # left-leaning or right-leaning source by its own L/R level, at any pan
    # amount. Replaces per-sample L/R switching, which distorted the audio.
    split_at, softness, spread = _estimate_pan_split(data, sr, thr.analyze_window_sec)
    _trace_set(
        trace,
        pan_split=round(split_at, 4),
        pan_softness=round(softness, 4),
        pan_spread=round(spread, 4),
    )
    if spread < SPATIAL_PAN_SPREAD_MIN:
        _trace_set(
            trace,
            rejection_reason="pan_spread_below_min",
            pan_spread_min=SPATIAL_PAN_SPREAD_MIN,
        )
        return None

    def _pan_mask(spec_l: np.ndarray, spec_r: np.ndarray, _freqs: np.ndarray) -> np.ndarray:
        z = np.clip((_pan_index(spec_l, spec_r) - split_at) / softness, -40.0, 40.0)
        return 1.0 / (1.0 + np.exp(-z))

    window = _analysis_window(data, sr, thr)
    a_st, b_st = stft_mask_render(window, sr, _pan_mask)
    if _stream_is_empty(a_st, window) or _stream_is_empty(b_st, window):
        _trace_set(trace, rejection_reason="rendered_stream_empty")
        return None
    a = _stereo_analysis_mono(a_st)
    b = _stereo_analysis_mono(b_st)
    detail = f"{detail}; per-bin pan mask (spread={spread:.2f})"
    sep = score_candidate_pair(a, b, sr)
    # Boost spatial score slightly when corr is low (more independent channels).
    sep = min(1.0, sep + max(0.0, (thr.spatial_corr_max - corr) * 0.15))
    _trace_set(
        trace,
        status="candidate_built",
        rejection_reason=None,
        separability=round(sep, 4),
        detail=detail,
    )
    return _CandidatePair(
        method="spatial",
        a=a,
        b=b,
        sr=sr,
        separability=sep,
        correlation=corr,
        balance_ratio=balance,
        detail=detail,
        pitch_evidence=pitch_evidence,
        render=lambda: stft_mask_render(data, sr, _pan_mask),
    )


def build_midside_pair(
    guitar_path: Path,
    *,
    thresholds: LeadRhythmThresholds | None = None,
    relax_side_floor: bool = False,
    trace: dict[str, Any] | None = None,
) -> _CandidatePair | None:
    """
    Mid/Side pair for centered lead + wide-panned rhythm (common mix layout).

    Mid = (L+R)/2, Side = (L-R)/2. Rejects true mono (L≡R) unless
    ``relax_side_floor`` (last-resort forced emit only).
    """
    thr = thresholds or LeadRhythmThresholds()
    _trace_set(trace, method="midside", status="rejected", relax_side_floor=bool(relax_side_floor))
    if not guitar_path.exists():
        _trace_set(trace, rejection_reason="guitar_file_missing")
        return None
    data, sr = _load_stereo(guitar_path)
    if data.shape[1] < 2 or len(data) < 1024:
        _trace_set(trace, rejection_reason="too_short_or_mono", frames=len(data), sr=int(sr))
        return None

    left = data[:, 0].astype(np.float32)
    right = data[:, 1].astype(np.float32)
    mid = ((left + right) * 0.5).astype(np.float32)
    side = ((left - right) * 0.5).astype(np.float32)
    rms_mid = _rms(mid)
    rms_side = _rms(side)
    _trace_set(trace, rms_mid=round(rms_mid, 6), rms_side=round(rms_side, 6))
    if rms_mid < 1e-6:
        _trace_set(trace, rejection_reason="mid_channel_silent")
        return None
    side_ratio = rms_side / max(rms_mid, 1e-9)
    _trace_set(trace, side_ratio=round(side_ratio, 5))
    if not relax_side_floor and side_ratio < thr.midside_side_ratio_min:
        _trace_set(
            trace,
            rejection_reason="side_ratio_below_min",
            midside_side_ratio_min=thr.midside_side_ratio_min,
        )
        return None
    if rms_side < 1e-6 and not relax_side_floor:
        _trace_set(trace, rejection_reason="side_channel_silent")
        return None

    a_st: np.ndarray | None = None
    b_st: np.ndarray | None = None
    try:
        import librosa  # noqa: F401

        has_librosa = True
    except ImportError:
        has_librosa = False
    if has_librosa and rms_side >= 1e-6:
        # Per-bin "centered and in phase" mask on both channels: the centered
        # part (often the lead) vs everything panned or wide (often a doubled
        # rhythm), and the wide part keeps its stereo image.
        window = _analysis_window(data, sr, thr)
        mask_power_acc = [0.0, 0.0]  # [centered_power, total_power]
        mask_samples: list[np.ndarray] = []

        def _tracked_center_mask(spec_l: np.ndarray, spec_r: np.ndarray, freqs: np.ndarray) -> np.ndarray:
            m = _center_mask(spec_l, spec_r, freqs)
            if trace is not None and m.size:
                p = np.abs(spec_l) ** 2 + np.abs(spec_r) ** 2
                mask_power_acc[0] += float(np.sum((m * m) * p))
                mask_power_acc[1] += float(np.sum(p))
                if len(mask_samples) < 4:
                    mask_samples.append(m.reshape(-1)[:: max(1, m.size // 2048)])
            return m

        a_st, b_st = stft_mask_render(
            window, sr, _tracked_center_mask if trace is not None else _center_mask
        )
        if trace is not None and mask_power_acc[1] > 0.0:
            c_share = mask_power_acc[0] / mask_power_acc[1]
            _trace_set(
                trace,
                center_energy_share=round(c_share, 4),
                wide_energy_share=round(1.0 - c_share, 4),
            )
            if mask_samples:
                flat_m = np.concatenate(mask_samples)
                _trace_set(
                    trace,
                    center_mask_p50=round(float(np.percentile(flat_m, 50)), 4),
                    center_mask_p90=round(float(np.percentile(flat_m, 90)), 4),
                )
        if _stream_is_empty(a_st, window) or _stream_is_empty(b_st, window):
            if not relax_side_floor:
                _trace_set(trace, rejection_reason="center_mask_stream_empty", used_center_mask=True)
                return None
            a_st = b_st = None
    render = None
    if a_st is not None and b_st is not None:
        a = _stereo_analysis_mono(a_st)
        b = _stereo_analysis_mono(b_st)
        a_st = b_st = None  # window only; the full song renders on demand

        def render():
            return stft_mask_render(data, sr, _center_mask)

        detail = (
            f"centered vs wide per-bin coherence mask (side/mid RMS ratio={side_ratio:.3f})"
        )
        used_center_mask = True
    else:
        # Forced last resort (best-effort only): Mid vs Side, or a quiet
        # complementary copy when Side is silent. Labels are low-confidence.
        a = mid
        b = side if rms_side >= 1e-6 else (mid * 0.15).astype(np.float32)
        a_st = np.column_stack([a, a]).astype(np.float32)
        b_st = (
            np.column_stack([side, -side]).astype(np.float32)
            if rms_side >= 1e-6
            else np.column_stack([b, b]).astype(np.float32)
        )
        detail = f"Mid/Side split (side/mid RMS ratio={side_ratio:.3f})"
        used_center_mask = False

    sep = score_candidate_pair(a, b, sr)
    _trace_set(
        trace,
        status="candidate_built",
        rejection_reason=None,
        used_center_mask=used_center_mask,
        separability=round(sep, 4),
        detail=detail,
    )
    return _CandidatePair(
        method="midside",
        a=a,
        b=b,
        sr=sr,
        separability=sep,
        balance_ratio=side_ratio,
        detail=detail,
        a_stereo=a_st,
        b_stereo=b_st,
        render=render,
    )


def build_register_pair(
    guitar_path: Path,
    *,
    thresholds: LeadRhythmThresholds | None = None,
    trace: dict[str, Any] | None = None,
) -> _CandidatePair | None:
    """
    Soft-split the guitar into low vs high register via a fixed STFT crossover.

    Last-resort candidate only: a crossover is an EQ, not a part split (power
    chords have strong harmonics above it, low-string leads sit below it), so
    the temporal and spatial methods are preferred and this rarely passes the
    confident gates.
    """
    thr = thresholds or LeadRhythmThresholds()
    _trace_set(trace, method="register", status="rejected", crossover_hz=REGISTER_CROSSOVER_HZ)
    if not guitar_path.exists():
        _trace_set(trace, rejection_reason="guitar_file_missing")
        return None
    try:
        import librosa  # noqa: F401
    except ImportError:
        _trace_set(trace, rejection_reason="librosa_missing")
        return None

    data, sr = _load_stereo(guitar_path)
    if len(data) < 1024:
        _trace_set(trace, rejection_reason="too_short", frames=len(data), sr=int(sr))
        return None

    def _high_mask(_spec_l: np.ndarray, _spec_r: np.ndarray, freqs: np.ndarray) -> np.ndarray:
        high_w = 1.0 - 1.0 / (1.0 + np.exp((freqs - REGISTER_CROSSOVER_HZ) / 40.0))
        return np.broadcast_to(high_w[:, None], _spec_l.shape)

    # Whole song, stereo (v1 rendered only the first analyze window and then
    # padded silence, so both stems went quiet after 90 s).
    window = _analysis_window(data, sr, thr)
    high_st, low_st = stft_mask_render(window, sr, _high_mask)
    high = high_st.mean(axis=1).astype(np.float32)
    low = low_st.mean(axis=1).astype(np.float32)
    if _rms(low) < 1e-5 or _rms(high) < 1e-5:
        _trace_set(trace, rejection_reason="band_stream_silent", rms_low=round(_rms(low), 6), rms_high=round(_rms(high), 6))
        return None
    sep = score_candidate_pair(high, low, sr)
    _trace_set(trace, status="candidate_built", rejection_reason=None, separability=round(sep, 4))
    return _CandidatePair(
        method="register",
        a=high,
        b=low,
        sr=sr,
        separability=sep,
        detail=f"STFT register split @{REGISTER_CROSSOVER_HZ:.0f}Hz (last resort)",
        render=lambda: stft_mask_render(data, sr, _high_mask),
    )


def build_spectral_pair(
    guitar_path: Path,
    *,
    thresholds: LeadRhythmThresholds | None = None,
    trace: dict[str, Any] | None = None,
) -> _CandidatePair | None:
    """HPSS harmonic vs residual (diagnostics / research only; not musical Lead/Rhythm)."""
    thr = thresholds or LeadRhythmThresholds()
    _trace_set(trace, method="spectral", status="rejected")
    if not guitar_path.exists():
        _trace_set(trace, rejection_reason="guitar_file_missing")
        return None
    try:
        import librosa
    except ImportError:
        _trace_set(trace, rejection_reason="librosa_missing")
        return None

    data, sr = _load_stereo(guitar_path)
    if len(data) < 1024:
        _trace_set(trace, rejection_reason="too_short", frames=len(data), sr=int(sr))
        return None
    mono = data.mean(axis=1).astype(np.float32)
    max_samples = int(thr.analyze_window_sec * sr)
    mono_work = mono[:max_samples] if len(mono) > max_samples else mono
    harm, perc = librosa.effects.hpss(mono_work)
    harm = harm.astype(np.float32)
    perc = perc.astype(np.float32)
    # Do not pad identical mono into both streams (legacy bug). Silence-pad only.
    if len(mono) > max_samples:
        pad = len(mono) - max_samples
        harm = np.concatenate([harm, np.zeros(pad, dtype=np.float32)])
        perc = np.concatenate([perc, np.zeros(pad, dtype=np.float32)])

    if _rms(harm) < 1e-5 or _rms(perc) < 1e-5:
        _trace_set(trace, rejection_reason="hpss_stream_silent")
        return None
    sep = score_candidate_pair(harm, perc, sr)
    _trace_set(trace, status="candidate_built", rejection_reason=None, separability=round(sep, 4))
    return _CandidatePair(
        method="spectral",
        a=harm,
        b=perc,
        sr=sr,
        separability=sep,
        detail="HPSS harmonic vs residual (quarantined emit)",
    )


def score_candidate_pair(a: np.ndarray, b: np.ndarray, sr: int) -> float:
    """Cheap separability in [0, 1]: residual energy, centroid gap, onset-rate gap."""
    a = np.asarray(a, dtype=np.float32).reshape(-1)
    b = np.asarray(b, dtype=np.float32).reshape(-1)
    n = min(len(a), len(b))
    if n < 512:
        return 0.0
    a = a[:n]
    b = b[:n]
    ra, rb = _rms(a), _rms(b)
    if ra < 1e-6 or rb < 1e-6:
        return 0.0

    proj = (np.dot(a, b) / (np.dot(b, b) + 1e-12)) * b
    residual = a - proj
    residual_ratio = min(1.0, _rms(residual) / (ra + 1e-12))

    aa, freqs = _mean_spectrum(a, sr)
    bb, _ = _mean_spectrum(b, sr)
    ca = float(np.sum(freqs * aa) / (np.sum(aa) + 1e-12)) if aa.size else 0.0
    cb = float(np.sum(freqs * bb) / (np.sum(bb) + 1e-12)) if bb.size else 0.0
    centroid_gap = min(1.0, abs(ca - cb) / 2000.0)

    hop = max(1, sr // 100)
    ea = np.array([_rms(a[i : i + hop]) for i in range(0, n - hop, hop)]) / (ra + 1e-12)
    eb = np.array([_rms(b[i : i + hop]) for i in range(0, n - hop, hop)]) / (rb + 1e-12)
    flux_a = float(np.mean(np.maximum(0.0, np.diff(ea, prepend=ea[:1]))))
    flux_b = float(np.mean(np.maximum(0.0, np.diff(eb, prepend=eb[:1]))))
    onset_gap = min(1.0, abs(flux_a - flux_b) / (max(flux_a, flux_b, 1e-9)))

    score = 0.45 * residual_ratio + 0.35 * centroid_gap + 0.20 * onset_gap
    return float(max(0.0, min(1.0, score)))


@dataclass
class RoleFeatures:
    pitch_median: float
    pitch_iqr: float
    note_density: float
    polyphony: float
    mean_velocity: float
    sustain: float
    # Fraction [0, 1] of sequential onset events that are single-note pitch moves
    # (distinguishes fast 16th-note melodic solos from chord strums or static chugs).
    melodic_mobility: float | None = None

    def _mobility(self) -> float:
        if self.melodic_mobility is not None:
            return float(max(0.0, min(1.0, self.melodic_mobility)))
        mono_share = 1.0 - min(1.0, max(0.0, self.polyphony - 1.0) / 1.5)
        return float(mono_share * min(1.0, max(0.0, self.pitch_iqr) / 12.0))

    def lead_score(self) -> float:
        # Higher pitch, lower polyphony, melodic mobility, legato/sustain, velocity.
        # High note_density only penalizes Lead when it comes from chords or static chugs,
        # never when a monophonic solo plays fast moving 16th-note phrases.
        mob = self._mobility()
        pitch_n = min(1.0, max(0.0, (self.pitch_median - 50.0) / 30.0))
        poly_n = 1.0 - min(1.0, max(0.0, self.polyphony - 1.0) / 2.0)
        rhythm_dens = min(1.0, self.note_density / 8.0) * (1.0 - 0.85 * mob)
        dens_n = 1.0 - rhythm_dens
        iqr_n = min(1.0, self.pitch_iqr / 18.0)
        legato_duty = min(1.0, (self.sustain * self.note_density / max(self.polyphony, 1.0)) * mob)
        sust_n = max(min(1.0, self.sustain / 0.6), legato_duty)
        vel_n = min(1.0, max(0.0, (self.mean_velocity - 40.0) / 60.0))
        return (
            0.32 * pitch_n
            + 0.23 * poly_n
            + 0.15 * dens_n
            + 0.15 * max(iqr_n, 0.75 * mob)
            + 0.10 * sust_n
            + 0.05 * vel_n
        )

    def rhythm_score(self) -> float:
        mob = self._mobility()
        pitch_n = 1.0 - min(1.0, max(0.0, (self.pitch_median - 45.0) / 30.0))
        poly_n = min(1.0, max(0.0, self.polyphony - 1.0) / 2.0)
        rhythm_dens = min(1.0, self.note_density / 8.0) * (1.0 - 0.85 * mob)
        iqr_n = 1.0 - min(1.0, max(self.pitch_iqr / 18.0, 0.75 * mob))
        legato_duty = min(1.0, (self.sustain * self.note_density / max(self.polyphony, 1.0)) * mob)
        sust_n = 1.0 - max(min(1.0, self.sustain / 0.6), legato_duty)
        return 0.25 * pitch_n + 0.32 * poly_n + 0.23 * rhythm_dens + 0.10 * iqr_n + 0.10 * sust_n

    def to_dict(self) -> dict[str, float]:
        d = {
            "pitch_median": self.pitch_median,
            "pitch_iqr": self.pitch_iqr,
            "note_density": self.note_density,
            "polyphony": self.polyphony,
            "mean_velocity": self.mean_velocity,
            "sustain": self.sustain,
        }
        if self.melodic_mobility is not None:
            d["melodic_mobility"] = self.melodic_mobility
        return d


def extract_role_features_from_notes(
    notes: list[Any],
    duration_sec: float,
) -> RoleFeatures:
    """Feature extraction from pretty_midi-like notes (testable without Basic Pitch)."""
    if not notes or duration_sec <= 0:
        return RoleFeatures(60.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    pitches = np.array([n.pitch for n in notes], dtype=np.float64)
    velocities = np.array([n.velocity for n in notes], dtype=np.float64)
    durs = np.array([max(0.0, n.end - n.start) for n in notes], dtype=np.float64)
    starts = np.array([n.start for n in notes], dtype=np.float64)

    # Notes sounding at each onset (start <= s < end), via sorted searches
    # instead of an all-pairs loop (dense strumming has thousands of notes).
    ends = np.array([n.end for n in notes], dtype=np.float64)
    started = np.searchsorted(np.sort(starts), starts, side="right")
    ended = np.searchsorted(np.sort(ends), starts, side="right")
    poly = float(np.mean(started - ended)) if len(starts) else 0.0

    # Group notes starting within a 35 ms strum-roll window into onset events to
    # measure melodic single-note pitch transitions vs chord strums / static chugs.
    order = np.argsort(starts)
    s_sorted = starts[order]
    p_sorted = pitches[order]
    events: list[list[float]] = []
    cur_start = 0.0
    for s_val, p_val in zip(s_sorted, p_sorted, strict=True):
        if events and (s_val - cur_start) <= 0.035:
            events[-1].append(float(p_val))
        else:
            cur_start = float(s_val)
            events.append([float(p_val)])
    if len(events) >= 2:
        moving_mono = sum(
            1
            for prev_ev, next_ev in itertools.pairwise(events)
            if len(prev_ev) == 1 and len(next_ev) == 1 and abs(next_ev[0] - prev_ev[0]) >= 1.0
        )
        mobility: float | None = float(moving_mono / (len(events) - 1))
    else:
        mobility = 0.0

    return RoleFeatures(
        pitch_median=float(np.median(pitches)),
        pitch_iqr=float(np.subtract(*np.percentile(pitches, [75, 25]))),
        note_density=float(len(notes) / duration_sec),
        polyphony=poly,
        mean_velocity=float(np.mean(velocities)),
        sustain=float(np.mean(durs)),
        melodic_mobility=mobility,
    )


def _average_role_features(feats: list[RoleFeatures]) -> RoleFeatures:
    if not feats:
        return RoleFeatures(60.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    n = float(len(feats))
    mobs = [f.melodic_mobility for f in feats if f.melodic_mobility is not None]
    return RoleFeatures(
        pitch_median=sum(f.pitch_median for f in feats) / n,
        pitch_iqr=sum(f.pitch_iqr for f in feats) / n,
        note_density=sum(f.note_density for f in feats) / n,
        polyphony=sum(f.polyphony for f in feats) / n,
        mean_velocity=sum(f.mean_velocity for f in feats) / n,
        sustain=sum(f.sustain for f in feats) / n,
        melodic_mobility=(sum(mobs) / len(mobs)) if mobs else None,
    )


def _summarize_model_outputs(outputs: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize Basic Pitch tensor activations (onset/note/contour) compactly."""
    merged: dict[str, list[np.ndarray]] = {}
    for out in outputs:
        if not isinstance(out, dict):
            continue
        for key, arr in out.items():
            try:
                np_arr = np.asarray(arr, dtype=np.float32)
                if np_arr.size:
                    merged.setdefault(str(key), []).append(np_arr)
            except Exception:
                continue
    stats: dict[str, Any] = {}
    for key, arrs in merged.items():
        flat = np.concatenate([a.reshape(-1) for a in arrs])
        stats[key] = {
            "frames": int(sum(a.shape[0] for a in arrs if a.ndim >= 1)),
            "bins": int(arrs[0].shape[1]) if arrs[0].ndim >= 2 else 1,
            "mean": round(float(np.mean(flat)), 5),
            "p95": round(float(np.percentile(flat, 95)), 5),
            "max": round(float(np.max(flat)), 5),
            "frac_gt_0_3": round(float(np.mean(flat > 0.3)), 5),
        }
    return stats


def _summarize_midi_events(
    note_events: list[Any],
    notes: list[Any],
    duration_sec: float,
    model_path: str,
    model_outputs: list[dict[str, Any]],
    windows_analyzed: int,
) -> dict[str, Any]:
    """Build compact telemetry dictionary for Basic Pitch predictions."""
    confs: list[float] = []
    for ev in note_events:
        if isinstance(ev, (tuple, list)) and len(ev) >= 4:
            with contextlib.suppress(TypeError, ValueError):
                confs.append(float(ev[3]))
    sorted_notes = sorted(notes, key=lambda n: float(getattr(n, "start", 0.0)))
    sample_notes = [
        {
            "start": round(float(n.start), 3),
            "end": round(float(n.end), 3),
            "pitch": int(n.pitch),
            "velocity": int(n.velocity),
            **(
                {"confidence": round(float(confs[i]), 4)}
                if i < len(confs)
                else {}
            ),
        }
        for i, n in enumerate(sorted_notes[:120])
    ]
    pitches = [int(n.pitch) for n in sorted_notes]
    summary: dict[str, Any] = {
        "model_file": Path(str(model_path)).name,
        "windows_analyzed": windows_analyzed,
        "analyzed_duration_sec": round(float(duration_sec), 3),
        "total_note_count": len(sorted_notes),
        "notes_per_sec": round(float(len(sorted_notes)) / max(float(duration_sec), 1e-6), 3),
        "pitch_min": int(min(pitches)) if pitches else None,
        "pitch_median": round(float(np.median(pitches)), 2) if pitches else None,
        "pitch_max": int(max(pitches)) if pitches else None,
        "model_output_stats": _summarize_model_outputs(model_outputs),
        "sample_notes": sample_notes,
    }
    if confs:
        c_arr = np.asarray(confs, dtype=np.float64)
        summary["note_confidence"] = {
            "count": int(c_arr.size),
            "mean": round(float(np.mean(c_arr)), 4),
            "p10": round(float(np.percentile(c_arr, 10)), 4),
            "p50": round(float(np.percentile(c_arr, 50)), 4),
            "p90": round(float(np.percentile(c_arr, 90)), 4),
        }
    return summary


def extract_role_features(
    audio_mono: np.ndarray,
    sr: int,
    *,
    thresholds: LeadRhythmThresholds | None = None,
    midi_trace: dict[str, Any] | None = None,
) -> RoleFeatures:
    """Run Basic Pitch on mono (first + last analyze windows) and extract features."""
    thr = thresholds or LeadRhythmThresholds()
    import pretty_midi
    from basic_pitch.inference import predict

    from audio_to_tab.transcribe import basic_pitch_model_path

    window = int(thr.analyze_window_sec * sr)
    n = len(audio_mono)
    if n < sr // 4:
        if midi_trace is not None:
            midi_trace.update({"skipped": True, "reason": "clip_too_short", "total_note_count": 0})
        return RoleFeatures(60.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    starts = [0]
    if n > window + sr:
        starts.append(max(0, n - window))

    feats: list[RoleFeatures] = []
    all_notes: list[Any] = []
    all_events: list[Any] = []
    all_outputs: list[dict[str, Any]] = []
    total_dur_sec = 0.0
    model_path = basic_pitch_model_path()
    for start in starts:
        clip = audio_mono[start : start + window].astype(np.float32)
        if len(clip) < sr // 4:
            continue
        clip_dur = len(clip) / sr
        total_dur_sec += clip_dur
        stereo = _mono_to_stereo(clip)
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "clip.wav"
            sf.write(str(wav_path), stereo, sr, subtype="PCM_16")
            model_output, midi_data, note_events = predict(
                str(wav_path),
                model_or_model_path=model_path,
                onset_threshold=0.5,
                frame_threshold=0.3,
                minimum_note_length=58.0,
            )
            mid_path = Path(tmp) / "clip.mid"
            midi_data.write(str(mid_path))
            pm = pretty_midi.PrettyMIDI(str(mid_path))
            notes = [note for inst in pm.instruments for note in inst.notes]
            feats.append(extract_role_features_from_notes(notes, duration_sec=clip_dur))
            if midi_trace is not None:
                if isinstance(model_output, dict):
                    all_outputs.append(model_output)
                if note_events:
                    all_events.extend(note_events)
                all_notes.extend(notes)
    if midi_trace is not None:
        midi_trace.update(
            _summarize_midi_events(
                all_events,
                all_notes,
                total_dur_sec,
                str(model_path),
                all_outputs,
                len(feats),
            )
        )
    return _average_role_features(feats)


def classify_lead_rhythm_roles(
    feat_a: RoleFeatures,
    feat_b: RoleFeatures,
    *,
    margin_min: float | None = None,
) -> tuple[Literal["a_lead", "b_lead", "ambiguous"], float, dict[str, Any]]:
    """
    Assign which stream is lead vs rhythm.

    Returns (assignment, confidence_margin, detail).
    """
    floor = ROLE_MARGIN_MIN if margin_min is None else float(margin_min)
    s1 = 0.5 * (feat_a.lead_score() + feat_b.rhythm_score())
    s2 = 0.5 * (feat_b.lead_score() + feat_a.rhythm_score())
    margin = abs(s1 - s2)
    detail = {
        "stream_a": feat_a.to_dict(),
        "stream_b": feat_b.to_dict(),
        "score_a_lead": s1,
        "score_b_lead": s2,
        "margin": margin,
        "margin_min": floor,
    }
    if margin < floor:
        return "ambiguous", float(margin), detail
    if s1 >= s2:
        return "a_lead", float(margin), detail
    return "b_lead", float(margin), detail


@dataclass
class TemporalResult:
    """Outcome of the who-plays-when analysis (see ``analyze_temporal_roles``)."""

    confident: bool
    reason: str
    gain: np.ndarray | None = None  # per-sample lead gain in [0, 1] at the source rate
    segments: list[dict[str, Any]] = field(default_factory=list)
    detail: dict[str, Any] = field(default_factory=dict)
    too_short: bool = False


def _zscore(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    sd = float(np.std(x))
    if sd < 1e-9:
        return np.zeros_like(x)
    return (x - float(np.mean(x))) / sd


def _close_labels(labels: np.ndarray) -> np.ndarray:
    """Length-3 morphological close: dilate, then erode. Fills one-window holes.

    Dilation pads with Lead-free ends; erosion pads with the edge value so a run
    touching the clip edge is not eroded away. A lone label survives a close.
    """
    x = np.asarray(labels, dtype=bool)
    if x.size < 3:
        return x.copy()
    xi = x.astype(np.int64)
    padded = np.pad(xi, 1, mode="constant")
    dil = (padded[:-2] + padded[1:-1] + padded[2:]) > 0
    di = dil.astype(np.int64)
    padded_d = np.pad(di, 1, mode="edge")
    return (padded_d[:-2] + padded_d[1:-1] + padded_d[2:]) == 3


def _segments_from_labels(
    labels: np.ndarray, centers_sec: np.ndarray, duration_sec: float
) -> list[dict[str, Any]]:
    segs: list[dict[str, Any]] = []
    if labels.size == 0:
        return segs
    start_t = 0.0
    for i in range(1, labels.size + 1):
        if i == labels.size or labels[i] != labels[i - 1]:
            end_t = (
                duration_sec
                if i == labels.size
                else 0.5 * (float(centers_sec[i - 1]) + float(centers_sec[i]))
            )
            segs.append(
                {
                    "start": round(start_t, 3),
                    "end": round(end_t, 3),
                    "role": "lead" if labels[i - 1] else "rhythm",
                }
            )
            start_t = end_t
    return segs


def _refine_boundaries(
    segments: list[dict[str, Any]],
    voiced_prob: np.ndarray,
    frame_sec: float,
    *,
    target: float,
    search_sec: float = 1.5,
) -> list[dict[str, Any]]:
    """
    Move each lead/rhythm boundary to where the frame-level single-note
    confidence actually crosses halfway between the two roles (2 s windows
    otherwise blur the edge by up to a second).
    """
    if len(segments) < 2 or voiced_prob.size == 0:
        return segments
    k = max(1, round(0.3 / frame_sec))
    smooth = np.convolve(voiced_prob, np.ones(k) / k, mode="same")
    segs = [dict(s) for s in segments]
    for i in range(1, len(segs)):
        tb = float(segs[i]["start"])
        i0 = max(0, int((tb - search_sec) / frame_sec))
        i1 = min(smooth.size, int((tb + search_sec) / frame_sec) + 1)
        if i1 - i0 < 3:
            continue
        window = smooth[i0:i1]
        above = np.where(window >= target)[0]
        if above.size == 0:
            continue
        if segs[i]["role"] == "lead":  # rhythm → lead: first frame above target
            new_tb = (i0 + int(above[0])) * frame_sec
        else:  # lead → rhythm: just after the last frame above target
            new_tb = (i0 + int(above[-1]) + 1) * frame_sec
        lo = float(segs[i - 1]["start"]) + 0.5
        hi = float(segs[i]["end"]) - 0.5
        if lo < hi:
            new_tb = min(max(new_tb, lo), hi)
            segs[i]["start"] = round(new_tb, 3)
            segs[i - 1]["end"] = round(new_tb, 3)
    return segs


def _gain_from_segments(segments: list[dict[str, Any]], n: int, sr: int) -> np.ndarray:
    """Per-sample lead gain with short raised-cosine crossfades at boundaries."""
    gain = np.zeros(n, dtype=np.float32)
    for seg in segments:
        if seg["role"] == "lead":
            a = int(max(0, round(seg["start"] * sr)))
            b = int(min(n, round(seg["end"] * sr)))
            gain[a:b] = 1.0
    fade = max(2, int(TEMPORAL_FADE_SEC * sr))
    for seg in segments[1:]:
        center = round(seg["start"] * sr)
        a = max(0, center - fade // 2)
        b = min(n, a + fade)
        if b - a < 2:
            continue
        g0 = float(gain[a - 1]) if a > 0 else float(gain[a])
        g1 = float(gain[b]) if b < n else float(gain[b - 1])
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, b - a, dtype=np.float32))
        gain[a:b] = g0 + (g1 - g0) * ramp
    return gain


def _load_mono_resampled(path: Path | None, target_sr: int) -> np.ndarray | None:
    if path is None or not Path(path).is_file():
        return None
    try:
        import librosa

        data, sr = sf.read(str(path), always_2d=True)
        mono = data.mean(axis=1).astype(np.float32)
        if sr != target_sr:
            mono = librosa.resample(mono, orig_sr=sr, target_sr=target_sr)
        return mono.astype(np.float32)
    except Exception:
        return None


def _temporal_lead_scores(
    voiced: np.ndarray,
    conc: np.ndarray,
    reg: np.ndarray,
    movement: np.ndarray,
    level_db: np.ndarray,
    vocal_level: np.ndarray | None,
    *,
    has_reg: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, bool]:
    """Lead score per active window, a gate, and whether the vocal stem was used.

    Windows with vocal energy get no credit from pitch (voiced probability,
    movement). Vocal silence adds nothing: intros and rhythm breaks are silent too.
    A C3-E3 window is Lead only when chroma concentration and movement agree.
    """
    voiced_z = _zscore(voiced)
    move_z = _zscore(movement)
    conc_z = _zscore(conc)
    measured = (
        np.ones(reg.shape, dtype=bool)
        if has_reg is None
        else np.asarray(has_reg, dtype=bool)
    )
    low_reg = measured & (reg >= TEMPORAL_LOW_REG_MIDI[0]) & (reg <= TEMPORAL_LOW_REG_MIDI[1])
    reg_z = np.where(low_reg | ~measured, 0.0, _zscore(reg))
    used_vocals = False
    if vocal_level is not None and vocal_level.size:
        v_ref = float(np.percentile(vocal_level, 90))
        if v_ref > 1e-4:
            sung = vocal_level >= 0.25 * v_ref
            voiced_z = np.where(sung, 0.0, voiced_z)
            move_z = np.where(sung, 0.0, move_z)
            used_vocals = True
    score = (
        1.0 * voiced_z
        + 0.7 * conc_z
        + 0.5 * reg_z
        + 0.4 * move_z
        + 0.2 * _zscore(level_db)
    )
    gate = ~low_reg | ((conc_z > 0) & (move_z > 0))
    return score, gate, used_vocals


def analyze_temporal_roles(
    guitar_stereo: np.ndarray,
    sr: int,
    *,
    vocals_path: Path | None = None,
    thresholds: LeadRhythmThresholds | None = None,
    trace: dict[str, Any] | None = None,
) -> TemporalResult:
    """
    Decide, window by window, whether the guitar is playing a lead-like or a
    rhythm-like part, then smooth the decisions into sections.

    Features per 2 s window (1 s hop), all song-relative except the anchors:
    predominant-pitch confidence (pYIN voiced probability; single-note lines
    score high, chords low), pitch-class concentration (one note's chroma is
    peaky, a chord's is spread), register (median f0), pitch movement inside
    notes (bends / vibrato), loudness, and vocal energy from the vocal stem
    (vocal energy removes pitch credit; silence alone never marks Lead). A 1D 2-means on the combined score
    must explain at least ``temporal_r2_min`` of its variance, lead sections must
    be clearly more single-voiced than rhythm sections, and each role needs
    ``temporal_min_role_sec`` seconds and ``temporal_min_role_share`` of the
    active guitar time. Otherwise the result is not confident.
    """
    import librosa

    thr = thresholds or LeadRhythmThresholds()
    st = np.asarray(guitar_stereo, dtype=np.float32)
    n = len(st)
    duration = n / float(sr)
    if duration < 2.0 * thr.temporal_min_role_sec:
        if trace is not None:
            trace.update(
                {
                    "confident": False,
                    "too_short": True,
                    "duration_sec": round(duration, 3),
                    "reason": "guitar too short for a lead/rhythm split",
                }
            )
        return TemporalResult(False, "guitar too short for a lead/rhythm split", too_short=True)

    asr = TEMPORAL_ANALYSIS_SR
    mono = st.mean(axis=1)
    y = librosa.resample(mono, orig_sr=sr, target_sr=asr) if sr != asr else mono
    y = np.asarray(y, dtype=np.float32)
    hop = TEMPORAL_ANALYSIS_HOP
    fl = TEMPORAL_ANALYSIS_FRAME
    f0, vflag, vprob = librosa.pyin(
        y, fmin=75.0, fmax=1400.0, sr=asr, frame_length=fl, hop_length=hop
    )
    rms = librosa.feature.rms(y=y, frame_length=fl, hop_length=hop)[0]
    chroma = librosa.feature.chroma_stft(y=y, sr=asr, n_fft=fl, hop_length=hop)
    frames = int(min(len(f0), rms.size, chroma.shape[1]))
    vocal_rms = None
    vocals = _load_mono_resampled(vocals_path, asr)
    if vocals is not None and len(vocals) >= fl:
        vr = librosa.feature.rms(y=vocals, frame_length=fl, hop_length=hop)[0]
        vocal_rms = np.zeros(frames, dtype=np.float64)
        m = min(frames, vr.size)
        vocal_rms[:m] = vr[:m]

    frame_sec = hop / float(asr)
    win = max(2, round(TEMPORAL_WIN_SEC / frame_sec))
    step = max(1, round(TEMPORAL_HOP_SEC / frame_sec))
    starts = list(range(0, max(1, frames - win + 1), step))
    ref = float(np.percentile(rms[:frames], 95)) + 1e-12
    vprob = np.nan_to_num(np.asarray(vprob, dtype=np.float64))
    f0 = np.asarray(f0, dtype=np.float64)
    vflag = np.asarray(vflag, dtype=bool)

    n_w = len(starts)
    level_db = np.zeros(n_w)
    voiced = np.zeros(n_w)
    conc = np.zeros(n_w)
    register = np.full(n_w, np.nan)
    movement = np.zeros(n_w)
    vocal_level = np.zeros(n_w)
    centers = np.zeros(n_w)
    for k, s in enumerate(starts):
        e = min(frames, s + win)
        r = rms[s:e]
        level_db[k] = 20.0 * np.log10(float(np.mean(r)) / ref + 1e-12)
        voiced[k] = float(np.mean(vprob[s:e]))
        c = chroma[:, s:e] * r[None, : e - s]
        cs = c.sum(axis=1)
        tot = float(cs.sum())
        if tot > 1e-12:
            p = np.clip(cs / tot, 1e-12, 1.0)
            conc[k] = 1.0 - float(-(p * np.log(p)).sum() / np.log(12.0))
        vp_win = vprob[s:e]
        vf = vflag[s:e] & np.isfinite(f0[s:e]) & (f0[s:e] > 0) & (vp_win >= 0.25)
        f = f0[s:e][vf]
        if f.size >= 3:
            semis_all = np.where(vf, 12.0 * np.log2(np.maximum(f0[s:e], 1e-6) / 440.0) + 69.0, 0.0)
            register[k] = float(np.median(semis_all[vf]))
            adj = vf[:-1] & vf[1:]
            d = np.abs(semis_all[1:][adj] - semis_all[:-1][adj])
            w = 0.5 * (vp_win[:-1][adj] + vp_win[1:][adj])
            keep = d < 1.2
            # Weight pitch steps by voiced confidence so polyphonic chord F0
            # jitter (low vprob) cannot outscore true vibrato/bends, and saturate
            # with tanh so intense bend bursts do not fragment the solo cluster.
            raw_move = float(np.sum(d[keep] * w[keep]) / max(len(vp_win), 1)) if np.any(keep) else 0.0
            movement[k] = float(np.tanh(raw_move / 0.06))
        if vocal_rms is not None:
            vocal_level[k] = float(np.mean(vocal_rms[s:e]))
        centers[k] = (s + 0.5 * (e - s)) * frame_sec

    active = level_db > TEMPORAL_ACTIVE_DB
    hop_sec = step * frame_sec
    active_sec = float(np.sum(active)) * hop_sec
    detail: dict[str, Any] = {"n_windows": n_w, "active_sec": round(active_sec, 2)}
    if active_sec < 2.0 * thr.temporal_min_role_sec or int(np.sum(active)) < 4:
        if trace is not None:
            trace.update(
                {
                    "confident": False,
                    "too_short": True,
                    "reason": "too little guitar playing for a lead/rhythm split",
                    **detail,
                }
            )
        return TemporalResult(
            False, "too little guitar playing for a lead/rhythm split", detail=detail, too_short=True
        )

    a_idx = np.where(active)[0]
    reg = register[a_idx]
    has_reg = np.isfinite(reg)
    reg = np.where(has_reg, reg, np.nanmedian(reg) if np.any(has_reg) else 60.0)
    score, gate, used_vocals = _temporal_lead_scores(
        voiced[a_idx],
        conc[a_idx],
        reg,
        movement[a_idx],
        level_db[a_idx],
        vocal_level[a_idx] if vocal_rms is not None else None,
        has_reg=has_reg,
    )
    detail["used_vocals"] = used_vocals

    lo, hi = _weighted_two_means(score, np.ones_like(score))
    cut = 0.5 * (lo + hi)
    is_lead = (score > cut) & gate
    tss = float(np.sum((score - score.mean()) ** 2)) + 1e-12
    if np.any(is_lead) and np.any(~is_lead):
        bcss = float(
            np.sum(is_lead) * (score[is_lead].mean() - score.mean()) ** 2
            + np.sum(~is_lead) * (score[~is_lead].mean() - score.mean()) ** 2
        )
    else:
        bcss = 0.0
    r2 = bcss / tss
    detail["r2"] = round(r2, 3)

    # Window labels for every window (inactive ones take the nearest active label).
    labels = np.zeros(n_w, dtype=bool)
    labels[a_idx] = is_lead
    for k in range(n_w):
        if not active[k]:
            nearest = a_idx[int(np.argmin(np.abs(a_idx - k)))]
            labels[k] = labels[nearest]
    labels = _close_labels(labels)

    lead_active = labels & active
    rhythm_active = (~labels) & active
    lead_sec = float(np.sum(lead_active)) * hop_sec
    rhythm_sec = float(np.sum(rhythm_active)) * hop_sec
    vp_lead = float(np.mean(voiced[lead_active])) if np.any(lead_active) else 0.0
    vp_rhythm = float(np.mean(voiced[rhythm_active])) if np.any(rhythm_active) else 0.0
    conc_lead = float(np.mean(conc[lead_active])) if np.any(lead_active) else 0.0
    conc_rhythm = float(np.mean(conc[rhythm_active])) if np.any(rhythm_active) else 0.0
    detail.update(
        {
            "lead_sec": round(lead_sec, 2),
            "rhythm_sec": round(rhythm_sec, 2),
            "voiced_lead": round(vp_lead, 3),
            "voiced_rhythm": round(vp_rhythm, 3),
            "concentration_lead": round(conc_lead, 3),
            "concentration_rhythm": round(conc_rhythm, 3),
        }
    )
    segments = _segments_from_labels(labels, centers, duration)
    segments = _refine_boundaries(
        segments,
        vprob[:frames],
        frame_sec,
        target=0.5 * (vp_lead + vp_rhythm),
    )
    detail["segments"] = segments

    problems: list[str] = []
    if r2 < thr.temporal_r2_min:
        problems.append(f"no clear two-sided pattern (r2 {r2:.2f} < {thr.temporal_r2_min})")
    min_share = thr.temporal_min_role_share * active_sec
    for name, secs in (("lead", lead_sec), ("rhythm", rhythm_sec)):
        if secs < max(thr.temporal_min_role_sec, min_share):
            problems.append(f"{name} sections too short ({secs:.0f} s)")
    single_voiced = vp_lead >= TEMPORAL_LEAD_VOICED_MIN and (
        vp_lead - vp_rhythm >= TEMPORAL_VOICED_GAP_MIN or conc_lead - conc_rhythm >= 0.08
    )
    if not single_voiced:
        problems.append("lead sections are not clearly single-note lines")
    if trace is not None:
        full_scores: list[float | None] = [None] * n_w
        full_gates: list[bool | None] = [None] * n_w
        for pos, wi in enumerate(a_idx):
            full_scores[int(wi)] = round(float(score[pos]), 4)
            full_gates[int(wi)] = bool(gate[pos])
        step_out = max(1, (n_w + 239) // 240) if n_w > 240 else 1
        timeline = [
            {
                "t_sec": round(float(centers[k]), 3),
                "active": bool(active[k]),
                "level_db": round(float(level_db[k]), 2),
                "voiced_prob": round(float(voiced[k]), 4),
                "chroma_conc": round(float(conc[k]), 4),
                "register_midi": round(float(register[k]), 2) if np.isfinite(register[k]) else None,
                "pitch_movement": round(float(movement[k]), 4),
                "vocal_level": round(float(vocal_level[k]), 5) if vocal_rms is not None else None,
                "score": full_scores[k],
                "gate_pass": full_gates[k],
                "is_lead": bool(labels[k]),
            }
            for k in range(0, n_w, step_out)
        ]
        trace.update(
            {
                "confident": not bool(problems),
                "too_short": False,
                "cut_threshold": round(float(cut), 4),
                "failed_gates": list(problems),
                "window_timeline_stride": step_out,
                "window_timeline": timeline,
                **detail,
            }
        )
    if problems:
        return TemporalResult(False, "; ".join(problems), segments=segments, detail=detail)

    gain = _gain_from_segments(segments, n, sr)
    return TemporalResult(
        True,
        f"lead sections {lead_sec:.0f} s, rhythm sections {rhythm_sec:.0f} s (r2 {r2:.2f})",
        gain=gain,
        segments=segments,
        detail=detail,
    )


@dataclass
class _SimultaneousResult:
    """Best spatial / mid-side / register candidate with its role gates."""

    best: _CandidatePair | None
    candidates: list[_CandidatePair]
    lead_slot: str = "a"  # which stream of ``best`` is the lead
    forced: bool = True
    margin: float = 0.0
    gate_detail: str = ""
    feat_detail: dict[str, Any] = field(default_factory=dict)
    failure: str = ""
    low_sep: bool = False

    # Full-length renders happen only here, i.e. only when the split is used.
    @property
    def lead_stereo(self) -> np.ndarray:
        assert self.best is not None
        return _pair_stereo(self.best, self.lead_slot)

    @property
    def rhythm_stereo(self) -> np.ndarray:
        assert self.best is not None
        return _pair_stereo(self.best, "b" if self.lead_slot == "a" else "a")


def _pair_stereo(pair: _CandidatePair, which: str) -> np.ndarray:
    a_st, b_st = pair.full_stereo()
    return a_st if which == "a" else b_st


def _evaluate_simultaneous(
    guitar_path: Path,
    thr: LeadRhythmThresholds,
    *,
    use_basic_pitch: bool,
    emit_mode: EmitMode,
    bass_path: Path | None = None,
    drums_path: Path | None = None,
    trace: dict[str, Any] | None = None,
) -> _SimultaneousResult:
    candidates: list[_CandidatePair] = []
    cand_traces: list[dict[str, Any]] = []
    for builder in (build_spatial_pair, build_midside_pair, build_register_pair):
        c_trace: dict[str, Any] | None = {} if trace is not None else None
        pair = builder(guitar_path, thresholds=thr, trace=c_trace)
        if c_trace is not None:
            cand_traces.append(c_trace)
        if pair is not None:
            candidates.append(pair)
    # HPSS is never emitted as Lead/Rhythm unless explicitly allowed, and it was
    # the slowest candidate, so it is only built when it could be used.
    if thr.allow_spectral_emit:
        c_trace = {} if trace is not None else None
        spectral = build_spectral_pair(guitar_path, thresholds=thr, trace=c_trace)
        if c_trace is not None:
            cand_traces.append(c_trace)
        if spectral is not None:
            candidates.append(spectral)
    if trace is not None:
        trace["simultaneous_candidates"] = cand_traces

    musical = [c for c in candidates if c.method != "spectral" or thr.allow_spectral_emit]
    if not musical:
        if emit_mode != "best_effort":
            msg = "no confident lead/rhythm candidate (parts too similar, centered, or unreadable)"
            if trace is not None:
                trace["role_classification"] = {"attempted": False, "failure": msg}
            return _SimultaneousResult(None, candidates, failure=msg)
        # Last resort for best-effort: register, then a relaxed Mid/Side.
        reg_trace: dict[str, Any] | None = {} if trace is not None else None
        forced_pair = build_register_pair(guitar_path, thresholds=thr, trace=reg_trace)
        if reg_trace is not None:
            cand_traces.append({"fallback_attempt": True, **reg_trace})
        if forced_pair is None:
            ms_trace: dict[str, Any] | None = {} if trace is not None else None
            forced_pair = build_midside_pair(
                guitar_path, thresholds=thr, relax_side_floor=True, trace=ms_trace
            )
            if ms_trace is not None:
                cand_traces.append({"fallback_attempt": True, **ms_trace})
        if forced_pair is None:
            msg = "no lead/rhythm candidate could be built (guitar too short or unreadable)"
            if trace is not None:
                trace["role_classification"] = {"attempted": False, "failure": msg}
            return _SimultaneousResult(None, candidates, failure=msg)
        musical = [forced_pair]
        candidates = [forced_pair]

    best = _pick_best_candidate(musical, thr)
    # When both placement splits (left/right and centered/wide) separate well,
    # keep the one whose streams differ most in single-note confidence: a
    # doubled rhythm panned wide under a centered lead splits on centered/wide,
    # not on left/right.
    voicing_cache: dict[int, dict[str, float] | None] = {}
    placement = [
        c
        for c in musical
        if c.method in ("spatial", "midside")
        and c.separability >= _separability_floor_for(c.method, thr)
    ]
    balanced_placement = [
        c
        for c in placement
        if _candidate_minority_share(c) >= thr.simultaneous_min_energy_share
    ]
    if balanced_placement:
        placement = balanced_placement
    if len(placement) > 1:
        for cand in placement:
            voicing_cache[id(cand)] = _voicing_role_evidence(cand.a, cand.b, cand.sr, thr)
        decisive = [
            c
            for c in placement
            if _voicing_is_decisive(voicing_cache.get(id(c)))
        ]
        if decisive:
            best = max(decisive, key=lambda c: abs(float(voicing_cache[id(c)]["voiced_gap"])))
    if best.method == "spectral" and not thr.allow_spectral_emit:
        non_spectral = [c for c in musical if c.method != "spectral"]
        if non_spectral:
            best = _pick_best_candidate(non_spectral, thr)
        else:
            forced = build_register_pair(guitar_path, thresholds=thr) or build_midside_pair(
                guitar_path, thresholds=thr, relax_side_floor=True
            )
            if forced is None:
                msg = "spectral (HPSS) candidate quarantined and no fallback pair"
                if trace is not None:
                    trace["role_classification"] = {"attempted": False, "failure": msg}
                return _SimultaneousResult(None, candidates, failure=msg)
            best = forced

    sep_floor = _separability_floor_for(best.method, thr)
    low_sep = best.separability < sep_floor
    analyze_a, analyze_b, analyze_sr = best.a, best.b, best.sr
    basic_pitch_error = ""
    midi_a_trace: dict[str, Any] | None = {} if trace is not None else None
    midi_b_trace: dict[str, Any] | None = {} if trace is not None else None
    if use_basic_pitch:
        try:
            feat_a = extract_role_features(
                analyze_a, analyze_sr, thresholds=thr, midi_trace=midi_a_trace
            )
            feat_b = extract_role_features(
                analyze_b, analyze_sr, thresholds=thr, midi_trace=midi_b_trace
            )
            feature_source = "basic_pitch"
        except Exception as exc:  # missing/broken Basic Pitch → audio stats
            basic_pitch_error = f"{type(exc).__name__}: {exc}"
            feature_source = "audio_stats_fallback"
            feat_a = _features_from_audio_stats(analyze_a, analyze_sr, thresholds=thr)
            feat_b = _features_from_audio_stats(analyze_b, analyze_sr, thresholds=thr)
    else:
        feature_source = "audio_stats_disabled"
        feat_a = _features_from_audio_stats(analyze_a, analyze_sr, thresholds=thr)
        feat_b = _features_from_audio_stats(analyze_b, analyze_sr, thresholds=thr)

    role_floor = _role_floor_for(best.method, thr)
    # Zero margin floor → always a directional assignment; confidence is judged
    # against the real floor below.
    assignment, margin, feat_detail = classify_lead_rhythm_roles(feat_a, feat_b, margin_min=0.0)
    if best.pitch_evidence is not None:
        feat_detail["pitch_evidence"] = best.pitch_evidence
    if basic_pitch_error:
        feat_detail["basic_pitch_fallback"] = basic_pitch_error
    # Stream A is the primary slot in every builder (spatial: left-leaning,
    # midside: centered, register: high), so it is the default lead.
    if assignment == "ambiguous" or margin < 1e-9:
        assignment = "a_lead"
        feat_detail["defaulted_assignment"] = True
    # Second opinion from single-note confidence, band context (bass root + drum
    # groove lock), and per-section role switching for twin-guitar mixes.
    band_ev: dict[str, float] | None = None
    if best.method != "spectral" and not low_sep and (bass_path is not None or drums_path is not None):
        band_ev = _band_context_evidence(
            guitar_path, analyze_a, analyze_b, analyze_sr, thr, bass_path=bass_path, drums_path=drums_path
        )
        if band_ev:
            feat_detail["band_context"] = band_ev
    band_gap = float(band_ev["band_lead_gap"]) if band_ev else 0.0
    if best.method != "spectral" and not low_sep:
        evidence = (
            voicing_cache[id(best)]
            if id(best) in voicing_cache
            else _voicing_role_evidence(analyze_a, analyze_b, analyze_sr, thr)
        )
        if evidence is not None:
            feat_detail["voicing_evidence"] = evidence
            gap = float(evidence["voiced_gap"])
            if _voicing_is_decisive(evidence) and (abs(band_gap) < 0.25 or gap * band_gap >= 0):
                voiced_assignment = "a_lead" if gap > 0 else "b_lead"
                if voiced_assignment != assignment:
                    feat_detail["assignment_from_voicing"] = True
                assignment = voiced_assignment
                margin = max(float(margin), min(1.0, abs(gap)))
            else:
                # No single decisive voicing gap (e.g. a distorted 2:3 power chord's
                # f2-f1 IMD subharmonic also tricks pYIN into high voiced_prob, or
                # two guitars sit in the same register): pool note stats, voicing,
                # tracked F0 movement + register, engineer's 1–3.4 kHz mid-presence
                # pocket, and bass/drum groove lock.
                move_gap = float(evidence.get("move_gap", 0.0))
                f0_gap = float(evidence.get("f0_semitone_gap", 0.0)) / 24.0
                mid_gap = _mid_presence_share(analyze_a, analyze_sr) - _mid_presence_share(
                    analyze_b, analyze_sr
                )
                cent_gap = (
                    _guitar_band_centroid_hz(analyze_a, analyze_sr)
                    - _guitar_band_centroid_hz(analyze_b, analyze_sr)
                ) / 3000.0
                guess = (
                    float(feat_detail.get("score_a_lead", 0.0))
                    - float(feat_detail.get("score_b_lead", 0.0))
                    + gap
                    + 0.45 * move_gap
                    + 0.35 * mid_gap
                    + 0.25 * f0_gap
                    + 0.15 * cent_gap
                    + 0.55 * band_gap
                    + (0.03 if best.method == "midside" else 0.0)
                )
                feat_detail["best_guess_score"] = round(guess, 4)
                feat_detail["mid_presence_gap"] = round(mid_gap, 4)
                if abs(guess) > 1e-6:
                    assignment = "a_lead" if guess > 0 else "b_lead"
                if abs(band_gap) >= 0.18 and guess * band_gap > 0:
                    margin = max(float(margin), min(1.0, abs(band_gap)))
    # A fixed high/low crossover is an EQ, not a part split: only trust it when
    # the high stream is clearly a single-note line and the low one is not.
    if best.method == "register" and not low_sep:
        ev = feat_detail.get("voicing_evidence")
        gap = float(ev["voiced_gap"]) if ev else 0.0
        lead_gap = gap if assignment == "a_lead" else -gap
        if lead_gap < VOICING_GAP_DECISIVE:
            margin = min(float(margin), max(0.0, lead_gap))
            feat_detail["register_needs_single_note_lead"] = True
    # Twin-guitar / J-Rock role switching: when left and right guitars trade
    # lead and rhythm across sections, their whole-song averages cancel out
    # (margin ~ 0, |voiced_gap| small). Detect section-level role swaps only
    # when neither stream already dominates voicing across the whole track.
    whole_vgap = abs(float((feat_detail.get("voicing_evidence") or {}).get("voiced_gap", 0.0)))
    if best.method == "spatial" and not low_sep and whole_vgap < 0.45:
        swap_res = _spatial_section_role_routing(best)
        if swap_res is not None:
            swap_gain, swap_margin, swap_info = swap_res
            a_full, b_full = best.full_stereo()
            g_col = swap_gain[:, None]
            best.a_stereo = (g_col * a_full + (1.0 - g_col) * b_full).astype(np.float32)
            best.b_stereo = ((1.0 - g_col) * a_full + g_col * b_full).astype(np.float32)
            best.render = None
            assignment = "a_lead"
            margin = max(float(margin), swap_margin)
            feat_detail.update(swap_info)
        elif trace is not None:
            feat_detail["spatial_section_swap_attempted"] = True
            feat_detail["spatial_section_swap_triggered"] = False
    elif trace is not None and best.method == "spatial":
        feat_detail["spatial_section_swap_attempted"] = False
        feat_detail["spatial_section_swap_skip_reason"] = (
            "low_separability" if low_sep else f"whole_voiced_gap={whole_vgap:.3f}>=0.45"
        )
    low_role = margin < role_floor
    reasons = []
    if low_sep:
        reasons.append(f"separability {best.separability:.3f} below floor {sep_floor}")
    if low_role:
        reasons.append(f"role margin {margin:.3f} below {role_floor}")
    lead_which = "a" if assignment == "a_lead" else "b"
    if trace is not None:
        trace["role_classification"] = {
            "attempted": True,
            "chosen_method": best.method,
            "separability": round(float(best.separability), 4),
            "sep_floor": round(float(sep_floor), 4),
            "passed_sep_gate": not low_sep,
            "role_margin": round(float(margin), 4),
            "role_floor": round(float(role_floor), 4),
            "passed_role_gate": not low_role,
            "lead_slot": lead_which,
            "assignment": assignment,
            "feature_source": feature_source,
            "basic_pitch_error": basic_pitch_error or None,
            "stream_a_features": {
                **feat_a.to_dict(),
                "lead_score": round(feat_a.lead_score(), 4),
                "rhythm_score": round(feat_a.rhythm_score(), 4),
            },
            "stream_b_features": {
                **feat_b.to_dict(),
                "lead_score": round(feat_b.lead_score(), 4),
                "rhythm_score": round(feat_b.rhythm_score(), 4),
            },
            "stream_a_midi": midi_a_trace,
            "stream_b_midi": midi_b_trace,
            "detail": dict(feat_detail),
            "gate_failures": list(reasons),
        }
    return _SimultaneousResult(
        best,
        candidates,
        lead_slot=lead_which,
        forced=bool(low_sep or low_role),
        low_sep=bool(low_sep),
        margin=float(margin),
        gate_detail=" ; ".join(reasons),
        feat_detail=feat_detail,
    )


def _band_context_evidence(
    guitar_path: Path,
    a: np.ndarray,
    b: np.ndarray,
    sr: int,
    thr: LeadRhythmThresholds,
    *,
    bass_path: Path | None = None,
    drums_path: Path | None = None,
) -> dict[str, float] | None:
    """Compare candidate streams against ``bass`` (root chroma lock) and ``drums``
    (onset-pulse AM groove lock). Rhythm locks tighter to bass/drums; positive
    ``band_lead_gap`` favors stream ``a`` as Lead.
    """
    try:
        import librosa
    except ImportError:
        return None
    if not guitar_path.is_file():
        return None
    g_data, g_sr = _load_stereo(guitar_path)
    if g_sr != sr or len(g_data) < 1024:
        return None
    spans = _stratified_slices(g_data, sr, thr.analyze_window_sec)
    asr = TEMPORAL_ANALYSIS_SR
    n_ab = min(len(a), len(b))
    ya = librosa.resample(np.asarray(a[:n_ab], dtype=np.float32), orig_sr=sr, target_sr=asr) if sr != asr else np.asarray(a[:n_ab], dtype=np.float32)
    yb = librosa.resample(np.asarray(b[:n_ab], dtype=np.float32), orig_sr=sr, target_sr=asr) if sr != asr else np.asarray(b[:n_ab], dtype=np.float32)
    out: dict[str, float] = {}
    cues: list[tuple[float, float]] = []

    if bass_path is not None and Path(bass_path).is_file():
        try:
            b_st, b_sr = _load_stereo(Path(bass_path))
            b_mono = b_st.mean(axis=1).astype(np.float32)
            if b_sr != sr:
                b_mono = librosa.resample(b_mono, orig_sr=b_sr, target_sr=sr)
            if len(b_mono) >= max(e for _, e in spans):
                b_win = _join_spans(b_mono, spans, sr)
                ybass = librosa.resample(b_win, orig_sr=sr, target_sr=asr) if sr != asr else b_win
                if _rms(ybass) > 1e-5:
                    ca = librosa.feature.chroma_stft(y=ya, sr=asr, n_fft=1024, hop_length=512)
                    cb = librosa.feature.chroma_stft(y=yb, sr=asr, n_fft=1024, hop_length=512)
                    cbass = librosa.feature.chroma_stft(y=ybass, sr=asr, n_fft=1024, hop_length=512)
                    m = min(ca.shape[1], cb.shape[1], cbass.shape[1])
                    if m >= 4:
                        na = np.linalg.norm(ca[:, :m], axis=0) + 1e-12
                        nb = np.linalg.norm(cb[:, :m], axis=0) + 1e-12
                        nbass = np.linalg.norm(cbass[:, :m], axis=0) + 1e-12
                        w = nbass
                        corr_a = float(np.sum(np.sum(ca[:, :m] * cbass[:, :m], axis=0) / (na * nbass) * w) / (float(np.sum(w)) + 1e-12))
                        corr_b = float(np.sum(np.sum(cb[:, :m] * cbass[:, :m], axis=0) / (nb * nbass) * w) / (float(np.sum(w)) + 1e-12))
                        out["bass_chroma_corr_a"] = round(corr_a, 4)
                        out["bass_chroma_corr_b"] = round(corr_b, 4)
                        # Stream that tracks bass less tightly is more lead-like.
                        cues.append((0.55, corr_b - corr_a))
        except Exception:
            pass

    if drums_path is not None and Path(drums_path).is_file():
        try:
            d_st, d_sr = _load_stereo(Path(drums_path))
            d_mono = d_st.mean(axis=1).astype(np.float32)
            if d_sr != sr:
                d_mono = librosa.resample(d_mono, orig_sr=d_sr, target_sr=sr)
            if len(d_mono) >= max(e for _, e in spans):
                d_win = _join_spans(d_mono, spans, sr)
                ydrums = librosa.resample(d_win, orig_sr=sr, target_sr=asr) if sr != asr else d_win
                if _rms(ydrums) > 1e-5:
                    hop_env = 256
                    ea = librosa.feature.rms(y=ya, frame_length=512, hop_length=hop_env)[0]
                    eb = librosa.feature.rms(y=yb, frame_length=512, hop_length=hop_env)[0]
                    ed = librosa.feature.rms(y=ydrums, frame_length=512, hop_length=hop_env)[0]
                    m = min(ea.size, eb.size, ed.size)
                    if m >= 8:
                        fa = np.maximum(0.0, np.diff(ea[:m]))
                        fb = np.maximum(0.0, np.diff(eb[:m]))
                        fd = np.maximum(0.0, np.diff(ed[:m]))
                        da = float(np.dot(fa, fd) / (np.linalg.norm(fa) * np.linalg.norm(fd) + 1e-12))
                        db = float(np.dot(fb, fd) / (np.linalg.norm(fb) * np.linalg.norm(fd) + 1e-12))
                        out["drum_pulse_corr_a"] = round(da, 4)
                        out["drum_pulse_corr_b"] = round(db, 4)
                        cues.append((0.45, db - da))
        except Exception:
            pass

    if not cues:
        return None
    w_sum = sum(w for w, _ in cues)
    out["band_lead_gap"] = round(sum(w * v for w, v in cues) / w_sum, 4)
    return out


SECTION_SWAP_MIN_SEC = 3.0
SECTION_SWAP_SCORE_MIN = 0.22


def _spatial_section_role_routing(
    pair: _CandidatePair,
) -> tuple[np.ndarray, float, dict[str, Any]] | None:
    """Detect section-by-section lead/rhythm role trading between panned streams.

    Returns ``(a_is_lead_gain, role_margin, diagnostics_dict)`` only when both
    streams take the lead cleanly for at least ``SECTION_SWAP_MIN_SEC`` seconds;
    otherwise ``None`` so static left/right songs keep their global assignment.
    """
    try:
        import librosa
    except ImportError:
        return None
    a_full, b_full = pair.full_stereo()
    n = len(a_full)
    sr = pair.sr
    if n < int(2.0 * SECTION_SWAP_MIN_SEC * sr):
        return None
    asr = TEMPORAL_ANALYSIS_SR
    ma = _stereo_analysis_mono(a_full)
    mb = _stereo_analysis_mono(b_full)
    ya = librosa.resample(ma, orig_sr=sr, target_sr=asr) if sr != asr else ma
    yb = librosa.resample(mb, orig_sr=sr, target_sr=asr) if sr != asr else mb

    fl = TEMPORAL_ANALYSIS_FRAME
    hop = TEMPORAL_ANALYSIS_HOP
    frame_sec = hop / float(asr)
    win = max(2, round(2.0 / frame_sec))
    step = max(1, round(1.0 / frame_sec))

    def _window_leadness(y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        f0, vf, vp = librosa.pyin(y, fmin=75.0, fmax=1400.0, sr=asr, frame_length=fl, hop_length=hop)
        rms = librosa.feature.rms(y=y, frame_length=fl, hop_length=hop)[0]
        chroma = librosa.feature.chroma_stft(y=y, sr=asr, n_fft=fl, hop_length=hop)
        vp = np.nan_to_num(np.asarray(vp, dtype=np.float64))
        frames = min(len(f0), rms.size, chroma.shape[1])
        starts = list(range(0, max(1, frames - win + 1), step))
        scores = np.zeros(len(starts), dtype=np.float64)
        levels = np.zeros(len(starts), dtype=np.float64)
        centers = np.zeros(len(starts), dtype=np.float64)
        for k, s in enumerate(starts):
            e = min(frames, s + win)
            r = rms[s:e]
            levels[k] = float(np.mean(r))
            vo = float(np.mean(vp[s:e]))
            c = (chroma[:, s:e] * r[None, : e - s]).sum(axis=1)
            tot = float(c.sum())
            conc = 0.0
            if tot > 1e-12:
                p = np.clip(c / tot, 1e-12, 1.0)
                conc = 1.0 - float(-(p * np.log(p)).sum() / np.log(12.0))
            vok = vf[s:e] & np.isfinite(f0[s:e]) & (f0[s:e] > 0) & (vp[s:e] >= 0.25)
            reg_n = 0.25
            mv = 0.0
            if int(np.sum(vok)) >= 3:
                sem = np.where(vok, 12.0 * np.log2(np.maximum(f0[s:e], 1e-6) / 440.0) + 69.0, 0.0)
                reg_n = float(np.clip((np.median(sem[vok]) - 48.0) / 28.0, 0.0, 1.0))
                adj = vok[:-1] & vok[1:]
                d = np.abs(sem[1:][adj] - sem[:-1][adj])
                wv = 0.5 * (vp[s:e][:-1][adj] + vp[s:e][1:][adj])
                keep = d < 1.2
                raw_m = float(np.sum(d[keep] * wv[keep]) / max(e - s, 1)) if np.any(keep) else 0.0
                mv = float(np.tanh(raw_m / 0.06))
            scores[k] = 0.45 * vo + 0.20 * conc + 0.20 * reg_n + 0.15 * mv
            centers[k] = (s + 0.5 * (e - s)) * frame_sec
        return scores, levels, centers

    sa, la, centers = _window_leadness(ya)
    sb, lb, _ = _window_leadness(yb)
    m_w = min(sa.size, sb.size)
    if m_w < 6:
        return None
    sa, sb, la, lb, centers = sa[:m_w], sb[:m_w], la[:m_w], lb[:m_w], centers[:m_w]
    joint = np.maximum(la, lb)
    ref = float(np.percentile(joint, 95)) + 1e-12
    active = joint > ref * (10.0 ** (TEMPORAL_ACTIVE_DB / 20.0))
    # Smooth delta over 3 windows (~3 s) so brief fills don't flicker channels.
    raw_delta = sa - sb
    delta = np.convolve(np.pad(raw_delta, 1, mode="edge"), np.ones(3) / 3.0, mode="valid")
    hop_sec = step * frame_sec
    a_sec = float(np.sum(active & (delta >= SECTION_SWAP_SCORE_MIN))) * hop_sec
    b_sec = float(np.sum(active & (delta <= -SECTION_SWAP_SCORE_MIN))) * hop_sec
    if a_sec < SECTION_SWAP_MIN_SEC or b_sec < SECTION_SWAP_MIN_SEC:
        return None

    labels = _close_labels(delta >= 0.0)
    duration = n / float(sr)
    segs = _segments_from_labels(labels, centers, duration)
    swaps = max(0, len(segs) - 1)
    if swaps < 1:
        return None
    gain = _gain_from_segments(segs, n, sr)
    strong = active & (np.abs(delta) >= SECTION_SWAP_SCORE_MIN)
    eff_margin = float(np.mean(np.abs(delta[strong]))) if np.any(strong) else ROLE_MARGIN_MIN
    info = {
        "section_role_swaps": swaps,
        "role_switch_a_lead_sec": round(a_sec, 2),
        "role_switch_b_lead_sec": round(b_sec, 2),
        "role_switch_segments": segs,
    }
    return gain, min(1.0, eff_margin), info


VOICING_GAP_DECISIVE = 0.25


def _voicing_is_decisive(evidence: dict[str, float] | None) -> bool:
    """True when ``voiced_gap`` clears ``VOICING_GAP_DECISIVE`` without being a
    low-register distorted power-chord subharmonic (<=E3) contradicted by a higher,
    more mobile voiced melody on the other stream.
    """
    if not evidence:
        return False
    gap = float(evidence["voiced_gap"])
    if abs(gap) < VOICING_GAP_DECISIVE:
        return False
    win, other = ("a", "b") if gap > 0 else ("b", "a")
    return not (
        float(evidence.get(f"f0_midi_{win}", 60.0)) <= TEMPORAL_LOW_REG_MIDI[1]
        and float(evidence.get(f"voiced_{other}", 0.0)) >= 0.25
        and float(evidence.get(f"f0_midi_{other}", 60.0))
        >= float(evidence.get(f"f0_midi_{win}", 60.0)) + 6.0
        and float(evidence.get(f"move_{other}", 0.0))
        >= float(evidence.get(f"move_{win}", 0.0)) + 0.20
    )


def _voicing_role_evidence(
    a: np.ndarray, b: np.ndarray, sr: int, thr: LeadRhythmThresholds
) -> dict[str, float] | None:
    """Mean pYIN voiced probability per stream (stratified <=60 s budget, 11 kHz)."""
    try:
        import librosa
    except ImportError:
        return None
    asr = TEMPORAL_ANALYSIS_SR
    n_pair = min(len(a), len(b))
    if n_pair < sr // 2:
        return None
    paired = _sample_across_track(
        np.column_stack([np.asarray(a[:n_pair], dtype=np.float32), np.asarray(b[:n_pair], dtype=np.float32)]),
        sr,
        min(thr.analyze_window_sec, 60.0),
    )
    out: dict[str, float] = {}
    for idx, name in enumerate(("a", "b")):
        clip = paired[:, idx]
        if len(clip) < sr // 2 or _rms(clip) < 1e-5:
            return None
        y = librosa.resample(clip, orig_sr=sr, target_sr=asr) if sr != asr else clip
        f0, vflag, vprob = librosa.pyin(
            y,
            fmin=75.0,
            fmax=1400.0,
            sr=asr,
            frame_length=TEMPORAL_ANALYSIS_FRAME,
            hop_length=TEMPORAL_ANALYSIS_HOP,
        )
        rms = librosa.feature.rms(
            y=y, frame_length=TEMPORAL_ANALYSIS_FRAME, hop_length=TEMPORAL_ANALYSIS_HOP
        )[0]
        m = min(len(vprob), rms.size)
        vp = np.nan_to_num(vprob[:m])
        w = rms[:m]
        out[f"voiced_{name}"] = float(np.sum(vp * w) / (float(np.sum(w)) + 1e-12))
        vf = vflag[:m] & np.isfinite(f0[:m]) & (f0[:m] > 0) & (vp >= 0.25)
        if int(np.sum(vf)) >= 3:
            semis = np.where(vf, 12.0 * np.log2(np.maximum(f0[:m], 1e-6) / 440.0) + 69.0, 0.0)
            out[f"f0_midi_{name}"] = float(np.median(semis[vf]))
            adj = vf[:-1] & vf[1:]
            d = np.abs(semis[1:][adj] - semis[:-1][adj])
            wv = 0.5 * (vp[:-1][adj] + vp[1:][adj])
            keep = d < 1.5
            raw_m = float(np.sum(d[keep] * wv[keep]) / max(m, 1)) if np.any(keep) else 0.0
            out[f"move_{name}"] = float(np.tanh(raw_m / 0.06))
        else:
            out[f"f0_midi_{name}"] = 60.0
            out[f"move_{name}"] = 0.0
    out["voiced_gap"] = out["voiced_a"] - out["voiced_b"]
    out["move_gap"] = out["move_a"] - out["move_b"]
    out["f0_semitone_gap"] = out["f0_midi_a"] - out["f0_midi_b"]
    return out


def _write_stem(path: Path, stereo: np.ndarray, sr: int) -> Path:
    data = np.clip(np.asarray(stereo, dtype=np.float32), -1.0, 1.0)
    if data.ndim == 1:
        data = _mono_to_stereo(data)
    sf.write(str(path), data, sr, subtype="PCM_16")
    return path


def _match_length(stereo: np.ndarray, n: int) -> np.ndarray:
    st = np.asarray(stereo, dtype=np.float32)
    if len(st) >= n:
        return st[:n]
    return np.pad(st, ((0, n - len(st)), (0, 0)))


def _emit_repetition_split(
    data: np.ndarray,
    sr: int,
    out_dir: Path,
    features: dict[str, Any],
    thr: LeadRhythmThresholds,
) -> tuple[LeadRhythmDiagnostics, dict[str, Path]] | None:
    """Lead = varying part, Rhythm = repeating part. None keeps the earlier decision."""
    from audio_to_tab.repetition_mask import repetition_mask

    gain = repetition_mask(data, sr)
    if gain is None:
        return None
    gain = np.asarray(gain, dtype=np.float32).reshape(-1)
    if gain.shape[0] != len(data):
        return None
    g = gain[:, None]
    lead = (1.0 - g) * data
    rhythm = g * data
    gap = playing_level_gap_db(lead, rhythm, sr)
    if gap > thr.level_balance_max_db:
        # Leave the later path free to emit a balanced split of its own.
        features["repetition_level_gap_db"] = round(gap, 2)
        return None
    features["level_gap_db"] = round(gap, 2)
    lead_path = _write_stem(out_dir / "lead_guitar.wav", lead, sr)
    rhythm_path = _write_stem(out_dir / "rhythm_guitar.wav", rhythm, sr)
    return (
        LeadRhythmDiagnostics(
            outcome="lead_rhythm",
            reason="split via repetition",
            method="repetition",
            features=dict(features),
            reason_code="split",
        ),
        {"lead_guitar": lead_path, "rhythm_guitar": rhythm_path},
    )


def _is_near_mono(stereo: np.ndarray) -> bool:
    """True when left and right are the same guitar (corr > 0.95, little side)."""
    st = np.asarray(stereo)
    if st.ndim != 2 or st.shape[0] < 8 or st.shape[1] < 2:
        return False
    step = max(1, st.shape[0] // 200_000)
    left = np.asarray(st[::step, 0], dtype=np.float64)
    right = np.asarray(st[::step, 1], dtype=np.float64)
    if float(np.std(left)) < 1e-8 or float(np.std(right)) < 1e-8:
        return True
    corr = float(np.corrcoef(left, right)[0, 1])
    mid = 0.5 * (left + right)
    side = 0.5 * (left - right)
    return bool(corr > 0.95 and _rms(side) / max(_rms(mid), 1e-12) < 0.15)


def _partition_melody_events(
    events: list[Any],
) -> tuple[list[tuple[float, float, int, float]], list[tuple[float, float, int, float]]]:
    """Lead if the note is at or above the split and does not share a chord onset."""
    cleaned: list[tuple[float, float, int, float]] = []
    for ev in events:
        start, end, pitch = float(ev[0]), float(ev[1]), int(ev[2])
        amp = float(ev[3]) if len(ev) > 3 and ev[3] is not None else 1.0
        if end > start:
            cleaned.append((start, end, pitch, max(0.0, amp)))
    split = MELODY_SPLIT_MIDI
    lower = [start for start, _end, pitch, _amp in cleaned if pitch < split]
    lead: list[tuple[float, float, int, float]] = []
    rhythm: list[tuple[float, float, int, float]] = []
    for start, end, pitch, amp in cleaned:
        item = (start, end, pitch, amp)
        if pitch >= split:
            nearby = sum(1 for onset in lower if abs(onset - start) <= 0.035)
            (lead if nearby <= 1 else rhythm).append(item)
        else:
            rhythm.append(item)
    return lead, rhythm


def _note_max_abs_bend_semitones(ev: Any) -> float:
    """Largest absolute bend on one note, in semitones. Missing bends are 0."""
    if not isinstance(ev, (tuple, list)) or len(ev) < 5 or ev[4] is None:
        return 0.0
    try:
        bends = [abs(float(b)) for b in ev[4]]
    except (TypeError, ValueError):
        return 0.0
    if not bends:
        return 0.0
    # Basic Pitch contour bins: 3 bins per semitone, same as _paint_melody_events.
    return max(bends) / 3.0


def _melody_bend_median_diff(events: list[Any]) -> float:
    """Upper-note bend median minus lower-note bend median, in semitones."""
    upper: list[float] = []
    lower: list[float] = []
    for ev in events:
        if not isinstance(ev, (tuple, list)) or len(ev) < 3:
            continue
        pitch = int(ev[2])
        mag = _note_max_abs_bend_semitones(ev)
        if pitch >= MELODY_SPLIT_MIDI + 4:
            upper.append(mag)
        elif pitch <= 57:
            lower.append(mag)
    if not upper or not lower:
        return 0.0
    return float(np.median(np.asarray(upper)) - np.median(np.asarray(lower)))


def _paint_melody_events(
    events: list[tuple[float, float, int, float]], n_frames: int
) -> np.ndarray:
    act = np.zeros((n_frames, MELODY_CONTOUR_BINS), dtype=np.float32)
    for start, end, pitch, amp in events:
        bin_idx = (pitch - MELODY_MIDI_ORIGIN) * 3
        if not 0 <= bin_idx < MELODY_CONTOUR_BINS:
            continue
        f0 = max(0, int(np.floor(start * MELODY_FPS)))
        f1 = min(n_frames, max(f0 + 1, int(np.ceil(end * MELODY_FPS))))
        act[f0:f1, bin_idx] = np.maximum(act[f0:f1, bin_idx], np.float32(amp))
    return act


def _add_melody_posterior(
    act: np.ndarray,
    note: np.ndarray | None,
    contour: np.ndarray | None,
    *,
    role: str,
) -> None:
    split = MELODY_SPLIT_MIDI
    if note is not None:
        grid = np.asarray(note, dtype=np.float32)
        if grid.ndim == 2 and grid.shape[1] >= 88:
            rows = min(act.shape[0], grid.shape[0])
            for i in range(88):
                midi = MELODY_MIDI_ORIGIN + i
                if role == "rhythm" and 36 <= midi <= 57:
                    vals = grid[:rows, i]
                elif role == "lead" and midi >= split + 2:
                    vals = np.where(grid[:rows, i] > 0.25, grid[:rows, i], 0.0)
                else:
                    continue
                b0 = (midi - MELODY_MIDI_ORIGIN) * 3
                if 0 <= b0 <= MELODY_CONTOUR_BINS - 3:
                    act[:rows, b0 : b0 + 3] += vals[:, None] / 3.0
    if contour is None:
        return
    grid = np.asarray(contour, dtype=np.float32)
    if grid.ndim != 2 or grid.shape[1] < MELODY_CONTOUR_BINS:
        return
    rows = min(act.shape[0], grid.shape[0])
    midi = MELODY_MIDI_ORIGIN + np.arange(MELODY_CONTOUR_BINS) / 3.0
    if role == "lead":
        cols = midi >= split + 2
        piece = grid[:rows, :MELODY_CONTOUR_BINS]
        act[:rows, cols] += np.where(piece[:, cols] > 0.25, piece[:, cols], 0.0)
    else:
        cols = (midi >= 36.0) & (midi <= 57.0)
        act[:rows, cols] += grid[:rows, :MELODY_CONTOUR_BINS][:, cols]


def _harmonic_comb(sr: int, n_harm: int, rolloff: float) -> np.ndarray:
    key = (int(sr), int(n_harm), float(rolloff))
    cached = _MELODY_COMBS.get(key)
    if cached is not None:
        return cached
    n_freq = RENDER_N_FFT // 2 + 1
    bin_hz = sr / float(RENDER_N_FFT)
    comb = np.zeros((n_freq, MELODY_CONTOUR_BINS), dtype=np.float32)
    midi = MELODY_MIDI_ORIGIN + np.arange(MELODY_CONTOUR_BINS) / 3.0
    f0 = 440.0 * 2.0 ** ((midi - 69.0) / 12.0)
    semitone = 2.0 ** (0.6 / 12.0) - 1.0
    nyquist = sr / 2.0
    for b in range(MELODY_CONTOUR_BINS):
        base = float(f0[b])
        if base <= 0.0 or base >= nyquist:
            continue
        for harm in range(1, n_harm + 1):
            freq = harm * base
            if freq >= nyquist:
                break
            sigma = max(float(np.hypot(1.15 * bin_hz, freq * semitone)), bin_hz)
            center = freq / bin_hz
            half = max(2, int(np.ceil(4.0 * sigma / bin_hz)))
            i0 = max(0, int(center) - half)
            i1 = min(n_freq, int(center) + half + 1)
            bins = np.arange(i0, i1, dtype=np.float64)
            z = (bins * bin_hz - freq) / sigma
            comb[i0:i1, b] += (rolloff ** (harm - 1) * np.exp(-0.5 * z * z)).astype(np.float32)
    _MELODY_COMBS[key] = comb
    return comb


def _render_melody_pair(
    stereo: np.ndarray,
    sr: int,
    lead_act: np.ndarray,
    rhythm_act: np.ndarray,
    lead_events: list[tuple[float, float, int, float]],
    *,
    lead_rolloff: float = 0.90,
    lead_harms: int = 16,
    rhythm_rolloff: float = 0.75,
    rhythm_harms: int = 10,
) -> tuple[np.ndarray, np.ndarray]:
    """Harmonic Wiener mask. Rhythm is the input minus lead, so the pair sums."""
    import librosa
    from scipy.ndimage import uniform_filter

    lead_w = _harmonic_comb(sr, lead_harms, lead_rolloff)
    rhythm_w = _harmonic_comb(sr, rhythm_harms, rhythm_rolloff)
    split_hz = 440.0 * 2.0 ** ((MELODY_SPLIT_MIDI - 69.0) / 12.0)
    st = np.asarray(stereo, dtype=np.float32)
    n = len(st)
    n_fft = RENDER_N_FFT
    hop = RENDER_HOP
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    below = freqs < split_hz
    out_lead = np.zeros((n, 2), dtype=np.float32)
    out_rhythm = np.zeros((n, 2), dtype=np.float32)
    weight = np.zeros(n, dtype=np.float32)
    block = max(int(RENDER_BLOCK_SEC * sr), n_fft * 4)
    overlap = max(int(RENDER_OVERLAP_SEC * sr), hop * 2)
    last = max(0, lead_act.shape[0] - 1)
    start = 0
    while start < n:
        end = min(n, start + block + overlap)
        seg = st[start:end]
        seg_len = len(seg)
        if seg_len < n_fft:
            seg = np.pad(seg, ((0, n_fft - seg_len), (0, 0)))
        spec_l = librosa.stft(seg[:, 0], n_fft=n_fft, hop_length=hop)
        spec_r = librosa.stft(seg[:, 1], n_fft=n_fft, hop_length=hop)
        n_frames = spec_l.shape[1]
        times = (start + np.arange(n_frames) * hop) / float(sr)
        idx = np.clip(np.floor(times * MELODY_FPS).astype(int), 0, last)
        p_lead = np.minimum(lead_w @ lead_act[idx].T, 1.8)
        p_rhythm = np.minimum(rhythm_w @ rhythm_act[idx].T, 1.1) + 0.18
        p_lead[below, :] = 0.0
        active = np.zeros(n_frames, dtype=bool)
        for ev_start, ev_end, pitch, _amp in lead_events:
            if pitch >= MELODY_SPLIT_MIDI:
                active |= (times >= ev_start) & (times < ev_end)
        p_lead[:, ~active] = 0.0
        num = np.power(np.maximum(p_lead, 0.0), 1.35)
        den = num + np.power(np.maximum(p_rhythm, 0.0), 1.35)
        mask = np.clip(
            uniform_filter(num / np.maximum(den, 1e-8), size=(3, 5), mode="nearest"),
            0.0,
            1.0,
        ).astype(np.float32)
        lead_l = librosa.istft(spec_l * mask, hop_length=hop, length=len(seg))[:seg_len]
        lead_r = librosa.istft(spec_r * mask, hop_length=hop, length=len(seg))[:seg_len]
        rhythm_l = seg[:seg_len, 0] - lead_l
        rhythm_r = seg[:seg_len, 1] - lead_r
        w = np.ones(seg_len, dtype=np.float32)
        if start > 0:
            w[:overlap] = np.linspace(0.0, 1.0, overlap, dtype=np.float32)
        if end < n:
            w[-overlap:] = np.minimum(w[-overlap:], np.linspace(1.0, 0.0, overlap, dtype=np.float32))
        out_lead[start:end] += w[:, None] * np.column_stack([lead_l, lead_r])
        out_rhythm[start:end] += w[:, None] * np.column_stack([rhythm_l, rhythm_r])
        weight[start:end] += w
        if end >= n:
            break
        start += block
    weight = np.maximum(weight, 1e-6)[:, None]
    return out_lead / weight, out_rhythm / weight


def _transcribe_guitar_melody(
    guitar_path: Path,
) -> tuple[list[Any], np.ndarray | None, np.ndarray | None]:
    """Basic Pitch in 60 s chunks. Events are (start, end, pitch, amplitude, bends)."""
    from basic_pitch.inference import predict

    from audio_to_tab.transcribe import basic_pitch_model_path

    data, sr = _load_stereo(guitar_path)
    mono = data.mean(axis=1).astype(np.float32)
    chunk = max(int(MELODY_CHUNK_SEC * sr), sr)
    model = basic_pitch_model_path()
    events: list[Any] = []
    notes: list[np.ndarray] = []
    contours: list[np.ndarray] = []
    for offset in range(0, len(mono), chunk):
        piece = mono[offset : offset + chunk]
        if len(piece) < max(sr // 4, 1):
            continue
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "chunk.wav"
            sf.write(str(wav_path), piece, sr, subtype="PCM_16")
            model_output, _midi, note_events = predict(
                str(wav_path),
                model_or_model_path=model,
                onset_threshold=0.40,
                frame_threshold=0.22,
                minimum_note_length=50.0,
            )
        t0 = offset / float(sr)
        for ev in note_events or []:
            bends = ev[4] if len(ev) > 4 else None
            events.append((float(ev[0]) + t0, float(ev[1]) + t0, int(ev[2]), float(ev[3]), bends))
        if isinstance(model_output, dict):
            if model_output.get("note") is not None:
                notes.append(np.asarray(model_output["note"]))
            if model_output.get("contour") is not None:
                contours.append(np.asarray(model_output["contour"]))
    note = np.concatenate(notes, axis=0) if notes else None
    contour = np.concatenate(contours, axis=0) if contours else None
    return events, note, contour


def _part_energy_share(part: np.ndarray, whole: np.ndarray) -> float:
    total = float(np.sum(np.square(whole, dtype=np.float64))) + 1e-18
    return float(np.sum(np.square(part, dtype=np.float64))) / total


def _lead_active_share(
    lead: np.ndarray,
    whole: np.ndarray,
    sr: int,
    events: list[tuple[float, float, int, float]],
) -> float:
    """Lead stem's share of the input while a lead note is on."""
    n = len(whole)
    active = np.zeros(n, dtype=bool)
    for start, end, pitch, _amp in events:
        if pitch < MELODY_SPLIT_MIDI:
            continue
        a = max(0, int(float(start) * sr))
        b = min(n, int(float(end) * sr))
        if b > a:
            active[a:b] = True
    if not np.any(active):
        return 0.0
    return _part_energy_share(lead[active], whole[active])


def _covered_seconds(events: list[tuple[float, float, int, float]]) -> float:
    spans = sorted((float(ev[0]), float(ev[1])) for ev in events if float(ev[1]) > float(ev[0]))
    if not spans:
        return 0.0
    total = 0.0
    cur_s, cur_e = spans[0]
    for start, end in spans[1:]:
        if start <= cur_e:
            cur_e = max(cur_e, end)
        else:
            total += cur_e - cur_s
            cur_s, cur_e = start, end
    return total + (cur_e - cur_s)


def _overlap_seconds(
    lead_events: list[tuple[float, float, int, float]],
    rhythm_events: list[tuple[float, float, int, float]],
) -> float:
    left = sorted((float(ev[0]), float(ev[1])) for ev in lead_events)
    right = sorted((float(ev[0]), float(ev[1])) for ev in rhythm_events)
    i = j = 0
    total = 0.0
    while i < len(left) and j < len(right):
        start = max(left[i][0], right[j][0])
        end = min(left[i][1], right[j][1])
        if end > start:
            total += end - start
        if left[i][1] <= right[j][1]:
            i += 1
        else:
            j += 1
    return total


def _melody_same_register(
    lead_events: list[tuple[float, float, int, float]],
    rhythm_events: list[tuple[float, float, int, float]],
) -> bool:
    """True when the two labeled parts sit a few semitones apart and play together."""
    if not lead_events or not rhythm_events:
        return False
    # A chord-top moved to rhythm by a shared onset must not raise the rhythm
    # register into the remaining high line.
    rhythm_range = [ev for ev in rhythm_events if ev[2] < MELODY_SPLIT_MIDI] or rhythm_events
    lead_lo = min(ev[2] for ev in lead_events)
    lead_hi = max(ev[2] for ev in lead_events)
    rhythm_lo = min(ev[2] for ev in rhythm_range)
    rhythm_hi = max(ev[2] for ev in rhythm_range)
    if lead_lo > rhythm_hi:
        separation = lead_lo - rhythm_hi
    elif rhythm_lo > lead_hi:
        separation = rhythm_lo - lead_hi
    else:
        separation = 0
    if separation > MELODY_SAME_REGISTER_SEMITONES:
        return False
    shorter = min(_covered_seconds(lead_events), _covered_seconds(rhythm_events))
    if shorter <= 0:
        return False
    return _overlap_seconds(lead_events, rhythm_events) / shorter >= 0.5


def _vocal_guitar_overlap(guitar: np.ndarray, vocals_path: Path, guitar_sr: int) -> float:
    """Same spectral-overlap measure as guitar-stem quality, guitar versus vocals."""
    if not vocals_path.is_file():
        return 0.0
    other, other_sr = sf.read(str(vocals_path), always_2d=True)
    vocal = np.asarray(other, dtype=np.float32).mean(axis=1)
    if int(other_sr) != int(guitar_sr) and vocal.size > 0:
        import librosa

        vocal = librosa.resample(vocal, orig_sr=int(other_sr), target_sr=int(guitar_sr))
    stem = np.asarray(guitar, dtype=np.float32)
    guitar_mono = stem.mean(axis=1) if stem.ndim == 2 else stem.reshape(-1)
    n = min(len(guitar_mono), len(vocal))
    if n < 16:
        return 0.0
    mag_g = np.abs(np.fft.rfft(guitar_mono[:n]))
    mag_v = np.abs(np.fft.rfft(vocal[:n]))
    return float(np.sum(np.minimum(mag_g, mag_v)) / (float(np.sum(mag_g)) + 1e-12))


def _emit_melody_fallback(
    guitar_path: Path,
    data: np.ndarray,
    sr: int,
    out_dir: Path,
    features: dict[str, Any],
    *,
    use_basic_pitch: bool,
    melody_transcript: tuple[list[Any], np.ndarray | None, np.ndarray | None] | None,
    energy_failed: bool,
    vocals_path: Path | None = None,
) -> tuple[LeadRhythmDiagnostics, dict[str, Path]] | None:
    """Split a near-mono guitar from its notes. None keeps the earlier decision."""
    if melody_transcript is None and not use_basic_pitch:
        return None
    if not energy_failed and not _is_near_mono(data):
        return None
    if vocals_path is not None:
        vocal_overlap = _vocal_guitar_overlap(data, Path(vocals_path), sr)
        if vocal_overlap >= MELODY_VOCAL_OVERLAP_MAX:
            features["melody"] = {
                "refused": "vocal_overlap",
                "vocal_overlap": round(vocal_overlap, 4),
            }
            return None
    try:
        if melody_transcript is None:
            events, note, contour = _transcribe_guitar_melody(guitar_path)
        else:
            events, note, contour = melody_transcript
        lead_events, rhythm_events = _partition_melody_events(list(events))
        upper = [ev for ev in lead_events if ev[2] >= MELODY_SPLIT_MIDI]
        span = (max(ev[2] for ev in upper) - min(ev[2] for ev in upper)) if upper else 0
        info: dict[str, Any] = {
            "upper_events": len(upper),
            "pitch_span": int(span),
            "bend_median_diff": round(_melody_bend_median_diff(list(events)), 4),
        }
        if len(upper) < MELODY_MIN_UPPER_EVENTS:
            info["refused"] = "too_few_upper_notes"
            features["melody"] = info
            return None
        if span < MELODY_MIN_PITCH_SPAN:
            info["refused"] = "no_pitch_movement"
            features["melody"] = info
            return None
        if _melody_same_register(lead_events, rhythm_events):
            info["refused"] = "same_register"
            features["melody"] = info
            return None
        n_frames = max(1, int(np.ceil((len(data) / float(sr)) * MELODY_FPS)) + 1)
        lead_act = _paint_melody_events(lead_events, n_frames)
        rhythm_act = _paint_melody_events(rhythm_events, n_frames)
        _add_melody_posterior(lead_act, note, contour, role="lead")
        _add_melody_posterior(rhythm_act, note, contour, role="rhythm")
        lead, rhythm = _render_melody_pair(data, sr, lead_act, rhythm_act, lead_events)
        lead_share = _part_energy_share(lead, data)
        rhythm_share = _part_energy_share(rhythm, data)
        active_share = _lead_active_share(lead, data, sr, upper)
        info["lead_energy_share"] = round(lead_share, 4)
        info["rhythm_energy_share"] = round(rhythm_share, 4)
        info["lead_active_share"] = round(active_share, 4)
        if active_share < MELODY_MIN_ACTIVE_SHARE:
            info["refused"] = "lead_energy_share"
            features["melody"] = info
            return None
        if rhythm_share < MELODY_MIN_PART_ENERGY_SHARE:
            info["refused"] = "rhythm_energy_share"
            features["melody"] = info
            return None
        info["refused"] = None
        features["melody"] = info
        lead_path = _write_stem(out_dir / "lead_guitar.wav", lead, sr)
        rhythm_path = _write_stem(out_dir / "rhythm_guitar.wav", rhythm, sr)
        return (
            LeadRhythmDiagnostics(
                outcome="lead_rhythm",
                reason="split via melody",
                method="melody",
                features=features,
                reason_code="split",
            ),
            {"lead_guitar": lead_path, "rhythm_guitar": rhythm_path},
        )
    except Exception as exc:  # a failed transcription must not fail the isolate job
        features["melody"] = {"refused": "error", "error": f"{type(exc).__name__}: {exc}"}
        return None


def split_lead_rhythm_guitar(
    guitar_path: Path,
    output_dir: Path,
    *,
    use_basic_pitch: bool = True,
    thresholds: LeadRhythmThresholds | None = None,
    emit_mode: EmitMode = "confident",
    vocals_path: Path | None = None,
    bass_path: Path | None = None,
    drums_path: Path | None = None,
    telemetry_out: dict[str, Any] | None = None,
    melody_transcript: tuple[list[Any], np.ndarray | None, np.ndarray | None] | None = None,
) -> tuple[dict[str, Path], LeadRhythmDiagnostics]:
    """
    Attempt a lead/rhythm split of an isolated guitar stem.

    Order: skip near-silent guitar → temporal (who plays when; uses
    ``vocals_path`` when given) → simultaneous candidates (spatial, mid-side,
    register last). Writes ``guitar_split_diagnostics.json`` whenever a guitar
    stem exists (with ``reason_code`` and a plain ``user_message``). Emits stereo,
    full-length ``lead_guitar.wav`` + ``rhythm_guitar.wav`` only when a method
    passes its gates, or when ``emit_mode`` is ``best_effort`` for a left/right
    or center/wide split that missed the confidence gate. A high-versus-low
    register cut is withheld in every emit mode. In ``confident`` mode a failed
    split keeps the single Guitar stem. Spectral candidates never emit unless
    ``thresholds.allow_spectral_emit``. A repetition mask runs only when
    ``thresholds.allow_repetition_emit`` is true, after temporal is not
    confident and the spatial or mid-side candidate failed its gates. It is
    never used instead of a spatial or mid-side split that passed. A split whose
    playing levels differ by more than ``level_balance_max_db`` is withheld in
    every emit mode, including ``prefer_split`` and ``best_effort``. When that
    placement split is withheld, or the stem is near-mono, a note mask
    (method ``melody``) may still emit if Basic Pitch finds a moving upper line.
    """
    thr = LeadRhythmThresholds.from_env(thresholds)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    diag_path = out_dir / "guitar_split_diagnostics.json"
    if telemetry_out is not None:
        telemetry_out.clear()
        telemetry_out.update(
            {
                "emit_mode": emit_mode,
                "use_basic_pitch": bool(use_basic_pitch),
                "context_stems_provided": {
                    "vocals": bool(vocals_path and Path(vocals_path).is_file()),
                    "bass": bool(bass_path and Path(bass_path).is_file()),
                    "drums": bool(drums_path and Path(drums_path).is_file()),
                },
                "thresholds": asdict(thr),
                "guitar_input_checks": {},
                "temporal_trace": None,
                "simultaneous_candidates": [],
                "role_classification": None,
                "final_decision": None,
            }
        )

    def _finish(diag: LeadRhythmDiagnostics, extra: dict[str, Path] | None = None):
        diag.write_json(diag_path)
        if telemetry_out is not None:
            telemetry_out["final_decision"] = {
                "outcome": diag.outcome,
                "method": diag.method,
                "reason_code": diag.reason_code,
                "reason": diag.reason,
                "user_message": diag.user_message,
                "separability_score": diag.separability_score,
                "role_confidence": diag.role_confidence,
                "correlation": diag.correlation,
                "balance_ratio": diag.balance_ratio,
                "forced_emit": diag.forced_emit,
                "low_confidence": diag.low_confidence,
                "emitted_stems": sorted(k for k in (extra or {}) if k != "guitar_split_diagnostics"),
            }
        result = dict(extra or {})
        result["guitar_split_diagnostics"] = diag_path
        return result, diag

    if not guitar_path.exists():
        if telemetry_out is not None:
            telemetry_out["guitar_input_checks"] = {"exists": False}
        return _finish(
            LeadRhythmDiagnostics(
                outcome="skipped",
                reason="guitar stem missing",
                attempted=False,
                reason_code="missing",
            )
        )

    data, sr = _load_stereo(guitar_path)
    level_dbfs = 20.0 * np.log10(_rms(data) + 1e-12)
    if telemetry_out is not None:
        telemetry_out["guitar_input_checks"] = {
            "exists": True,
            "sample_rate": int(sr),
            "frames": len(data),
            "duration_sec": round(float(len(data)) / float(max(sr, 1)), 3),
            "level_dbfs": round(float(level_dbfs), 2),
            "guitar_present_dbfs_min": float(thr.guitar_present_dbfs_min),
        }
    if level_dbfs < thr.guitar_present_dbfs_min:
        return _finish(
            LeadRhythmDiagnostics(
                outcome="skipped",
                reason=(
                    f"guitar stem near-silent ({level_dbfs:.1f} dBFS < "
                    f"{thr.guitar_present_dbfs_min:.1f}); combined Guitar kept"
                ),
                reason_code="not_present",
                features={"level_dbfs": round(float(level_dbfs), 2), "emit_mode": emit_mode},
            )
        )

    temporal: TemporalResult | None = None
    temporal_error = ""
    temporal_trace: dict[str, Any] | None = {} if telemetry_out is not None else None
    if thr.temporal_enabled:
        try:
            temporal = analyze_temporal_roles(
                data, sr, vocals_path=vocals_path, thresholds=thr, trace=temporal_trace
            )
        except Exception as exc:  # analysis must never fail the isolate job
            temporal_error = f"{type(exc).__name__}: {exc}"
            if temporal_trace is not None:
                temporal_trace["error"] = temporal_error
    if telemetry_out is not None:
        telemetry_out["temporal_trace"] = temporal_trace

    sim_trace: dict[str, Any] | None = {} if telemetry_out is not None else None
    sim = _evaluate_simultaneous(
        guitar_path,
        thr,
        use_basic_pitch=use_basic_pitch,
        emit_mode=emit_mode,
        bass_path=bass_path,
        drums_path=drums_path,
        trace=sim_trace,
    )
    if telemetry_out is not None and sim_trace is not None:
        telemetry_out["simultaneous_candidates"] = sim_trace.get("simultaneous_candidates", [])
        telemetry_out["role_classification"] = sim_trace.get("role_classification")
    features: dict[str, Any] = dict(sim.feat_detail)
    features["emit_mode"] = emit_mode
    if temporal is not None:
        features["temporal"] = {
            **temporal.detail,
            "confident": temporal.confident,
            "reason": temporal.reason,
        }
    if temporal_error:
        features["temporal_error"] = temporal_error

    def _keep(diag: LeadRhythmDiagnostics, *, energy_failed: bool = False):
        emitted = _emit_melody_fallback(
            guitar_path,
            data,
            sr,
            out_dir,
            features,
            use_basic_pitch=use_basic_pitch,
            melody_transcript=melody_transcript,
            energy_failed=energy_failed,
            vocals_path=vocals_path,
        )
        if emitted is not None:
            features.pop("skipped_emit", None)
            return _finish(*emitted)
        refused = (features.get("melody") or {}).get("refused")
        if refused in ("vocal_overlap", "same_register"):
            diag.reason_code = str(refused)
            diag.user_message = ""
            diag.method = "melody"
        return _finish(diag)

    n = len(data)
    sim_ok = sim.best is not None and not sim.forced
    sim_method = sim.best.method if sim.best is not None else "none"

    # 1) Temporal: lead = guitar during lead sections; inside lead sections use
    #    a confident simultaneous split so the rhythm under a solo stays put.
    if temporal is not None and temporal.confident and temporal.gain is not None:
        g = temporal.gain[:, None]
        if sim_ok and sim_method in ("spatial", "midside"):
            lead_sim = _match_length(sim.lead_stereo, n)
            rhythm_sim = _match_length(sim.rhythm_stereo, n)
            lead = g * lead_sim
            rhythm = g * rhythm_sim + (1.0 - g) * data
            features["simultaneous_method"] = sim_method
        else:
            lead = g * data
            rhythm = (1.0 - g) * data
        held = _level_imbalance(lead, rhythm, sr, thr, features, method="temporal")
        if held is not None:
            return _keep(held)
        lead_path = _write_stem(out_dir / "lead_guitar.wav", lead, sr)
        rhythm_path = _write_stem(out_dir / "rhythm_guitar.wav", rhythm, sr)
        return _finish(
            LeadRhythmDiagnostics(
                outcome="lead_rhythm",
                reason=f"split via temporal ({temporal.reason})",
                separability_score=sim.best.separability if sim_ok and sim.best else None,
                role_confidence=float(temporal.detail.get("r2", 0.0)),
                method="temporal",
                correlation=sim.best.correlation if sim.best else None,
                balance_ratio=sim.best.balance_ratio if sim.best else None,
                features=features,
                reason_code="split",
            ),
            {"lead_guitar": lead_path, "rhythm_guitar": rhythm_path},
        )

    # Repetition stays off unless asked. Temporal already returned above when
    # it was confident. A spatial or mid-side split that passed its gates is
    # left to the emit path below; this never replaces it.
    placement_passed = sim_ok and sim_method in ("spatial", "midside")
    if thr.allow_repetition_emit and not placement_passed:
        emitted = _emit_repetition_split(data, sr, out_dir, features, thr)
        if emitted is not None:
            rep_diag, rep_extra = emitted
            return _finish(rep_diag, rep_extra)

    # 2) No usable candidate at all.
    if sim.best is None:
        code = "too_short" if (temporal is not None and temporal.too_short) else "one_part"
        features["skipped_emit"] = True
        return _keep(
            LeadRhythmDiagnostics(
                outcome="ambiguous",
                reason=sim.failure,
                method="none",
                features=features,
                reason_code=code,
            )
        )

    best = sim.best
    if best.method == "register":
        features["skipped_emit"] = True
        return _keep(
            LeadRhythmDiagnostics(
                outcome="ambiguous",
                reason="high-versus-low register cut withheld; combined Guitar kept",
                separability_score=best.separability,
                role_confidence=sim.margin,
                method="register",
                correlation=best.correlation,
                balance_ratio=best.balance_ratio,
                features=features,
                reason_code="register_withheld",
            )
        )

    if sim.forced:
        features["forced_emit"] = True
        features["low_confidence"] = True

    # Two distinct parts were found (they separate well), only the labels are
    # uncertain. A fixed register crossover is withheld above and is not two parts.
    two_parts = (
        not sim.low_sep
        and best.method in ("spatial", "midside")
        and not sim.feat_detail.get("register_needs_single_note_lead")
    )
    labels_unsure = sim.forced and two_parts
    features["two_parts_found"] = bool(two_parts)

    # 3) The simultaneous split failed its gates and this mode won't emit it.
    refuse = sim.forced and (
        emit_mode == "confident" or (emit_mode == "prefer_split" and not two_parts)
    )
    if refuse:
        features["skipped_emit"] = True
        if temporal is not None and temporal.too_short and best.method not in ("spatial", "midside"):
            code = "too_short"
        elif not sim.low_sep:
            code = "unclear_roles"
        elif best.method in ("spatial", "midside"):
            code = "overlap"
        else:
            code = "one_part"
        return _keep(
            LeadRhythmDiagnostics(
                outcome="ambiguous",
                reason=(
                    f"Lead/Rhythm not emitted (confident mode): {best.method} candidate "
                    f"failed gates ({sim.gate_detail}); combined Guitar kept"
                ),
                separability_score=best.separability,
                role_confidence=sim.margin,
                method=best.method,
                correlation=best.correlation,
                balance_ratio=best.balance_ratio,
                forced_emit=True,
                low_confidence=True,
                features=features,
                reason_code=code,
            )
        )

    # 4) Emit the simultaneous split (confident, or best-effort).
    lead_audio = _match_length(sim.lead_stereo, n)
    rhythm_audio = _match_length(sim.rhythm_stereo, n)
    held = _level_imbalance(
        lead_audio,
        rhythm_audio,
        sr,
        thr,
        features,
        method=best.method,
        min_energy_share=thr.simultaneous_min_energy_share,
    )
    if held is not None:
        return _keep(held, energy_failed="leftover" in held.reason)
    lead_path = _write_stem(out_dir / "lead_guitar.wav", lead_audio, sr)
    rhythm_path = _write_stem(out_dir / "rhythm_guitar.wav", rhythm_audio, sr)
    if sim.forced:
        reason = (
            f"best-effort split via {best.method} ({sim.gate_detail}); labels may be inaccurate"
        )
    else:
        reason = f"split via {best.method}; role margin {sim.margin:.3f}"
    return _finish(
        LeadRhythmDiagnostics(
            outcome="lead_rhythm",
            reason=reason,
            separability_score=best.separability,
            role_confidence=sim.margin,
            method=best.method,
            correlation=best.correlation,
            balance_ratio=best.balance_ratio,
            forced_emit=sim.forced,
            low_confidence=sim.forced,
            features=features,
            reason_code=(
                "split_labels_unsure"
                if labels_unsure
                else ("split_low_confidence" if sim.forced else "split")
            ),
        ),
        {"lead_guitar": lead_path, "rhythm_guitar": rhythm_path},
    )


def _separability_floor_for(method: Method, thr: LeadRhythmThresholds) -> float:
    if method == "spectral":
        return thr.spectral_separability_floor
    if method == "register":
        return thr.register_separability_floor
    if method == "midside":
        return thr.midside_separability_floor
    return thr.separability_floor


def _role_floor_for(method: Method, thr: LeadRhythmThresholds) -> float:
    if method == "spectral":
        return thr.spectral_role_margin_min
    return thr.role_margin_min


def _candidate_minority_share(cand: _CandidatePair) -> float:
    e_a = float(np.sum(np.square(cand.a, dtype=np.float64)))
    e_b = float(np.sum(np.square(cand.b, dtype=np.float64)))
    return min(e_a, e_b) / (e_a + e_b + 1e-18)


def _pick_best_candidate(
    candidates: list[_CandidatePair],
    thr: LeadRhythmThresholds,
) -> _CandidatePair:
    """Prefer balanced hard-panned spatial; then balanced placement; then register; spectral last."""
    spatial = [
        c
        for c in candidates
        if c.method == "spatial"
        and c.separability >= thr.separability_floor
        and c.correlation is not None
        and c.correlation < 0.35
    ]
    if spatial:
        balanced_spatial = [
            c
            for c in spatial
            if _candidate_minority_share(c) >= thr.simultaneous_min_energy_share
        ]
        if balanced_spatial:
            return max(balanced_spatial, key=lambda c: c.separability)
    # Otherwise the better-separated of spatial / mid-side (preferring
    # balanced splits over leftover width residuals).
    placement = [c for c in candidates if c.method in ("spatial", "midside")]
    if placement:
        balanced = [
            c
            for c in placement
            if _candidate_minority_share(c) >= thr.simultaneous_min_energy_share
        ]
        pool = balanced if balanced else placement
        return max(pool, key=lambda c: c.separability)
    register = [c for c in candidates if c.method == "register"]
    if register:
        return max(register, key=lambda c: c.separability)
    return max(candidates, key=lambda c: c.separability)


def _spectral_centroid_hz(mono: np.ndarray, sr: int) -> float:
    if len(mono) < 64:
        return 0.0
    mag, freqs = _mean_spectrum(mono, sr)
    if mag.size == 0:
        return 0.0
    return float(np.sum(freqs * mag) / (np.sum(mag) + 1e-12))


def _guitar_band_centroid_hz(mono: np.ndarray, sr: int) -> float:
    """Spectral centroid inside the musical guitar body/mid range (80–3600 Hz),
    ignoring >3.6 kHz distortion cab fizz that makes mid-scooped rhythm look higher-pitched.
    """
    if len(mono) < 64:
        return 0.0
    mag, freqs = _mean_spectrum(mono, sr)
    if mag.size == 0:
        return 0.0
    band = (freqs >= 80.0) & (freqs <= 3600.0)
    if not np.any(band):
        return _spectral_centroid_hz(mono, sr)
    return float(np.sum(freqs[band] * mag[band]) / (np.sum(mag[band]) + 1e-12))


def _mid_presence_share(mono: np.ndarray, sr: int) -> float:
    """Energy share in the 950–3400 Hz lead mid-presence pocket vs 80–6500 Hz total."""
    if len(mono) < 64:
        return 0.0
    mag, freqs = _mean_spectrum(mono, sr)
    if mag.size == 0:
        return 0.0
    power = np.square(mag, dtype=np.float64)
    total = float(np.sum(power[(freqs >= 80.0) & (freqs <= 6500.0)])) + 1e-12
    mid = float(np.sum(power[(freqs >= 950.0) & (freqs <= 3400.0)]))
    return float(mid / total)


def _features_from_audio_stats(
    mono: np.ndarray,
    sr: int,
    *,
    thresholds: LeadRhythmThresholds | None = None,
) -> RoleFeatures:
    """Map guitar-band spectrum/flux into RoleFeatures when Basic Pitch is skipped."""
    thr = thresholds or LeadRhythmThresholds()
    clip = _sample_across_track(np.asarray(mono, dtype=np.float32).reshape(-1), sr, thr.analyze_window_sec)
    if len(clip) < 64:
        return RoleFeatures(60.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    dom_hz, dom_conf = _dominant_pitch_estimate(clip, sr)
    body_cent = _guitar_band_centroid_hz(clip, sr)
    # Blend dominant fundamental peak (70–1500 Hz) with guitar-body centroid (<3.6 kHz)
    # so >4 kHz distortion fizz never masquerades as fundamental pitch.
    pitch_hz = (0.5 * dom_hz + 0.5 * body_cent) if dom_hz >= 75.0 else max(body_cent, 80.0)
    pitch = 12.0 * np.log2(max(pitch_hz, 80.0) / 440.0) + 69.0
    hop = max(1, sr // 100)
    energy = np.array(
        [_rms(clip[i : i + hop]) for i in range(0, max(1, len(clip) - hop), hop)]
    )
    flux = (
        float(np.mean(np.maximum(0.0, np.diff(energy, prepend=energy[:1]))))
        if len(energy)
        else 0.0
    )
    dens = min(8.0, flux * 40.0)
    # Single-peak spectral concentration indicates lower polyphony; broadband spread indicates chords.
    poly = 1.0 + 2.0 * (1.0 - min(1.0, dom_conf / 0.20))
    return RoleFeatures(
        pitch_median=float(pitch),
        pitch_iqr=6.0,
        note_density=float(dens),
        polyphony=float(poly),
        mean_velocity=80.0,
        sustain=0.25,
    )
