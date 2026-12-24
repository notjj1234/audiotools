"""Tests for lead/rhythm guitar post-process."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from audio_to_tab.lead_rhythm import (
    ROLE_MARGIN_MIN,
    SEPARABILITY_FLOOR,
    SPATIAL_CORR_MAX,
    SPATIAL_CORR_RELAXED_MAX,
    SPECTRAL_SEPARABILITY_FLOOR,
    LeadRhythmDiagnostics,
    LeadRhythmThresholds,
    build_midside_pair,
    build_register_pair,
    build_spatial_pair,
    build_spectral_pair,
    classify_lead_rhythm_roles,
    extract_role_features_from_notes,
    score_candidate_pair,
    split_lead_rhythm_guitar,
    RoleFeatures,
)


def _write_stereo(path: Path, left: np.ndarray, right: np.ndarray, sr: int = 44100) -> None:
    sf.write(str(path), np.column_stack([left, right]).astype(np.float32), sr, subtype="PCM_16")


def _dominant_hz(x: np.ndarray, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return float(np.fft.rfftfreq(len(x), 1.0 / sr)[int(np.argmax(spec))])


def _si_sdr(est: np.ndarray, ref: np.ndarray) -> float:
    n = min(len(est), len(ref))
    est = np.asarray(est[:n], dtype=np.float64)
    ref = np.asarray(ref[:n], dtype=np.float64)
    target = (np.dot(est, ref) / (np.dot(ref, ref) + 1e-12)) * ref
    noise = est - target
    return float(10 * np.log10((np.dot(target, target) + 1e-12) / (np.dot(noise, noise) + 1e-12)))


def test_diagnostics_json_roundtrip(tmp_path: Path):
    diag = LeadRhythmDiagnostics(
        outcome="ambiguous",
        reason="test",
        separability_score=0.1,
        method="none",
    )
    path = diag.write_json(tmp_path / "guitar_split_diagnostics.json")
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "ambiguous" in text
    assert diag.to_dict()["reason"] == "test"


def test_spatial_pair_hard_pan(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 1.5, int(sr * 1.5), endpoint=False)
    left = np.sin(2 * np.pi * 220 * t)
    right = np.sin(2 * np.pi * 880 * t)
    path = tmp_path / "guitar.wav"
    _write_stereo(path, left, right, sr)
    pair = build_spatial_pair(path)
    assert pair is not None
    assert pair.method == "spatial"
    assert pair.separability >= SEPARABILITY_FLOOR * 0.5


def test_spatial_pair_rejects_identical_channels(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    mono = np.sin(2 * np.pi * 440 * t)
    path = tmp_path / "guitar.wav"
    _write_stereo(path, mono, mono, sr)
    assert build_spatial_pair(path) is None


def _mild_pan_two_guitar_signal(
    sr: int = 44100, dur: float = 2.0, lead_hz: float = 659.25, rhythm_hz: float = 146.83
) -> tuple[np.ndarray, np.ndarray]:
    """
    Two genuinely distinct guitar-like tones (E5 "lead" / D3 "rhythm") summed with
    only slight panning (55/45), not hard-panned. Raw sample correlation for two
    independent sources panned (p, 1-p) is 2p(1-p)/(p^2+(1-p)^2), which is already
    ~0.98 here — above SPATIAL_CORR_MAX — even though the channels are genuinely
    distinct (see lead_rhythm.py module docstring "Root cause").
    """
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    lead = np.sin(2 * np.pi * lead_hz * t)
    rhythm = np.sin(2 * np.pi * rhythm_hz * t)
    left = 0.55 * lead + 0.45 * rhythm
    right = 0.45 * lead + 0.55 * rhythm
    return left, right


def test_spatial_pair_accepts_mild_pan_with_pitch_divergence(tmp_path: Path):
    """
    Old single-correlation-gate behavior would reject this (corr > SPATIAL_CORR_MAX)
    even though the channels carry clearly different predominant pitch content.
    Pitch-divergence evidence (no split required) rescues it below the relaxed
    ceiling.
    """
    sr = 44100
    left, right = _mild_pan_two_guitar_signal(sr)
    corr = float(np.corrcoef(left, right)[0, 1])
    assert SPATIAL_CORR_MAX < corr < SPATIAL_CORR_RELAXED_MAX

    path = tmp_path / "guitar.wav"
    _write_stereo(path, left, right, sr)
    pair = build_spatial_pair(path)
    assert pair is not None
    assert pair.method == "spatial"
    assert pair.correlation == pytest.approx(corr, abs=1e-4)
    assert pair.pitch_evidence is not None
    assert pair.pitch_evidence["divergence_semitones"] >= 3.0


def test_spatial_pair_still_rejects_mild_pan_same_pitch(tmp_path: Path):
    """
    Double-tracked-style content (same fundamental in both channels, just mildly
    panned) must NOT be rescued by pitch-divergence evidence — there is no real
    divergence to find, so it stays rejected (prefer ambiguous over mislabeling).
    """
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    rng = np.random.RandomState(0)
    take1 = np.sin(2 * np.pi * 220.3 * t) + 0.02 * rng.randn(len(t))
    take2 = np.sin(2 * np.pi * 219.7 * t) + 0.02 * rng.randn(len(t))
    left = 0.55 * take1 + 0.45 * take2
    right = 0.45 * take1 + 0.55 * take2
    corr = float(np.corrcoef(left, right)[0, 1])
    assert corr > SPATIAL_CORR_MAX

    path = tmp_path / "guitar.wav"
    _write_stereo(path, left, right, sr)
    assert build_spatial_pair(path) is None


def test_split_lead_rhythm_detects_mild_pan_two_guitar(tmp_path: Path):
    """
    End-to-end: a genuinely two-guitar signal that is mildly panned (not hard-panned,
    not dead-centered) now resolves to lead_rhythm via the spatial method, where the
    pre-fix single-correlation-gate logic would have found no admissible candidate
    pair at all and returned ambiguous.
    """
    sr = 44100
    left, right = _mild_pan_two_guitar_signal(sr)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)

    extra, diag = split_lead_rhythm_guitar(guitar, tmp_path, use_basic_pitch=False)
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "spatial"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra
    assert diag.features.get("pitch_evidence") is not None


def test_score_candidate_pair_similar_is_low():
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    a = np.sin(2 * np.pi * 440 * t).astype(np.float32)
    b = (a * 0.95).astype(np.float32)
    assert score_candidate_pair(a, b, sr) < SEPARABILITY_FLOOR


def test_score_candidate_pair_distinct_is_higher():
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    a = np.sin(2 * np.pi * 200 * t).astype(np.float32)
    b = np.sin(2 * np.pi * 2000 * t).astype(np.float32)
    assert score_candidate_pair(a, b, sr) > score_candidate_pair(a, a * 0.9, sr)


def test_classify_roles_clear_margin():
    lead = RoleFeatures(78.0, 12.0, 2.0, 1.1, 95.0, 0.4)
    rhythm = RoleFeatures(52.0, 4.0, 6.0, 2.8, 70.0, 0.12)
    assignment, margin, _ = classify_lead_rhythm_roles(lead, rhythm)
    assert assignment == "a_lead"
    assert margin >= ROLE_MARGIN_MIN


def test_classify_roles_ambiguous_when_similar():
    a = RoleFeatures(60.0, 5.0, 3.0, 1.5, 80.0, 0.2)
    b = RoleFeatures(61.0, 5.0, 3.1, 1.5, 80.0, 0.2)
    assignment, margin, _ = classify_lead_rhythm_roles(a, b)
    assert assignment == "ambiguous"
    assert margin < ROLE_MARGIN_MIN


def test_extract_role_features_from_notes():
    notes = [
        SimpleNamespace(pitch=76, velocity=90, start=0.0, end=0.4),
        SimpleNamespace(pitch=79, velocity=88, start=0.5, end=0.9),
        SimpleNamespace(pitch=72, velocity=85, start=1.0, end=1.3),
    ]
    feat = extract_role_features_from_notes(notes, duration_sec=2.0)
    assert feat.pitch_median == pytest.approx(76.0)
    assert feat.note_density == pytest.approx(1.5)
    assert feat.pitch_iqr >= 0.0


def test_role_scores_use_iqr_sustain_velocity():
    wide = RoleFeatures(70.0, 16.0, 2.0, 1.2, 100.0, 0.5)
    narrow = RoleFeatures(70.0, 2.0, 2.0, 1.2, 50.0, 0.1)
    assert wide.lead_score() > narrow.lead_score()
    assert narrow.rhythm_score() > wide.rhythm_score()


def test_split_lead_rhythm_success_without_basic_pitch(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    left = np.sin(2 * np.pi * 900 * t)  # lead-ish high
    right = 0.6 * np.sin(2 * np.pi * 180 * t)  # rhythm-ish low
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)

    extra, diag = split_lead_rhythm_guitar(guitar, tmp_path, use_basic_pitch=False)
    assert diag.outcome == "lead_rhythm"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra
    assert "guitar_split_diagnostics" in extra
    assert extra["guitar_split_diagnostics"].exists()
    assert guitar.exists()


def test_split_lead_rhythm_mono_skips_by_default(tmp_path: Path):
    """A centered single tone is a high-versus-low cut, so it stays one Guitar."""
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    mono = np.sin(2 * np.pi * 440 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, diag = split_lead_rhythm_guitar(guitar, tmp_path, use_basic_pitch=False)
    assert diag.outcome == "ambiguous"
    assert diag.method == "register"
    assert diag.reason_code == "register_withheld"
    assert "lead_guitar" not in extra
    assert "rhythm_guitar" not in extra
    assert "guitar_split_diagnostics" in extra
    assert guitar.exists()


def test_split_lead_rhythm_mono_best_effort_withholds_register(tmp_path: Path):
    """best_effort does not write a centered tone's high-versus-low cut as Lead and Rhythm."""
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    mono = np.sin(2 * np.pi * 440 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path, use_basic_pitch=False, emit_mode="best_effort"
    )
    assert diag.outcome == "ambiguous"
    assert diag.method == "register"
    assert diag.reason_code == "register_withheld"
    assert "lead_guitar" not in extra and "rhythm_guitar" not in extra
    assert "guitar_split_diagnostics" in extra
    assert guitar.exists()


def test_split_prefers_spatial_over_spectral(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    left = np.sin(2 * np.pi * 900 * t)
    right = 0.6 * np.sin(2 * np.pi * 180 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)
    _, diag = split_lead_rhythm_guitar(guitar, tmp_path, use_basic_pitch=False)
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "spatial"


def test_spectral_emit_quarantined_falls_back_to_musical_pair(tmp_path: Path):
    """HPSS is not emitted. A centered fallback is the register cut, which is withheld."""
    sr = 44100
    t = np.linspace(0, 1.5, int(sr * 1.5), endpoint=False)
    mono = np.sin(2 * np.pi * 440 * t) + 0.5 * np.random.RandomState(0).randn(len(t))
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono.astype(np.float32), mono.astype(np.float32), sr)
    assert build_spatial_pair(guitar) is None

    thr = LeadRhythmThresholds(
        register_separability_floor=0.99,
        allow_spectral_emit=False,
    )
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path, use_basic_pitch=False, thresholds=thr, emit_mode="best_effort"
    )
    assert "lead_guitar" not in extra and "rhythm_guitar" not in extra
    assert diag.outcome == "ambiguous"
    assert diag.method == "register"
    assert diag.reason_code == "register_withheld"


def test_spectral_long_tail_silence_pad(tmp_path: Path):
    """Spectral pad must not duplicate mono into both streams."""
    sr = 8000  # lower rate → shorter arrays for HPSS
    thr = LeadRhythmThresholds(analyze_window_sec=1.0)
    n = int(sr * 1.5)
    t = np.linspace(0, 1.5, n, endpoint=False)
    mono = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    # Strong energy only in the post-window tail.
    mono[:sr] *= 0.05
    mono[sr:] = 0.6 * np.sin(2 * np.pi * 880 * t[sr:])
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    pair = build_spectral_pair(guitar, thresholds=thr)
    assert pair is not None
    assert len(pair.a) == n and len(pair.b) == n
    tail_a = pair.a[sr:]
    tail_b = pair.b[sr:]
    assert float(np.max(np.abs(tail_a))) < 1e-3
    assert float(np.max(np.abs(tail_b))) < 1e-3
    # Legacy bug would have correlated identical mono tails:
    assert not np.allclose(tail_a, mono[sr:] * 0.65, atol=1e-3)


def test_register_pair_builds_for_broadband(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    mono = (np.sin(2 * np.pi * 200 * t) + 0.5 * np.sin(2 * np.pi * 1200 * t)).astype(
        np.float32
    )
    path = tmp_path / "guitar.wav"
    _write_stereo(path, mono, mono, sr)
    pair = build_register_pair(path)
    assert pair is not None
    assert pair.method == "register"
    assert pair.separability >= 0.0


def test_resolve_lead_rhythm_mode_defaults_and_alias():
    from audio_to_tab.lead_rhythm import resolve_lead_rhythm_mode

    assert resolve_lead_rhythm_mode(None) == "confident"
    assert resolve_lead_rhythm_mode("confident") == "confident"
    assert resolve_lead_rhythm_mode("best_effort") == "best_effort"
    assert resolve_lead_rhythm_mode(None, lead_rhythm=True) == "best_effort"


def test_thresholds_from_env(monkeypatch):
    monkeypatch.setenv("ATT_LR_SEPARABILITY_FLOOR", "0.33")
    monkeypatch.setenv("ATT_LR_ALLOW_SPECTRAL_EMIT", "true")
    thr = LeadRhythmThresholds.from_env()
    assert thr.separability_floor == pytest.approx(0.33)
    assert thr.allow_spectral_emit is True


def test_classify_roles_respects_custom_margin_min():
    lead = RoleFeatures(70.0, 4.0, 2.5, 1.3, 90.0, 0.3)
    rhythm = RoleFeatures(55.0, 10.0, 5.0, 2.2, 70.0, 0.15)
    assignment, margin, detail = classify_lead_rhythm_roles(
        lead, rhythm, margin_min=0.99
    )
    assert assignment == "ambiguous"
    assert detail["margin_min"] == 0.99
    assert margin < 0.99


def test_spectral_pair_runs(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 1.5, int(sr * 1.5), endpoint=False)
    left = np.sin(2 * np.pi * 440 * t) + 0.3 * np.random.RandomState(0).randn(len(t))
    right = left.copy()
    path = tmp_path / "guitar.wav"
    _write_stereo(path, left, right, sr)
    pair = build_spectral_pair(path)
    assert pair is None or pair.method == "spectral"


def test_eval_scorer_aggregate_metrics():
    from eval.lead_rhythm.score_lead_rhythm import ClipResult, aggregate

    rows = [
        ClipResult("a", "hard_pan", 2, "left", "lead_rhythm", "spatial", True, True, 0.3, 0.5, "ok", 0.1),
        ClipResult("b", "mono_single", 1, None, "ambiguous", "none", False, None, None, None, "no", 0.1),
        ClipResult("c", "centered_overlap", 2, None, "ambiguous", "register", False, None, 0.1, 0.2, "low", 0.1),
        ClipResult("d", "hard_pan", 2, "left", "lead_rhythm", "spatial", True, False, 0.2, 0.4, "ok", 0.1),
    ]
    s = aggregate(rows)
    assert s["n"] == 4
    assert s["split_precision"] == pytest.approx(1.0)  # both emits are gt_parts=2
    assert s["split_recall"] == pytest.approx(1.0)  # the refused twin is not a miss
    assert s["ambiguous_rate_on_gt_le1"] == pytest.approx(1.0)
    assert s["label_correctness"] == pytest.approx(0.5)


def test_eval_readme_keeps_register_withheld_and_centered_twins():
    readme = (Path(__file__).resolve().parents[1] / "eval/lead_rhythm/README.md").read_text(
        encoding="utf-8"
    )
    policy = readme.split("### Policy (2026-07-17, updated)", 1)[1].split("### Mild-pan", 1)[0]
    cases = readme.split("## Cases", 1)[1].split("## Automated scorer", 1)[0]
    assert "Always emit" not in policy
    twin_row = next(line for line in cases.splitlines() if "Centered overlapping" in line)
    assert "force emit" not in twin_row
    assert "one Guitar track" in twin_row
    assert "register_withheld" in policy
    assert "every emit mode" in policy
    assert "May emit via `method=register`" not in cases


def test_results_gate_requires_a_listen(tmp_path: Path):
    from eval.lead_rhythm.score_lead_rhythm import ClipResult, aggregate, write_results_md

    rows = [
        ClipResult("c", "centered_overlap", 2, None, "lead_rhythm", "register", True, None, 0.1, 0.2, "forced", 0.1,
                   si_sdr_lead=9.0, si_sdr_rhythm=9.0),
    ]
    summary = aggregate(rows)
    assert summary["mean_si_sdr_when_gt"] == pytest.approx(9.0)
    out = tmp_path / "RESULTS.md"
    write_results_md(out, rows, summary)
    text = out.read_text(encoding="utf-8")
    gate = text.split("## Gate", 1)[1]
    assert "listen" in gate.lower()
    assert "not a pass" in gate
    assert "centered_overlap" in gate
    assert "fails the run" in gate


def test_split_recall_excludes_centered_overlap():
    from eval.lead_rhythm.score_lead_rhythm import ClipResult, aggregate

    rows = [
        ClipResult("a", "hard_pan", 2, "left", "lead_rhythm", "spatial", True, True, 0.3, 0.5, "ok", 0.1),
        ClipResult("c", "centered_overlap", 2, None, "ambiguous", "register", False, None, 0.1, 0.2, "low", 0.1),
    ]
    s = aggregate(rows)
    assert s["split_recall"] == pytest.approx(1.0)
    assert s["centered_twins_kept_whole"] == pytest.approx(1.0)
    assert s["by_mix_type"]["centered_overlap"]["centered_twins_kept_whole"] == pytest.approx(1.0)
    assert s["by_mix_type"]["centered_overlap"]["recall_gt2"] is None

    emitted_twin = ClipResult(
        "e", "centered_overlap", 2, None, "lead_rhythm", "register", True, None, 0.1, 0.2, "forced", 0.1
    )
    s2 = aggregate(rows + [emitted_twin])
    assert s2["split_recall"] == pytest.approx(1.0)
    assert s2["centered_twins_kept_whole"] == pytest.approx(0.5)


def test_midside_pair_centered_lead_wide_rhythm(tmp_path: Path):
    """Centered lead (Mid) + wide-panned rhythm (Side) should admit midside."""
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    lead = np.sin(2 * np.pi * 880 * t)  # center
    rhythm = np.sin(2 * np.pi * 220 * t)  # wide L/R opposite
    left = 0.7 * lead + 0.55 * rhythm
    right = 0.7 * lead - 0.55 * rhythm
    path = tmp_path / "guitar.wav"
    _write_stereo(path, left, right, sr)
    pair = build_midside_pair(path)
    assert pair is not None
    assert pair.method == "midside"
    assert pair.balance_ratio is not None and pair.balance_ratio >= 0.04


def test_midside_pair_rejects_identical_mono(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    mono = np.sin(2 * np.pi * 440 * t)
    path = tmp_path / "guitar.wav"
    _write_stereo(path, mono, mono, sr)
    assert build_midside_pair(path) is None


def test_split_midside_centered_lead_wide_rhythm(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    lead = np.sin(2 * np.pi * 880 * t)
    rhythm = 0.6 * np.sin(2 * np.pi * 180 * t)
    left = 0.7 * lead + rhythm
    right = 0.7 * lead - rhythm
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)
    # v2 picks the centered-vs-wide split (v1 split left/right sample by sample).
    # Both parts are plain single-note tones, so which one is "lead" is genuinely
    # unclear: confident mode keeps one Guitar stem and says so.
    extra_conf, diag_conf = split_lead_rhythm_guitar(
        guitar, tmp_path / "conf", use_basic_pitch=False, emit_mode="confident"
    )
    assert diag_conf.outcome == "ambiguous"
    assert diag_conf.method == "midside"
    assert diag_conf.reason_code == "unclear_roles"
    assert "lead_guitar" not in extra_conf

    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "be", use_basic_pitch=False, emit_mode="best_effort"
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "midside"
    lead_audio, _ = sf.read(str(extra["lead_guitar"]))
    rhythm_audio, _ = sf.read(str(extra["rhythm_guitar"]))
    # Default lead = the centered part; it stays centered. The wide part keeps
    # its width instead of being folded to mono.
    assert _dominant_hz(lead_audio.mean(axis=1), sr) == pytest.approx(880, abs=5)
    lead_side = 0.5 * (lead_audio[:, 0] - lead_audio[:, 1])
    lead_mid = 0.5 * (lead_audio[:, 0] + lead_audio[:, 1])
    assert np.sqrt(np.mean(lead_side**2)) < 0.03 * np.sqrt(np.mean(lead_mid**2))
    side = 0.5 * (rhythm_audio[:, 0] - rhythm_audio[:, 1])
    assert _dominant_hz(side, sr) == pytest.approx(180, abs=5)
    assert np.sqrt(np.mean(side**2)) > 0.3


def test_default_isolate_selected_stems_combined_guitar_only():
    from ui.isolate_state import custom_selected_stems

    selected = custom_selected_stems(
        ["vocals", "guitar", "lead_guitar", "rhythm_guitar"],
        ("guitar",),
    )
    assert selected["guitar"] is True
    assert selected["lead_guitar"] is False
    assert selected["rhythm_guitar"] is False
    assert selected["vocals"] is False


def test_edited_spectrum_uses_quarter_hop_and_masks_sum_to_one():
    """Both streams are inverse STFTs of the mixture spectrum times complementary masks."""
    import librosa

    from audio_to_tab.lead_rhythm import RENDER_HOP, RENDER_N_FFT, stft_mask_render

    assert RENDER_HOP == RENDER_N_FFT // 4
    sr = 44100
    rng = np.random.default_rng(0)
    stereo = (0.2 * rng.standard_normal((int(sr * 1.5), 2))).astype(np.float32)
    mask_value = 0.3
    a, b = stft_mask_render(
        stereo, sr, lambda sl, sr_, freqs: np.full(sl.shape, mask_value, dtype=np.float32)
    )
    spec_l = librosa.stft(stereo[:, 0], n_fft=RENDER_N_FFT, hop_length=RENDER_HOP)
    spec_r = librosa.stft(stereo[:, 1], n_fft=RENDER_N_FFT, hop_length=RENDER_HOP)
    n = len(stereo)
    for ch, spec in enumerate((spec_l, spec_r)):
        want_a = librosa.istft(spec * mask_value, hop_length=RENDER_HOP, length=n)
        want_b = librosa.istft(spec * (1.0 - mask_value), hop_length=RENDER_HOP, length=n)
        assert np.max(np.abs(a[:, ch] - want_a)) < 1e-4
        assert np.max(np.abs(b[:, ch] - want_b)) < 1e-4
    assert np.max(np.abs(a + b - stereo)) < 2e-3


def test_length3_close_keeps_a_short_fill():
    """Length-3 close fills one-window holes. It deletes no run, so a short fill survives."""
    from audio_to_tab.lead_rhythm import _close_labels

    def close(values: list[int]) -> list[int]:
        return _close_labels(np.array(values, dtype=bool)).astype(int).tolist()

    assert close([1, 1, 0, 1, 1]) == [1, 1, 1, 1, 1]
    assert close([0, 0, 1, 1, 0, 0, 0]) == [0, 0, 1, 1, 0, 0, 0]
    assert close([0, 0, 1, 1, 1, 0, 0]) == [0, 0, 1, 1, 1, 0, 0]
    # A close never removes a lone label: deleting it is the 4 s merge this change removed.
    assert close([0, 0, 1, 0, 0]) == [0, 0, 1, 0, 0]


def test_vocal_stem_energy_blocks_pitch_lead():
    """A window with vocal energy gets no lead credit from pitch (voiced probability, movement)."""
    from audio_to_tab.lead_rhythm import _temporal_lead_scores

    voiced = np.array([0.95, 0.2, 0.4, 0.6])
    conc = np.array([0.3, 0.3, 0.4, 0.2])
    reg = np.array([60.0, 60.0, 62.0, 58.0])
    movement = np.array([0.1, 0.1, 0.2, 0.05])
    level = np.array([-10.0, -12.0, -11.0, -14.0])
    vocal = np.array([1.0, 0.0, 0.0, 0.0])
    sung, _, used = _temporal_lead_scores(voiced, conc, reg, movement, level, vocal)
    silent_pitch, _, _ = _temporal_lead_scores(
        np.array([0.0, 0.2, 0.4, 0.6]), conc, reg, movement, level, vocal
    )
    assert used is True
    assert sung[0] == pytest.approx(silent_pitch[0])


def test_low_register_needs_concentration_and_movement_for_lead():
    """C3–E3 alone does not mark Lead: chroma concentration and movement must agree."""
    from audio_to_tab.lead_rhythm import _temporal_lead_scores

    reg = np.array([50.0, 60.0, 62.0, 58.0])
    flat = np.array([0.1, 0.5, 0.6, 0.2])
    _, gate_flat, _ = _temporal_lead_scores(
        np.array([0.5, 0.2, 0.4, 0.6]), flat, reg, np.array([0.1, 0.1, 0.2, 0.05]),
        np.array([-10.0, -12.0, -11.0, -14.0]), None,
    )
    assert not bool(gate_flat[0])
    agree = np.array([0.9, 0.1, 0.2, 0.1])
    _, gate_agree, _ = _temporal_lead_scores(
        np.array([0.5, 0.2, 0.4, 0.6]), agree, reg, agree,
        np.array([-10.0, -12.0, -11.0, -14.0]), None,
    )
    assert bool(gate_agree[0])


def test_si_sdr_prefers_matching_assignment(tmp_path: Path):
    """Eval scorer SI-SDR helpers: identical signals score high; swap still finds best pair."""
    from eval.lead_rhythm.score_lead_rhythm import _best_si_sdr_pair, _si_sdr

    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    lead = np.sin(2 * np.pi * 660 * t).astype(np.float32)
    rhythm = np.sin(2 * np.pi * 150 * t).astype(np.float32)
    assert _si_sdr(lead, lead) > 40.0
    # Direct assignment
    dl, dr = _best_si_sdr_pair(lead, rhythm, lead, rhythm)
    assert dl > 40.0 and dr > 40.0
    # Swapped estimates still recover via best-of-two
    sl, sr_ = _best_si_sdr_pair(rhythm, lead, lead, rhythm)
    assert sl > 40.0 and sr_ > 40.0


def test_make_synthetic_clips_writes_mild_pan(tmp_path: Path):
    from eval.lead_rhythm.make_synthetic_clips import mild_pan

    entry = mild_pan(tmp_path)
    assert entry["mix_type"] == "mild_pan"
    guitar = tmp_path / "mild_pan_example" / "guitar.wav"
    assert guitar.exists()
    assert (tmp_path / "mild_pan_example" / "gt_lead.wav").exists()
    assert (tmp_path / "mild_pan_example" / "gt_rhythm.wav").exists()


def test_isolate_default_stage1_model_is_htdemucs_6s():
    from audio_to_tab.isolate import IsolateConfig, SUPPORTED_MODELS
    from ui.isolate_state import DEFAULT_TRACK_OPTIONS, resolve_track_selection

    assert IsolateConfig().model == "htdemucs_6s"
    assert "htdemucs_6s" in SUPPORTED_MODELS
    default = resolve_track_selection(DEFAULT_TRACK_OPTIONS)
    assert default["model"] == "htdemucs_6s"
    assert default["emit_stems"] == ("vocals", "guitar")
    assert "piano" not in default["emit_stems"]


# --- v2 (REVIEW_AND_PLAN.md LR-1 / LR-2 / LR-3) -----------------------------------


def test_stft_mask_render_reconstructs_across_blocks():
    from audio_to_tab.lead_rhythm import stft_mask_render

    sr = 8000
    rng = np.random.RandomState(0)
    x = (0.3 * rng.randn(sr * 5, 2)).astype(np.float32)

    def half(spec_l, _spec_r, _freqs):
        return np.full(spec_l.shape, 0.3)

    a, b = stft_mask_render(x, sr, half, block_sec=1.0, overlap_sec=0.25)
    assert a.shape == x.shape and b.shape == x.shape
    assert np.max(np.abs((a + b) - x)) < 1e-3
    assert np.max(np.abs(a - 0.3 * x)) < 1e-3


def test_spatial_split_keeps_stereo_and_full_length(tmp_path: Path):
    """Hard-panned parts: stems keep their side (v1 folded them to mono) and run to the end."""
    sr = 22050
    t = np.arange(int(sr * 12)) / sr
    rhythm = 0.4 * np.sin(2 * np.pi * 220 * t)
    lead = 0.4 * np.sin(2 * np.pi * 880 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, rhythm, lead, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, emit_mode="best_effort"
    )
    assert diag.method == "spatial"
    a, _ = sf.read(str(extra["lead_guitar"]))
    b, _ = sf.read(str(extra["rhythm_guitar"]))
    assert len(a) == len(t) and len(b) == len(t)
    for stem in (a, b):
        louder = int(np.argmax(np.sqrt(np.mean(stem**2, axis=0))))
        quieter = 1 - louder
        assert np.sqrt(np.mean(stem[:, quieter] ** 2)) < 0.1 * np.sqrt(np.mean(stem[:, louder] ** 2))
        assert np.sqrt(np.mean(stem[-sr:] ** 2)) > 0.05  # not silent at the end


def test_register_cut_is_not_labeled_lead_rhythm(tmp_path: Path):
    """A centered high-versus-low cut stays one Guitar track in every emit mode."""
    sr = 44100
    t = np.linspace(0, 1.5, int(sr * 1.5), endpoint=False)
    mono = (0.3 * np.sin(2 * np.pi * 150 * t) + 0.3 * np.sin(2 * np.pi * 1500 * t)).astype(
        np.float32
    )
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    message = (
        "A high-versus-low cut was not used as Lead and Rhythm, so this stays one Guitar track."
    )
    for mode in ("best_effort", "prefer_split", "confident"):
        extra, diag = split_lead_rhythm_guitar(
            guitar, tmp_path / mode, use_basic_pitch=False, emit_mode=mode
        )
        assert "lead_guitar" not in extra
        assert diag.reason_code == "register_withheld"
        assert diag.user_message == message
        assert "Split into Lead" not in diag.user_message


def test_register_pair_renders_whole_song(tmp_path: Path):
    """v1 rendered only the analysis window and padded silence (stems went quiet after 90 s)."""
    sr = 8000
    thr = LeadRhythmThresholds(analyze_window_sec=1.0)
    t = np.arange(int(sr * 4)) / sr
    mono = (0.3 * np.sin(2 * np.pi * 150 * t) + 0.3 * np.sin(2 * np.pi * 1500 * t)).astype(np.float32)
    path = tmp_path / "guitar.wav"
    _write_stereo(path, mono, mono, sr)
    pair = build_register_pair(path, thresholds=thr)
    assert pair is not None
    a_full, b_full = pair.full_stereo()  # analysis uses a window; output is the whole song
    assert len(a_full) == len(t)
    tail = slice(3 * sr, 4 * sr)
    assert np.sqrt(np.mean(a_full[tail] ** 2)) > 0.1
    assert np.sqrt(np.mean(b_full[tail] ** 2)) > 0.1


def _write_role_switch(tmp_path: Path, layout):
    from eval.lead_rhythm.make_synthetic_clips import SR, role_switch_song

    guitar_m, vocals, lead, rhythm = role_switch_song(layout)
    guitar = tmp_path / "guitar.wav"
    vocals_path = tmp_path / "vocals.wav"
    _write_stereo(guitar, guitar_m, guitar_m, SR)
    sf.write(str(vocals_path), vocals, SR)
    return guitar, vocals_path, lead, rhythm, SR


def test_temporal_split_one_guitar_rhythm_then_solo(tmp_path: Path):
    """One centered track: verse strumming → solo (vocals stop) → verse.

    Quality is judged against the known parts: SI-SDR of each stem vs its ground
    truth, the solo boundaries within ~1 s, and Lead + Rhythm == Guitar.
    """
    guitar, vocals, gt_lead, gt_rhythm, sr = _write_role_switch(
        tmp_path, [("chords", 20), ("solo", 15), ("chords", 20)]
    )
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, vocals_path=vocals
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "temporal"
    assert diag.reason_code == "split"
    lead_segs = [s for s in diag.features["temporal"]["segments"] if s["role"] == "lead"]
    assert len(lead_segs) == 1
    assert lead_segs[0]["start"] == pytest.approx(20.0, abs=1.0)
    assert lead_segs[0]["end"] == pytest.approx(35.0, abs=1.0)
    lead, _ = sf.read(str(extra["lead_guitar"]))
    rhythm, _ = sf.read(str(extra["rhythm_guitar"]))
    src, _ = sf.read(str(guitar))
    assert _si_sdr(lead[:, 0], gt_lead) > 15.0
    assert _si_sdr(rhythm[:, 0], gt_rhythm) > 15.0
    assert np.max(np.abs(lead + rhythm - src)) < 2e-3
    assert "Lead found at 0:2" in diag.user_message


@pytest.mark.parametrize("mode", ["confident", "prefer_split"])
def test_temporal_refuses_single_rhythm_part(tmp_path: Path, mode: str):
    """Only strumming (with vocals): one part, so even prefer_split keeps one Guitar."""
    guitar, vocals, _, _, _ = _write_role_switch(tmp_path, [("chords", 40)])
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, vocals_path=vocals, emit_mode=mode
    )
    assert "lead_guitar" not in extra
    assert diag.outcome == "ambiguous"
    assert diag.features["temporal"]["confident"] is False
    assert "one Guitar track" in diag.user_message


def _centered_lead_wide_rhythm(tmp_path: Path) -> tuple[Path, int]:
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    lead = np.sin(2 * np.pi * 880 * t)
    rhythm = 0.6 * np.sin(2 * np.pi * 180 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, 0.7 * lead + rhythm, 0.7 * lead - rhythm, sr)
    return guitar, sr


def test_prefer_split_emits_two_parts_when_labels_unsure(tmp_path: Path):
    """The person's report: two guitars found, roles unclear → confident merged them.

    prefer_split (what the app uses when the box is ticked) splits anyway, flags
    the labels as a best guess, and still puts the centered part in Lead.
    """
    guitar, sr = _centered_lead_wide_rhythm(tmp_path)
    _, conf = split_lead_rhythm_guitar(guitar, tmp_path / "c", use_basic_pitch=False)
    assert conf.reason_code == "unclear_roles"

    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "p", use_basic_pitch=False, emit_mode="prefer_split"
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.reason_code == "split_labels_unsure"
    assert diag.features["two_parts_found"] is True
    assert "best guess" in diag.user_message and "Swap" in diag.user_message
    lead_audio, _ = sf.read(str(extra["lead_guitar"]))
    assert _dominant_hz(lead_audio.mean(axis=1), sr) == pytest.approx(880, abs=5)


def test_prefer_split_keeps_mono_single_part(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 1.0, sr, endpoint=False)
    mono = np.sin(2 * np.pi * 440 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, emit_mode="prefer_split"
    )
    assert "lead_guitar" not in extra
    assert diag.outcome == "ambiguous"


def test_resolve_mode_accepts_prefer_split():
    from audio_to_tab.lead_rhythm import resolve_lead_rhythm_mode

    assert resolve_lead_rhythm_mode("prefer_split") == "prefer_split"
    with pytest.raises(ValueError):
        resolve_lead_rhythm_mode("sometimes")


def test_swap_lead_rhythm_stems(tmp_path: Path):
    import json

    from ui.guitar_fixup import swap_lead_rhythm_stems

    sr = 8000
    t = np.arange(sr) / sr
    lead = tmp_path / "lead_guitar.wav"
    rhythm = tmp_path / "rhythm_guitar.wav"
    _write_stereo(lead, np.sin(2 * np.pi * 880 * t), np.sin(2 * np.pi * 880 * t), sr)
    _write_stereo(rhythm, np.sin(2 * np.pi * 220 * t), np.sin(2 * np.pi * 220 * t), sr)
    (tmp_path / "guitar_split_diagnostics.json").write_text(
        json.dumps({"outcome": "lead_rhythm", "features": {}}), encoding="utf-8"
    )
    result = swap_lead_rhythm_stems(
        stem_paths={"lead_guitar": lead, "rhythm_guitar": rhythm}, run_dir=tmp_path
    )
    assert result.ok
    new_lead, _ = sf.read(str(lead))
    assert _dominant_hz(new_lead[:, 0], sr) == pytest.approx(220, abs=5)
    diag = json.loads((tmp_path / "guitar_split_diagnostics.json").read_text(encoding="utf-8"))
    assert diag["features"]["labels_swapped"] is True
    assert not list(tmp_path.glob("*.swap-tmp.wav"))
    assert not swap_lead_rhythm_stems(stem_paths={}, run_dir=tmp_path).ok


def test_near_silent_guitar_is_skipped(tmp_path: Path):
    sr = 22050
    t = np.arange(sr * 3) / sr
    quiet = 1e-4 * np.sin(2 * np.pi * 220 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, quiet, quiet, sr)
    extra, diag = split_lead_rhythm_guitar(guitar, tmp_path / "out", use_basic_pitch=False)
    assert "lead_guitar" not in extra
    assert diag.outcome == "skipped"
    assert diag.reason_code == "not_present"
    assert "almost silent" in diag.user_message


def test_missing_guitar_message(tmp_path: Path):
    extra, diag = split_lead_rhythm_guitar(tmp_path / "nope.wav", tmp_path, use_basic_pitch=False)
    assert diag.reason_code == "missing"
    data = (tmp_path / "guitar_split_diagnostics.json").read_text(encoding="utf-8")
    assert "nothing to split" in data


def test_user_message_for_every_code():
    from audio_to_tab.lead_rhythm import REASON_CODES, user_message_for

    for code in REASON_CODES:
        assert user_message_for(code, method="spatial").strip()
    msg = user_message_for(
        "split",
        method="temporal",
        features={
            "simultaneous_method": "midside",
            "temporal": {"segments": [{"start": 72, "end": 100, "role": "lead"}]},
        },
    )
    assert "when each part plays" in msg and "centered" in msg and "1:12–1:40" in msg
    assert "best guess" in user_message_for("split_low_confidence", method="register")


def test_infer_reason_code_withholds_register():
    from audio_to_tab.lead_rhythm import infer_reason_code

    assert infer_reason_code("ambiguous", "register") == "register_withheld"
    assert infer_reason_code("skipped", "register") == "register_withheld"
    assert infer_reason_code("lead_rhythm", "register", forced_emit=True) == "split_low_confidence"


def test_overlap_message_says_why_it_stays_one_track():
    from audio_to_tab.lead_rhythm import user_message_for

    text = user_message_for("overlap")
    assert text == (
        "Both guitars are in the center and playing at the same time. "
        "Splitting them would add clicks, dropouts, and musical noise, which is "
        "worse for practice than still hearing the other part. This stays one Guitar track."
    )


# --- Desktop wiring (LR-3 / LR-4 / FB-1) ------------------------------------------


def test_lead_rhythm_supported_for_any_engine_with_a_guitar_stem():
    from ui.isolate_state import lead_rhythm_supported

    assert lead_rhythm_supported("htdemucs_6s")
    assert lead_rhythm_supported("bs_roformer_sw")
    assert lead_rhythm_supported("htdemucs_6s", emit_stems=("vocals", "guitar"))
    assert not lead_rhythm_supported("htdemucs")  # 4-stem: no guitar stem
    assert not lead_rhythm_supported("htdemucs_6s", two_stems="vocals")
    assert not lead_rhythm_supported("htdemucs_6s", emit_stems=("vocals", "drums"))


def test_engine_fields_lead_rhythm_is_opt_in_in_lite_and_pro():
    from ui.isolate_state import resolve_pro_engine_job_fields

    kwargs = dict(
        model="htdemucs_6s",
        quality="fast",
        two_stems=None,
        two_pass=False,
        fold_other_into_guitar=True,
        fold_other_mode="best_effort",
    )
    for pro in (False, True):
        assert resolve_pro_engine_job_fields({}, is_pro=pro, **kwargs)["lead_rhythm"] is False
        on = resolve_pro_engine_job_fields({"isolate_lead_rhythm": True}, is_pro=pro, **kwargs)
        assert on["lead_rhythm"] is True
        # Ticking the box = the person wants Lead and Rhythm.
        assert on["lead_rhythm_mode"] == "prefer_split"
    blocked = resolve_pro_engine_job_fields(
        {"isolate_lead_rhythm": True}, is_pro=True, lead_rhythm_allowed=False, **kwargs
    )
    assert blocked["lead_rhythm"] is False


def test_mixer_shows_pair_or_combined_never_both():
    from ui.isolate_state import (
        LEAD_RHYTHM_VIEW_COMBINED,
        LEAD_RHYTHM_VIEW_SPLIT,
        mixer_stems_for_view,
    )

    stems = {"vocals": 1, "guitar": 2, "lead_guitar": 3, "rhythm_guitar": 4}
    assert set(mixer_stems_for_view(stems, LEAD_RHYTHM_VIEW_SPLIT)) == {
        "vocals",
        "lead_guitar",
        "rhythm_guitar",
    }
    assert set(mixer_stems_for_view(stems, None)) == {"vocals", "lead_guitar", "rhythm_guitar"}
    assert set(mixer_stems_for_view(stems, LEAD_RHYTHM_VIEW_COMBINED)) == {"vocals", "guitar"}
    plain = {"vocals": 1, "guitar": 2}
    assert mixer_stems_for_view(plain, LEAD_RHYTHM_VIEW_SPLIT) == plain


def test_guitar_split_notice_levels_and_v1_diagnostics():
    from ui.isolate_state import guitar_split_notice

    assert guitar_split_notice({}) is None
    ok = guitar_split_notice({"outcome": "lead_rhythm", "method": "temporal", "reason_code": "split", "user_message": "Split."})
    assert ok["level"] == "success" and ok["split"] and ok["text"] == "Split."
    # v1 file: no reason_code / user_message → mapped, still plain language.
    old_refused = guitar_split_notice({"outcome": "ambiguous", "method": "midside", "forced_emit": True})
    assert old_refused["level"] == "info" and "one Guitar track" in old_refused["text"]
    old_forced = guitar_split_notice({"outcome": "lead_rhythm", "method": "register", "forced_emit": True})
    assert old_forced["level"] == "warning" and old_forced["low_confidence"]


def test_split_finished_song_records_artifacts(tmp_path: Path):
    """Post-hoc 'Split guitar' on a finished run: new stems land in meta.json."""
    import json

    from eval.lead_rhythm.make_synthetic_clips import SR, role_switch_song
    from ui.guitar_fixup import split_mixer_guitar_lead_rhythm

    guitar_m, vocals, _, _ = role_switch_song([("chords", 20), ("solo", 15), ("chords", 20)])
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    guitar = run_dir / "guitar.wav"
    vocals_path = run_dir / "vocals.wav"
    _write_stereo(guitar, guitar_m, guitar_m, SR)
    sf.write(str(vocals_path), vocals, SR)
    (run_dir / "meta.json").write_text(
        json.dumps({"page": "isolate", "title": "t", "artifacts": {"guitar": str(guitar)}}),
        encoding="utf-8",
    )
    result = split_mixer_guitar_lead_rhythm(
        stem_paths={"guitar": guitar, "vocals": vocals_path}, run_dir=run_dir
    )
    assert result.ok
    assert "Lead and Rhythm" in result.message
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    assert {"guitar", "lead_guitar", "rhythm_guitar", "guitar_split_diagnostics"} <= set(
        meta["artifacts"]
    )
    assert meta["title"] == "t"
    assert guitar.exists()


def test_split_finished_song_without_guitar(tmp_path: Path):
    from ui.guitar_fixup import split_mixer_guitar_lead_rhythm

    result = split_mixer_guitar_lead_rhythm(stem_paths={}, run_dir=tmp_path)
    assert not result.ok and "no Guitar track" in result.message


def test_guitar_weights_fallback_diagnostics(tmp_path: Path):
    import json

    from audio_to_tab.isolate import write_guitar_weights_diagnostics

    path = write_guitar_weights_diagnostics(
        tmp_path, requested="htdemucs_6s_guitar_ft", reason="RuntimeError: no weights"
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["fallback"] is True and data["used"] == "htdemucs_6s"
    assert "standard" in data["user_message"]


# --- Gated repetition (off unless ATT_LR_ALLOW_REPETITION / the threshold flag) ---

_LOOP_PERIOD_SEC = 0.5
_LOOP_COPIES = 8


def _repeating_loop_plus_chirp(sr: int = 44100) -> np.ndarray:
    """Eight copies of a 0.5 s tone burst, plus a slow chirp in another band.

    The burst fills a bit over half of each 0.5 s copy and then rests, so the
    loop has one clear period. The chirp stays well above that tone.
    """
    n = int(sr * _LOOP_PERIOD_SEC * _LOOP_COPIES)
    t = np.arange(n) / sr
    loop = np.zeros(n, dtype=np.float64)
    burst = int(sr * _LOOP_PERIOD_SEC * 0.55)
    fade = max(1, int(sr * 0.008))
    env = np.ones(burst)
    ramp = np.linspace(0.0, 1.0, fade)
    env[:fade] = ramp
    env[-fade:] = ramp[::-1]
    tone = env * np.sin(2 * np.pi * 330.0 * np.arange(burst) / sr)
    for i in range(_LOOP_COPIES):
        start = int(round(i * _LOOP_PERIOD_SEC * sr))
        end = min(start + burst, n)
        loop[start:end] = tone[: end - start]
    dur = n / sr
    f0, f1 = 2000.0, 3800.0
    phase = 2 * np.pi * (f0 * t + (f1 - f0) * (t**2) / (2.0 * dur))
    chirp = 0.30 * np.sin(phase)
    mono = loop + chirp
    peak = float(np.max(np.abs(mono)))
    return (0.8 * mono / max(peak, 1e-8)).astype(np.float32)


def _norm_autocorr_at(x: np.ndarray, sr: int, lag_sec: float) -> float:
    x = np.asarray(x, dtype=np.float64)
    x = x - float(np.mean(x))
    lag = int(round(lag_sec * sr))
    if lag <= 0 or lag >= len(x):
        return 0.0
    a = x[:-lag]
    b = x[lag:]
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def test_repetition_stays_off_for_the_product_checkbox(tmp_path: Path):
    """prefer_split is the product checkbox. It must not turn the repetition mask on."""
    sr = 44100
    mono = _repeating_loop_plus_chirp(sr)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, _diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, emit_mode="prefer_split"
    )
    assert "lead_guitar" not in extra


def test_repetition_splits_a_loop_under_a_changing_line(tmp_path: Path):
    sr = 44100
    mono = _repeating_loop_plus_chirp(sr)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(allow_repetition_emit=True),
    )
    assert diag.method == "repetition"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra
    lead, _ = sf.read(str(extra["lead_guitar"]))
    rhythm, _ = sf.read(str(extra["rhythm_guitar"]))
    src, _ = sf.read(str(guitar))
    assert np.max(np.abs(lead + rhythm - src)) < 2e-3
    rhythm_ac = _norm_autocorr_at(rhythm.mean(axis=1), sr, _LOOP_PERIOD_SEC)
    lead_ac = _norm_autocorr_at(lead.mean(axis=1), sr, _LOOP_PERIOD_SEC)
    assert rhythm_ac > lead_ac


def test_repetition_refuses_two_changing_centered_tones(tmp_path: Path):
    sr = 44100
    t = np.linspace(0, 4.0, int(sr * 4.0), endpoint=False)
    mono = (0.4 * np.sin(2 * np.pi * 220 * t) + 0.4 * np.sin(2 * np.pi * 440 * t)).astype(
        np.float32
    )
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(allow_repetition_emit=True),
    )
    assert "lead_guitar" not in extra
    assert diag.reason_code != "split"


def test_score_clip_ignores_repetition_env(tmp_path: Path, monkeypatch):
    """The scorer's default must not inherit ATT_LR_ALLOW_REPETITION, even on prefer_split."""
    from eval.lead_rhythm.score_lead_rhythm import score_clip

    sr = 44100
    mono = _repeating_loop_plus_chirp(sr)
    clips = tmp_path / "clips"
    clips.mkdir()
    _write_stereo(clips / "loop.wav", mono, mono, sr)
    monkeypatch.setenv("ATT_LR_ALLOW_REPETITION", "1")
    result = score_clip(
        {"id": "loop", "path": "loop.wav", "gt_parts": 2, "mix_type": "repeating_loop"},
        clips_dir=clips,
        work_dir=tmp_path / "out",
        use_basic_pitch=False,
        emit_mode="prefer_split",
    )
    assert result.method != "repetition"
    assert not result.emitted


def test_scorer_cli_accepts_prefer_split_and_explicit_repetition(tmp_path: Path, monkeypatch):
    import sys

    from eval.lead_rhythm import score_lead_rhythm

    seen: dict[str, object] = {}

    def fake_score_clip(entry, **kwargs):
        seen.update(kwargs)
        raise SystemExit("stop after parsing")

    monkeypatch.setattr(score_lead_rhythm, "score_clip", fake_score_clip)
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"clips": [{"id": "x", "path": "x.wav"}]}', encoding="utf-8")
    monkeypatch.setattr(
        sys,
        "argv",
        ["score", "--manifest", str(manifest), "--emit-mode", "prefer_split", "--allow-repetition"],
    )
    with pytest.raises(SystemExit):
        score_lead_rhythm.main()
    assert seen["emit_mode"] == "prefer_split"
    assert seen["allow_repetition"] is True


@pytest.mark.parametrize("emit_mode", ["confident", "prefer_split", "best_effort"])
def test_centered_same_register_twins_stay_one_track(tmp_path: Path, emit_mode: str):
    """330 Hz + 349 Hz, left identical to right: no lead file in any emit mode."""
    sr = 44100
    t = np.linspace(0, 4.0, int(sr * 4.0), endpoint=False)
    mono = (0.4 * np.sin(2 * np.pi * 330 * t) + 0.4 * np.sin(2 * np.pi * 349 * t)).astype(np.float32)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    extra, _diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, emit_mode=emit_mode
    )
    assert "lead_guitar" not in extra
    assert "rhythm_guitar" not in extra


def test_score_clip_allow_repetition_is_explicit(tmp_path: Path, monkeypatch):
    """Comfort-test clip 3 is run on purpose with the flag, never by the env alone."""
    from eval.lead_rhythm.score_lead_rhythm import score_clip

    sr = 44100
    mono = _repeating_loop_plus_chirp(sr)
    clips = tmp_path / "clips"
    clips.mkdir()
    _write_stereo(clips / "loop.wav", mono, mono, sr)
    monkeypatch.delenv("ATT_LR_ALLOW_REPETITION", raising=False)
    result = score_clip(
        {"id": "loop", "path": "loop.wav", "gt_parts": 2, "mix_type": "repeating_loop"},
        clips_dir=clips,
        work_dir=tmp_path / "out",
        use_basic_pitch=False,
        allow_repetition=True,
    )
    assert result.method == "repetition"
    assert result.emitted


def test_hard_pan_still_beats_repetition(tmp_path: Path):
    """Left sine vs right sine: a spatial split that passed is not replaced."""
    sr = 44100
    t = np.linspace(0, 1.5, int(sr * 1.5), endpoint=False)
    left = np.sin(2 * np.pi * 220 * t)
    right = np.sin(2 * np.pi * 880 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)
    _extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        emit_mode="prefer_split",
        thresholds=LeadRhythmThresholds(allow_repetition_emit=True),
    )
    assert diag.method == "spatial"


def test_playing_level_gap_uses_the_loud_part_of_a_short_solo():
    """A short solo must not look quiet just because the rest of the file is silence."""
    from audio_to_tab.lead_rhythm import playing_level_gap_db

    sr = 8000
    n = sr * 8
    t = np.arange(n) / sr
    rhythm = (0.4 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    lead = np.zeros(n, dtype=np.float32)
    solo = slice(sr * 3, sr * 4)
    lead[solo] = 0.4 * np.sin(2 * np.pi * 880 * t[solo])
    gap = playing_level_gap_db(lead, rhythm, sr)
    assert gap < 6.0


def test_playing_level_gap_flags_a_full_length_quiet_residual():
    from audio_to_tab.lead_rhythm import LEVEL_BALANCE_MAX_DB, playing_level_gap_db

    sr = 8000
    t = np.arange(sr * 2) / sr
    rhythm = (0.4 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    lead = (0.04 * np.sin(2 * np.pi * 880 * t)).astype(np.float32)
    gap = playing_level_gap_db(lead, rhythm, sr)
    assert gap > LEVEL_BALANCE_MAX_DB


def test_split_withholds_a_part_that_is_only_a_quiet_residual(tmp_path: Path):
    """prefer_split must not write a lead file that is far quieter while it plays.

    A loud centered tone plus a much quieter side tone currently comes out of
    the mid/side path about 20 dB down. That is a leftover, not a second part.
    """
    sr = 22050
    t = np.arange(int(sr * 4)) / sr
    loud = 0.4 * np.sin(2 * np.pi * 330 * t)
    quiet = 0.04 * np.sin(2 * np.pi * 370 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, loud + quiet, loud - quiet, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, emit_mode="prefer_split"
    )
    assert "lead_guitar" not in extra
    assert diag.outcome == "ambiguous"
    assert diag.reason_code == "level_imbalance"
    assert "quieter" in diag.user_message
    assert "one Guitar track" in diag.user_message
    assert diag.features["level_gap_db"] > 12.0


def test_split_withholds_leftover_whose_bursts_dodge_the_level_gap(tmp_path: Path):
    """Real report (2026-12-18 debug pack): a loud centered part plus its quiet,
    intermittent stereo width. Brief bursts kept the playing-level gap under
    12 dB, so prefer_split wrote the loud chords as Lead and ~4 % leftover as
    Rhythm. The quieter stream's energy share must withhold that split.
    """
    sr = 22050
    t = np.arange(int(sr * 8)) / sr
    loud = 0.4 * np.sin(2 * np.pi * 330 * t)
    gate = ((t % 2.0) < 0.8).astype(np.float64)  # side part sounds 40 % of the time
    quiet = 0.13 * gate * np.sin(2 * np.pi * 370 * t)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, loud + quiet, loud - quiet, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
    )
    assert "lead_guitar" not in extra
    assert diag.reason_code == "level_imbalance"
    assert diag.features["level_gap_db"] < 12.0
    assert diag.features["minority_energy_share"] < 0.08
    assert "leftover" in diag.user_message
    assert "one Guitar track" in diag.user_message


def test_midside_finds_centered_lead_entering_after_analyze_window(tmp_path: Path):
    """A centered solo entering in the second half of a long song (past analyze_window_sec)
    must still be discovered and confidently labeled Lead over a wide rhythm bed.
    """
    sr = 22050
    dur = 12.0
    t = np.arange(int(sr * dur)) / sr
    # Wide decorrelated rhythm bed playing chords throughout 0..12 s.
    rng = np.random.default_rng(7)
    mod_l = 0.015 * np.cumsum(rng.standard_normal(len(t))) / np.sqrt(sr)
    mod_r = 0.015 * np.cumsum(rng.standard_normal(len(t))) / np.sqrt(sr)
    rhythm_l = 0.25 * (
        np.sin(2 * np.pi * 146.8 * (t + mod_l))
        + 0.7 * np.sin(2 * np.pi * 220.0 * (t + mod_l))
        + 0.5 * np.sin(2 * np.pi * 293.7 * (t + mod_l))
    )
    rhythm_r = -0.25 * (
        np.sin(2 * np.pi * 146.8 * (t + mod_r))
        + 0.7 * np.sin(2 * np.pi * 220.0 * (t + mod_r))
        + 0.5 * np.sin(2 * np.pi * 293.7 * (t + mod_r))
    )
    # Centered single-note lead enters ONLY in the middle of the song (5.0..9.0 s),
    # completely missed by any prefix-only (0..2 s) or head+tail (0..2 s, 10..12 s) window.
    lead = np.zeros_like(t)
    solo = (t >= 5.0) & (t < 9.0)
    ts = t[solo]
    lead[solo] = 0.42 * (
        np.sin(2 * np.pi * 659.25 * ts) + 0.45 * np.sin(2 * np.pi * 1318.5 * ts)
    )

    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, rhythm_l + lead, rhythm_r + lead, sr)
    thr = LeadRhythmThresholds(analyze_window_sec=2.0, temporal_enabled=False)
    extra, diag = split_lead_rhythm_guitar(
        guitar, tmp_path / "out", use_basic_pitch=False, thresholds=thr, emit_mode="prefer_split"
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "midside"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra
    lead_out, _ = sf.read(str(extra["lead_guitar"]))
    assert _dominant_hz(lead_out[solo].mean(axis=1), sr) == pytest.approx(659.25, abs=6.0)


def test_temporal_detects_vibrato_solo_without_aliasing(tmp_path: Path):
    """5.4–6 Hz guitar finger vibrato (±0.5 semitones) in C3–E3 must register as pitch
    movement instead of aliasing at a 10.77 Hz pYIN hop (5.38 Hz Nyquist).
    """
    from audio_to_tab.lead_rhythm import analyze_temporal_roles

    sr = 22050
    # 12 s static low chord (C3+E3+G3+B3) -> 10 s D3 (MIDI 50) lead with 5.4 Hz vibrato -> 12 s chord.
    t_chord = np.arange(sr * 12) / sr
    chord = 0.20 * (
        np.sin(2 * np.pi * 130.81 * t_chord)
        + np.sin(2 * np.pi * 164.81 * t_chord)
        + np.sin(2 * np.pi * 196.00 * t_chord)
        + np.sin(2 * np.pi * 246.94 * t_chord)
    )
    t_solo = np.arange(sr * 10) / sr
    vib_rate_hz = 11025.0 / (2.0 * 1024.0)  # 5.383 Hz — right in human 5–7 Hz guitar vibrato
    inst_freq = 146.83 * (2.0 ** (0.52 * np.cos(2 * np.pi * vib_rate_hz * t_solo) / 12.0))
    phase = 2 * np.pi * np.cumsum(inst_freq) / sr
    solo = 0.35 * (np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase))

    mono = np.concatenate([chord, solo, chord]).astype(np.float32)
    stereo = np.column_stack([mono, mono])
    res = analyze_temporal_roles(stereo, sr)
    assert res.confident is True, f"vibrato solo missed: {res.reason} ({res.detail})"
    lead_segs = [s for s in res.segments if s["role"] == "lead"]
    assert len(lead_segs) == 1
    assert lead_segs[0]["start"] == pytest.approx(12.0, abs=1.5)
    assert lead_segs[0]["end"] == pytest.approx(22.0, abs=1.5)


def test_fast_monophonic_solo_beats_sustained_power_chords():
    """A fast 16th-note single-note solo (high note_density, short per-note duration)
    must classify as Lead over slow sustained power chords, not get penalized as Rhythm.
    """
    dur = 4.0
    scale = [59, 62, 64, 66, 69, 71, 69, 66, 64, 62]
    solo_notes = [
        SimpleNamespace(
            pitch=scale[i % len(scale)],
            velocity=84,
            start=i * 0.10,
            end=i * 0.10 + 0.088,
        )
        for i in range(40)
    ]
    chord_voicings = [[50, 57, 62], [52, 59, 64], [48, 55, 60], [50, 57, 62]]
    chord_notes = [
        SimpleNamespace(pitch=p, velocity=86, start=bar * 1.0, end=bar * 1.0 + 0.90)
        for bar, chord in enumerate(chord_voicings)
        for p in chord
    ]
    feat_solo = extract_role_features_from_notes(solo_notes, duration_sec=dur)
    feat_chords = extract_role_features_from_notes(chord_notes, duration_sec=dur)
    assignment, margin, _ = classify_lead_rhythm_roles(feat_solo, feat_chords)
    assert assignment == "a_lead"
    assert margin >= ROLE_MARGIN_MIN


def test_distorted_single_note_lead_beats_scooped_distorted_power_chords(tmp_path: Path):
    """A distorted 2:3 power chord fools pYIN via its f2-f1 subharmonic, and mid-scoop +
    cab fizz gives Rhythm a higher raw spectral centroid than a warm mid-humped (1-3 kHz)
    expressive Lead. Engineer mid-pocket + pitch-mobility cues must keep Lead on Right.
    """
    from scipy.signal import butter, sosfilt

    sr = 22050
    dur = 6.0
    t = np.arange(int(sr * dur)) / sr

    # Left: static A3+E4 (220 + 330 Hz) distorted power chord with scooped 1-3 kHz mids and
    # bright 3.8-6.5 kHz fizz (so pYIN locks onto the 110 Hz IMD difference tone AND its raw
    # spectral centroid is higher than the warm lead!).
    raw_rhythm = np.sin(2 * np.pi * 220.0 * t) + 0.95 * np.sin(2 * np.pi * 330.0 * t)
    dist_rhythm = np.tanh(6.0 * raw_rhythm)
    low_r = sosfilt(butter(2, 420.0, btype="low", fs=sr, output="sos"), dist_rhythm)
    fizz_r = sosfilt(butter(2, [3800.0, 6800.0], btype="band", fs=sr, output="sos"), dist_rhythm)
    rhythm = (0.30 * low_r + 0.95 * fizz_r).astype(np.float32)

    # Right: expressive distorted lead playing faster moving notes + vibrato + bends in a
    # warm 1.0-3.0 kHz Tube-Screamer mid-presence pocket (rolled off above 3.0 kHz).
    scale_hz = np.array([246.94, 293.66, 329.63, 369.99, 392.00, 329.63, 293.66, 261.63])
    note_idx = (t / 0.18).astype(int) % len(scale_hz)
    vib = 2.0 ** (0.45 * np.sin(2 * np.pi * 5.8 * t) / 12.0)
    phase = 2 * np.pi * np.cumsum(scale_hz[note_idx] * vib) / sr
    # Attack envelope on each note so fast phrasing has high onset flux too.
    note_pos = (t % 0.18) / 0.18
    env = np.clip(note_pos / 0.08, 0.0, 1.0) * np.exp(-1.2 * note_pos)
    dist_lead = np.tanh(5.0 * env * np.sin(phase))
    mid_l = sosfilt(butter(2, [950.0, 2900.0], btype="band", fs=sr, output="sos"), dist_lead)
    lead = mid_l.astype(np.float32)

    rhythm *= 0.25 / float(np.sqrt(np.mean(rhythm**2)))
    lead *= 0.25 / float(np.sqrt(np.mean(lead**2)))

    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, rhythm, lead, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "spatial"
    lead_out, _ = sf.read(str(extra["lead_guitar"]))
    rms_l = float(np.sqrt(np.mean(lead_out[:, 0] ** 2)))
    rms_r = float(np.sqrt(np.mean(lead_out[:, 1] ** 2)))
    assert rms_r > 3.0 * rms_l, f"Lead/Rhythm swapped! lead_out L={rms_l:.4f}, R={rms_r:.4f}"


def test_center_mask_rejects_mono_summed_rhythm_low_end_bleed(tmp_path: Path):
    """Mix engineers often high-pass the Side channel below ~200 Hz ('mono-maker'),
    making wide rhythm low-end coherent (L==R) while its upper harmonics (>250 Hz)
    stay wide. _center_mask must keep that mono-summed rhythm low-end out of Lead,
    while still keeping a true low centered guitar note whose harmonics are centered.
    """
    from scipy.signal import butter, sosfilt

    sr = 22050
    t = np.arange(int(sr * 3.0)) / sr
    # Wide double-tracked rhythm chord at 110 Hz fundamental + harmonics 220..660 Hz.
    rng = np.random.default_rng(11)
    jl = 0.012 * np.cumsum(rng.standard_normal(len(t))) / np.sqrt(sr)
    jr = 0.012 * np.cumsum(rng.standard_normal(len(t))) / np.sqrt(sr)
    take_l = 0.35 * np.sin(2 * np.pi * 110.0 * (t + jl)) + sum(
        0.22 * np.sin(2 * np.pi * (110.0 * k) * (t + jl)) for k in (2, 3, 4, 5)
    )
    take_r = 0.35 * np.sin(2 * np.pi * 110.0 * (t + jr)) - sum(
        0.22 * np.sin(2 * np.pi * (110.0 * k) * (t + jr)) for k in (2, 3, 4, 5)
    )
    # Studio M/S mono-maker: high-pass Side channel at 200 Hz so 110 Hz is mono in L & R.
    mid = 0.5 * (take_l + take_r)
    side = sosfilt(butter(4, 200.0, btype="high", fs=sr, output="sos"), 0.5 * (take_l - take_r))
    rhythm_l = mid + side
    rhythm_r = mid - side

    # Centered lead playing G5 (784 Hz + 1568 Hz) — unrelated to 110 Hz harmonic grid.
    lead = 0.35 * (np.sin(2 * np.pi * 784.0 * t) + 0.5 * np.sin(2 * np.pi * 1568.0 * t))

    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, rhythm_l + lead, rhythm_r + lead, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "midside"
    lead_out, _ = sf.read(str(extra["lead_guitar"]))
    rhythm_out, _ = sf.read(str(extra["rhythm_guitar"]))
    lp = butter(4, 180.0, btype="low", fs=sr, output="sos")
    lead_low_rms = float(np.sqrt(np.mean(sosfilt(lp, lead_out.mean(axis=1)) ** 2)))
    rhythm_low_rms = float(np.sqrt(np.mean(sosfilt(lp, rhythm_out.mean(axis=1)) ** 2)))
    assert lead_low_rms < 0.25 * rhythm_low_rms, (
        f"Mono-maker 110 Hz rhythm chug leaked into Lead! lead_low={lead_low_rms:.4f}, rhythm_low={rhythm_low_rms:.4f}"
    )

    # Counter-check: when a true centered guitar note plays 110 Hz WITH centered harmonics
    # (330/440 Hz) over a wide non-overlapping chord (e.g. 523/659 Hz), its 110 Hz stays centered.
    low_lead = 0.30 * (
        np.sin(2 * np.pi * 110.0 * t)
        + 0.7 * np.sin(2 * np.pi * 330.0 * t)
        + 0.5 * np.sin(2 * np.pi * 440.0 * t)
    )
    wide_high_l = 0.28 * (np.sin(2 * np.pi * 523.25 * (t + jl)) + np.sin(2 * np.pi * 659.25 * (t + jl)))
    wide_high_r = -0.28 * (np.sin(2 * np.pi * 523.25 * (t + jr)) + np.sin(2 * np.pi * 659.25 * (t + jr)))
    guitar2 = tmp_path / "guitar2.wav"
    _write_stereo(guitar2, low_lead + wide_high_l, low_lead + wide_high_r, sr)
    pair2 = build_midside_pair(guitar2)
    assert pair2 is not None
    a2, b2 = pair2.full_stereo()
    a2_low = float(np.sqrt(np.mean(sosfilt(lp, a2.mean(axis=1)) ** 2)))
    b2_low = float(np.sqrt(np.mean(sosfilt(lp, b2.mean(axis=1)) ** 2)))
    assert a2_low > 3.0 * b2_low


def test_spatial_role_switching_routes_trading_guitars_by_section(tmp_path: Path):
    """J-Rock / twin-guitar arrangement: Right plays the solo in 0..8 s while Left
    plays chords; in 8..16 s they trade roles (Left solos, Right plays chords).
    Lead stem must follow the solo across both sections while Lead + Rhythm == Guitar.
    """
    sr = 22050
    t_half = np.arange(sr * 8) / sr
    chords = 0.20 * (
        np.sin(2 * np.pi * 130.81 * t_half)
        + np.sin(2 * np.pi * 164.81 * t_half)
        + np.sin(2 * np.pi * 196.00 * t_half)
        + np.sin(2 * np.pi * 246.94 * t_half)
    )
    f_solo = np.where((t_half % 1.0) < 0.5, 659.25, 783.99) * (
        2.0 ** (0.35 * np.sin(2 * np.pi * 5.8 * t_half) / 12.0)
    )
    ph = 2 * np.pi * np.cumsum(f_solo) / sr
    solo = 0.34 * (np.sin(ph) + 0.4 * np.sin(2 * ph))

    left = np.concatenate([chords, solo]).astype(np.float32)
    right = np.concatenate([solo, chords]).astype(np.float32)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)

    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="confident",
    )
    assert diag.outcome == "lead_rhythm", f"refused role-switching pair: {diag.reason}"
    assert diag.features.get("section_role_swaps", 0) >= 1
    lead_out, _ = sf.read(str(extra["lead_guitar"]))
    rhythm_out, _ = sf.read(str(extra["rhythm_guitar"]))
    src, _ = sf.read(str(guitar))
    assert np.max(np.abs(lead_out + rhythm_out - src)) < 2e-3

    s1 = slice(int(1.0 * sr), int(7.0 * sr))
    s2 = slice(int(9.0 * sr), int(15.0 * sr))
    # Section 1: Right (ch 1) was soloing; Section 2: Left (ch 0) was soloing.
    assert np.sqrt(np.mean(lead_out[s1, 1] ** 2)) > 3.0 * np.sqrt(np.mean(lead_out[s1, 0] ** 2))
    assert np.sqrt(np.mean(lead_out[s2, 0] ** 2)) > 3.0 * np.sqrt(np.mean(lead_out[s2, 1] ** 2))


def test_bass_and_drums_context_breaks_same_register_role_tie(tmp_path: Path):
    """When two panned guitars occupy the same register, the one locked to the bass
    root progression and drum pulse is Rhythm and the independent off-beat line is Lead.
    """
    sr = 22050
    dur = 6.0
    t = np.arange(int(sr * dur)) / sr

    # 3-bar root progression: A (110 Hz) -> F (87.31 Hz) -> G (98.0 Hz).
    roots_bass = np.where(t < 2.0, 110.0, np.where(t < 4.0, 87.31, 98.00))
    bass_ph = 2 * np.pi * np.cumsum(roots_bass) / sr
    bass = (0.4 * np.sin(bass_ph) + 0.2 * np.sin(2 * bass_ph)).astype(np.float32)

    # Quarter/eighth drum pulse every 0.25 s.
    beat_pos = (t % 0.25) / 0.25
    pulse_env = np.exp(-9.0 * beat_pos)
    rng = np.random.default_rng(3)
    drums = (0.45 * pulse_env * rng.standard_normal(len(t))).astype(np.float32)

    # Left guitar: plays 2x root + 3x root power-dyad pulsed tightly on the 0.25 s drum grid.
    rhythm_ph = 2 * np.pi * np.cumsum(2.0 * roots_bass) / sr
    rhythm_gtr = (0.35 * pulse_env * (np.sin(rhythm_ph) + 0.8 * np.sin(1.5 * rhythm_ph))).astype(
        np.float32
    )

    # Right guitar: same ~220-330 Hz register, sustained legato tension notes (E4/B3/D4 = 329.6/246.9/293.7)
    # changing off-grid (every 0.75 s shifted by 0.13 s), independent of F/G bass roots and drum hits.
    lead_f0 = np.where(((t + 0.13) % 1.5) < 0.75, 246.94, 311.13)
    lead_ph = 2 * np.pi * np.cumsum(lead_f0) / sr
    lead_gtr = (0.24 * (np.sin(lead_ph) + 0.5 * np.sin(2 * lead_ph))).astype(np.float32)

    rhythm_gtr *= 0.22 / float(np.sqrt(np.mean(rhythm_gtr**2)))
    lead_gtr *= 0.22 / float(np.sqrt(np.mean(lead_gtr**2)))

    guitar = tmp_path / "guitar.wav"
    bass_wav = tmp_path / "bass.wav"
    drums_wav = tmp_path / "drums.wav"
    _write_stereo(guitar, rhythm_gtr, lead_gtr, sr)
    _write_stereo(bass_wav, bass, bass, sr)
    _write_stereo(drums_wav, drums, drums, sr)

    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        bass_path=bass_wav,
        drums_path=drums_wav,
    )
    assert diag.outcome == "lead_rhythm"
    lead_out, _ = sf.read(str(extra["lead_guitar"]))
    rms_l = float(np.sqrt(np.mean(lead_out[:, 0] ** 2)))
    rms_r = float(np.sqrt(np.mean(lead_out[:, 1] ** 2)))
    assert rms_r > 3.0 * rms_l, f"Expected Right (independent melody) as Lead, got L={rms_l:.4f} R={rms_r:.4f}"


def test_split_mixer_guitar_passes_bass_and_drums_stems(tmp_path: Path, monkeypatch):
    """Post-hoc desktop 'Split guitar' must forward vocals, bass, and drums stems."""
    import json

    import audio_to_tab.lead_rhythm as lr_mod
    from ui.guitar_fixup import split_mixer_guitar_lead_rhythm

    sr = 8000
    tone = (0.2 * np.sin(2 * np.pi * 220 * (np.arange(sr) / sr))).astype(np.float32)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    paths = {}
    for name in ("guitar", "vocals", "bass", "drums"):
        p = run_dir / f"{name}.wav"
        _write_stereo(p, tone, tone, sr)
        paths[name] = p
    (run_dir / "meta.json").write_text(
        json.dumps({"page": "isolate", "title": "t", "artifacts": {"guitar": str(paths["guitar"])}}),
        encoding="utf-8",
    )

    captured: dict[str, object] = {}

    def fake_split(guitar_path, output_dir, **kwargs):
        captured.update(kwargs)
        diag = LeadRhythmDiagnostics(outcome="ambiguous", reason="test", reason_code="one_part")
        return {"guitar_split_diagnostics": diag.write_json(Path(output_dir) / "guitar_split_diagnostics.json")}, diag

    monkeypatch.setattr(lr_mod, "split_lead_rhythm_guitar", fake_split)
    res = split_mixer_guitar_lead_rhythm(stem_paths=paths, run_dir=run_dir)
    assert res.ok
    assert captured.get("vocals_path") == paths["vocals"]
    assert captured.get("bass_path") == paths["bass"]
    assert captured.get("drums_path") == paths["drums"]


def _midi_hz(midi: float) -> float:
    return 440.0 * 2.0 ** ((midi - 69.0) / 12.0)


def _moving_melody_events(dur: float = 6.0, n_upper: int = 24) -> list[tuple]:
    """≥20 upper notes that change pitch, over a sustained low chord."""
    pitches = (76, 79, 81, 84)
    step = dur / n_upper
    events = [
        (i * step, (i + 1) * step, pitches[i % 4], 0.8, None) for i in range(n_upper)
    ]
    events.extend(
        [
            (0.0, dur, 45, 0.7, None),
            (0.0, dur, 52, 0.6, None),
            (0.0, dur, 57, 0.55, None),
        ]
    )
    return events


def _write_mono_chord_plus_melody(
    path: Path,
    *,
    sr: int = 22050,
    dur: float = 6.0,
    melody_amp: float = 0.35,
    chord_amp: float = 0.12,
    n_upper: int = 24,
) -> None:
    t = np.arange(int(sr * dur)) / sr
    chord = chord_amp * (
        np.sin(2 * np.pi * _midi_hz(45) * t)
        + np.sin(2 * np.pi * _midi_hz(52) * t)
        + np.sin(2 * np.pi * _midi_hz(57) * t)
    )
    melody = np.zeros_like(t)
    step = dur / n_upper
    pitches = (76, 79, 81, 84)
    for i in range(n_upper):
        sl = (t >= i * step) & (t < (i + 1) * step)
        melody[sl] = melody_amp * np.sin(2 * np.pi * _midi_hz(pitches[i % 4]) * t[sl])
    mono = (chord + melody).astype(np.float32)
    _write_stereo(path, mono, mono, sr)


def test_melody_split_puts_the_moving_high_line_on_lead(tmp_path: Path):
    """A near-mono stem has no stereo to split. Notes from the transcription
    must put the moving high line on Lead and the low chord on Rhythm.
    Exercises split_lead_rhythm_guitar.
    """
    sr = 22050
    dur = 6.0
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr, dur=dur)
    events = _moving_melody_events(dur)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(events, None, None),
    )
    assert diag.method == "melody"
    assert diag.reason_code == "split"
    assert "notes" in diag.user_message
    lead, _ = sf.read(str(extra["lead_guitar"]))
    rhythm, _ = sf.read(str(extra["rhythm_guitar"]))
    src, _ = sf.read(str(guitar))
    assert np.max(np.abs(lead + rhythm - src)) < 0.02
    lead_m = lead.mean(axis=1)
    rhythm_m = rhythm.mean(axis=1)
    assert _band_share(lead_m, sr, 500.0, 2000.0) > _band_share(rhythm_m, sr, 500.0, 2000.0)
    assert _band_share(rhythm_m, sr, 80.0, 280.0) > _band_share(lead_m, sr, 80.0, 280.0)


def test_melody_refuses_a_stationary_two_tone(tmp_path: Path):
    """One steady high note plus one steady low note is not a moving lead.
    Exercises split_lead_rhythm_guitar.
    """
    sr = 22050
    t = np.arange(int(sr * 4)) / sr
    mono = (0.3 * np.sin(2 * np.pi * 150 * t) + 0.3 * np.sin(2 * np.pi * 1500 * t)).astype(
        np.float32
    )
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, mono, mono, sr)
    events = [(0.0, 4.0, 50, 0.8, None), (0.0, 4.0, 86, 0.8, None)]
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(events, None, None),
    )
    assert "lead_guitar" not in extra
    assert diag.method != "melody"
    assert diag.features["melody"]["refused"] == "too_few_upper_notes"


def test_melody_refuses_when_the_high_line_holds_under_3_percent(tmp_path: Path):
    """A transcribed high line that is almost silent stays one Guitar.
    Exercises split_lead_rhythm_guitar.
    """
    sr = 22050
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr, melody_amp=0.01, chord_amp=0.45)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_moving_melody_events(), None, None),
    )
    assert "lead_guitar" not in extra
    assert diag.method != "melody"
    assert diag.features["melody"]["refused"] == "lead_energy_share"


def test_melody_does_not_replace_a_wide_spatial_split(tmp_path: Path):
    """A left/right split that already passed is kept. Exercises split_lead_rhythm_guitar."""
    sr = 22050
    t = np.arange(int(sr * 2)) / sr
    left = np.sin(2 * np.pi * 880 * t).astype(np.float32)
    right = (0.6 * np.sin(2 * np.pi * 180 * t)).astype(np.float32)
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_moving_melody_events(dur=2.0), None, None),
    )
    assert diag.method == "spatial"
    assert diag.outcome == "lead_rhythm"
    assert "lead_guitar" in extra


def test_melody_refuses_when_the_vocal_is_inside_the_guitar(tmp_path: Path):
    """A singer who is loud in the guitar stem must not be carved out as Lead."""
    sr = 22050
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr)
    vocal = tmp_path / "vocals.wav"
    audio, file_sr = sf.read(str(guitar), always_2d=True)
    sf.write(str(vocal), audio, file_sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        vocals_path=vocal,
        melody_transcript=(_moving_melody_events(), None, None),
    )
    assert "lead_guitar" not in extra
    assert diag.reason_code == "vocal_overlap"
    assert diag.features["melody"]["refused"] == "vocal_overlap"
    assert "vocal" in diag.user_message.lower()
    assert "one Guitar track" in diag.user_message


def _same_range_events(dur: float = 6.0, n: int = 24) -> list[tuple]:
    """Two moving lines a few semitones apart, both on for the whole clip."""
    high = (60, 63, 61, 64)
    low = (54, 56, 55, 57)
    step = dur / n
    events: list[tuple] = []
    for i in range(n):
        start, end = i * step, (i + 1) * step
        events.append((start, end, high[i % 4], 0.8, None))
        events.append((start, end, low[i % 4], 0.7, None))
    return events


def test_melody_refuses_two_moving_lines_in_the_same_range(tmp_path: Path):
    """Centered parts a few semitones apart stay one Guitar. Exercises split_lead_rhythm_guitar."""
    sr = 22050
    dur = 6.0
    t = np.arange(int(sr * dur)) / sr
    high = (60, 63, 61, 64)
    low = (54, 56, 55, 57)
    step = dur / 24
    tone = np.zeros_like(t)
    for i in range(24):
        sl = (t >= i * step) & (t < (i + 1) * step)
        tone[sl] = 0.3 * np.sin(2 * np.pi * _midi_hz(high[i % 4]) * t[sl])
        tone[sl] += 0.3 * np.sin(2 * np.pi * _midi_hz(low[i % 4]) * t[sl])
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, tone.astype(np.float32), tone.astype(np.float32), sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_same_range_events(dur), None, None),
    )
    assert "lead_guitar" not in extra
    assert diag.reason_code == "same_register"
    assert diag.features["melody"]["refused"] == "same_register"
    assert "same range" in diag.user_message
    assert "one Guitar track" in diag.user_message


def _band_share(mono: np.ndarray, sr: int, lo_hz: float, hi_hz: float) -> float:
    x = np.asarray(mono, dtype=np.float64).reshape(-1)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freqs = np.fft.rfftfreq(len(x), 1.0 / sr)
    band = (freqs >= lo_hz) & (freqs < hi_hz)
    return float(np.sum(spec[band]) / (np.sum(spec) + 1e-18))


def _unshared_moving_melody_events(dur: float = 6.0, n_upper: int = 24) -> list[tuple]:
    """Moving upper line whose onsets sit more than 35 ms after the chord."""
    pitches = (76, 79, 81, 84)
    start0 = 0.05
    step = (dur - start0) / n_upper
    events = [
        (start0 + i * step, start0 + (i + 1) * step, pitches[i % 4], 0.8, None)
        for i in range(n_upper)
    ]
    events.extend(
        [
            (0.0, dur, 45, 0.7, None),
            (0.0, dur, 52, 0.6, None),
            (0.0, dur, 57, 0.55, None),
        ]
    )
    return events


def _shared_then_unshared_melody_events(dur: float = 6.0, n_upper: int = 24) -> list[tuple]:
    """One MIDI 76 attack with the chord, then an unshared moving upper line."""
    pitches = (76, 79, 81, 84)
    events: list[tuple] = [(0.0, 0.08, 76, 0.8, None)]
    start0 = 0.08
    step = (dur - start0) / n_upper
    events.extend(
        (start0 + i * step, start0 + (i + 1) * step, pitches[i % 4], 0.8, None)
        for i in range(n_upper)
    )
    events.extend(
        [
            (0.0, dur, 45, 0.7, None),
            (0.0, dur, 52, 0.6, None),
            (0.0, dur, 57, 0.55, None),
        ]
    )
    return events


def test_shared_onset_upper_note_is_rhythm_and_unshared_line_stays(tmp_path: Path):
    """A MIDI 62+ note that starts with two or more notes below MIDI 58 is
    rhythm. The remaining unshared upper line still splits.
    """
    from audio_to_tab.lead_rhythm import _partition_melody_events

    events = _shared_then_unshared_melody_events()
    lead, rhythm = _partition_melody_events(events)
    shared = [ev for ev in rhythm if ev[2] == 76 and ev[0] == 0.0]
    later_lead = [ev for ev in lead if ev[2] >= 62 and ev[0] >= 0.08]
    assert shared, "shared-onset MIDI 76 must be assigned to rhythm"
    assert all(ev[0] != 0.0 or ev[2] != 76 for ev in lead)
    assert len(later_lead) >= 20

    sr = 22050
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(events, None, None),
    )
    assert diag.method == "melody"
    assert diag.reason_code == "split"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra


def test_unshared_moving_high_line_still_emits_note_mask(tmp_path: Path):
    """Near-mono stem whose upper onsets are not shared with two or more
    lower notes may still emit the note mask.
    """
    sr = 22050
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_unshared_moving_melody_events(), None, None),
    )
    assert diag.method == "melody"
    assert diag.reason_code == "split"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra


def test_wide_centered_plus_wide_pair_still_emits_midside(tmp_path: Path):
    """A wide, loud, centered-plus-wide pair still emits mid/side."""
    sr = 44100
    t = np.linspace(0, 2.0, sr * 2, endpoint=False)
    lead = np.sin(2 * np.pi * 880 * t)
    rhythm = 0.6 * np.sin(2 * np.pi * 180 * t)
    left = 0.7 * lead + rhythm
    right = 0.7 * lead - rhythm
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, left, right, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_moving_melody_events(dur=2.0), None, None),
    )
    assert diag.method == "midside"
    assert diag.outcome == "lead_rhythm"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra


def test_same_register_centered_overlap_stays_one_guitar(tmp_path: Path):
    """Same-register centered overlap stays one Guitar."""
    sr = 22050
    dur = 6.0
    t = np.arange(int(sr * dur)) / sr
    high = (60, 63, 61, 64)
    low = (54, 56, 55, 57)
    step = dur / 24
    tone = np.zeros_like(t)
    for i in range(24):
        sl = (t >= i * step) & (t < (i + 1) * step)
        tone[sl] = 0.3 * np.sin(2 * np.pi * _midi_hz(high[i % 4]) * t[sl])
        tone[sl] += 0.3 * np.sin(2 * np.pi * _midi_hz(low[i % 4]) * t[sl])
    guitar = tmp_path / "guitar.wav"
    _write_stereo(guitar, tone.astype(np.float32), tone.astype(np.float32), sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_same_range_events(dur), None, None),
    )
    assert "lead_guitar" not in extra
    assert diag.reason_code == "same_register"


def test_vocal_overlap_at_or_above_0_45_stays_one_guitar(tmp_path: Path):
    """Vocal overlap at or above 0.45 stays one Guitar."""
    sr = 22050
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr)
    vocal = tmp_path / "vocals.wav"
    audio, file_sr = sf.read(str(guitar), always_2d=True)
    sf.write(str(vocal), audio, file_sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        vocals_path=vocal,
        melody_transcript=(_moving_melody_events(), None, None),
    )
    assert "lead_guitar" not in extra
    assert diag.reason_code == "vocal_overlap"
    assert diag.features["melody"]["vocal_overlap"] >= 0.45


def test_no_bend_upper_line_still_splits(tmp_path: Path):
    """A no-bend upper line still splits. Bend depth is diagnostic only."""
    sr = 22050
    guitar = tmp_path / "guitar.wav"
    _write_mono_chord_plus_melody(guitar, sr=sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(_unshared_moving_melody_events(), None, None),
    )
    assert diag.method == "melody"
    assert "lead_guitar" in extra
    assert "bend_median_diff" in diag.features["melody"]
    assert diag.features["melody"]["refused"] is None


def test_nine_percent_whole_song_share_does_not_refuse_note_mask(tmp_path: Path):
    """A 9% whole-song share does not refuse the note mask."""
    from audio_to_tab.lead_rhythm import _lead_active_share, _part_energy_share

    sr = 22050
    dur = 8.0
    burst = 2.15
    guitar = tmp_path / "guitar.wav"
    t = np.arange(int(sr * dur)) / sr
    chord = 0.12 * (
        np.sin(2 * np.pi * _midi_hz(45) * t)
        + np.sin(2 * np.pi * _midi_hz(52) * t)
        + np.sin(2 * np.pi * _midi_hz(57) * t)
    )
    melody = np.zeros_like(t)
    n_upper = 24
    start0 = 0.05
    step = burst / n_upper
    pitches = (76, 79, 81, 84)
    events: list[tuple] = []
    for i in range(n_upper):
        start = start0 + i * step
        end = start + step
        sl = (t >= start) & (t < end)
        melody[sl] = 0.35 * np.sin(2 * np.pi * _midi_hz(pitches[i % 4]) * t[sl])
        events.append((start, end, pitches[i % 4], 0.8, None))
    events.extend(
        [
            (0.0, dur, 45, 0.7, None),
            (0.0, dur, 52, 0.6, None),
            (0.0, dur, 57, 0.55, None),
        ]
    )
    mono = (chord + melody).astype(np.float32)
    _write_stereo(guitar, mono, mono, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
        emit_mode="prefer_split",
        melody_transcript=(events, None, None),
    )
    assert diag.method == "melody"
    assert "lead_guitar" in extra
    lead, _ = sf.read(str(extra["lead_guitar"]))
    src, _ = sf.read(str(guitar))
    whole = _part_energy_share(lead, src)
    active = _lead_active_share(
        lead,
        src,
        sr,
        [(ev[0], ev[1], ev[2], ev[3]) for ev in events if ev[2] >= 62],
    )
    assert 0.05 <= whole <= 0.13
    assert active >= 0.15
    assert diag.features["melody"]["lead_energy_share"] == pytest.approx(whole, abs=0.02)


def test_locked_lead_rhythm_constants_unchanged():
    """Default allow_repetition_emit stays false, and the six locked constants stay put."""
    import inspect

    from audio_to_tab.lead_rhythm import (
        LEVEL_BALANCE_MAX_DB,
        MELODY_MIN_ACTIVE_SHARE,
        MELODY_SAME_REGISTER_SEMITONES,
        MELODY_VOCAL_OVERLAP_MAX,
        SIMULTANEOUS_MIN_ENERGY_SHARE,
        _render_melody_pair,
    )

    assert LeadRhythmThresholds().allow_repetition_emit is False
    assert MELODY_MIN_ACTIVE_SHARE == 0.15
    assert MELODY_VOCAL_OVERLAP_MAX == 0.45
    assert MELODY_SAME_REGISTER_SEMITONES == 4
    assert inspect.signature(_render_melody_pair).parameters["lead_rolloff"].default == 0.90
    assert LEVEL_BALANCE_MAX_DB == 12
    assert SIMULTANEOUS_MIN_ENERGY_SHARE == 0.08


def test_user_message_omits_temporal_sections_for_non_temporal_or_unconfident():
    from audio_to_tab.lead_rhythm import lead_section_summary, user_message_for

    features = {
        "temporal": {
            "confident": False,
            "segments": [{"start": 194, "end": 198, "role": "lead"}],
        }
    }
    assert lead_section_summary(features) == ""
    for method in ("midside", "spatial", "melody"):
        msg = user_message_for("split", method=method, features=features)
        assert "Lead found at" not in msg
        assert "3:14" not in msg

    confident_features = {
        "temporal": {
            "confident": True,
            "segments": [{"start": 72, "end": 100, "role": "lead"}],
        }
    }
    assert lead_section_summary(confident_features) == "1:12–1:40"
    t_msg = user_message_for("split", method="temporal", features=confident_features)
    assert "Lead found at 1:12–1:40." in t_msg


def test_balanced_spatial_beats_leftover_midside_candidate(tmp_path: Path):
    from audio_to_tab.lead_rhythm import (
        LeadRhythmThresholds,
        _CandidatePair,
        _pick_best_candidate,
        score_candidate_pair,
        split_lead_rhythm_guitar,
    )

    sr = 22050
    dur = 8.0
    t = np.arange(int(sr * dur), dtype=np.float32) / sr
    # Scale invariance: making one stream much quieter must not inflate separability.
    stream_a = (0.3 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
    stream_b = (0.3 * np.sin(2 * np.pi * 660.0 * t)).astype(np.float32)
    sep_equal = score_candidate_pair(stream_a, stream_b, sr)
    sep_scaled = score_candidate_pair(stream_a, stream_b * 0.1, sr)
    assert sep_scaled == pytest.approx(sep_equal, abs=0.02)

    # _pick_best_candidate prefers balanced spatial over imbalanced leftover midside.
    thr = LeadRhythmThresholds()
    balanced_spatial = _CandidatePair(
        method="spatial",
        a=stream_a,
        b=stream_b,
        sr=sr,
        separability=0.58,
        correlation=0.10,
    )
    leftover_midside = _CandidatePair(
        method="midside",
        a=stream_a,
        b=stream_b * 0.1,  # <1% energy share
        sr=sr,
        separability=0.77,
    )
    chosen = _pick_best_candidate([leftover_midside, balanced_spatial], thr)
    assert chosen.method == "spatial"

    # End-to-end stereo L/R split is not stolen by a leftover midside stream.
    # Left plays an active E5 line, Right plays a sustained D3 line (62/38 mix:
    # midside produces a ~5.4% side residual, while ADRess spatial separates cleanly).
    guitar = tmp_path / "guitar.wav"
    lead_sig = (0.30 * np.sin(2 * np.pi * 659.25 * t)).astype(np.float32)
    rhythm_sig = (0.30 * np.sin(2 * np.pi * 146.83 * t)).astype(np.float32)
    left = 0.62 * lead_sig + 0.38 * rhythm_sig
    right = 0.38 * lead_sig + 0.62 * rhythm_sig
    _write_stereo(guitar, left, right, sr)
    extra, diag = split_lead_rhythm_guitar(
        guitar,
        tmp_path / "out",
        use_basic_pitch=False,
        thresholds=LeadRhythmThresholds(temporal_enabled=False),
    )
    assert diag.outcome == "lead_rhythm"
    assert diag.method == "spatial"
    assert "lead_guitar" in extra and "rhythm_guitar" in extra


def test_temporal_lead_scores_unmeasured_register_does_not_trigger_low_reg():
    from audio_to_tab.lead_rhythm import _temporal_lead_scores

    n = 12
    voiced = np.linspace(0.2, 0.9, n, dtype=np.float32)
    conc = np.full(n, 0.3, dtype=np.float32)
    movement = np.full(n, 0.1, dtype=np.float32)
    level_db = np.full(n, -20.0, dtype=np.float32)
    # Simulate nanmedian(register) = 50.0 (inside C3-E3) imputed onto 11 NaN windows.
    reg = np.full(n, 50.0, dtype=np.float32)
    has_reg = np.zeros(n, dtype=bool)
    has_reg[0] = True

    score, gate, _ = _temporal_lead_scores(
        voiced, conc, reg, movement, level_db, None, has_reg=has_reg
    )
    assert not bool(gate[0])
    assert bool(np.all(gate[1:]))
    # If all unmeasured windows had a different register imputed, score on them matches (reg_z == 0).
    score2, gate2, _ = _temporal_lead_scores(
        voiced, conc, np.array([50.0] + [72.0] * (n - 1), dtype=np.float32), movement, level_db, None, has_reg=has_reg
    )
    assert np.allclose(gate2, gate)
    assert np.allclose(score2[1:], score[1:])


def test_playing_rms_ignores_single_50ms_spike_in_quiet_residual():
    from audio_to_tab.lead_rhythm import LEVEL_BALANCE_MAX_DB, playing_level_gap_db

    sr = 22050
    dur = 10.0
    t = np.arange(int(sr * dur), dtype=np.float32) / sr
    main = 0.40 * np.sin(2 * np.pi * 330.0 * t)
    residual = 0.02 * np.sin(2 * np.pi * 330.0 * t)
    spike_end = int(0.05 * sr)
    residual[:spike_end] = 0.50 * np.sin(2 * np.pi * 440.0 * t[:spike_end])

    gap_residual = playing_level_gap_db(main, residual, sr)
    assert gap_residual > LEVEL_BALANCE_MAX_DB

    # A genuine 1 s solo at normal playing level in an 8 s track keeps a small gap.
    dur_solo = 8.0
    ts = np.arange(int(sr * dur_solo), dtype=np.float32) / sr
    rhythm = 0.40 * np.sin(2 * np.pi * 220.0 * ts)
    solo = np.zeros_like(ts)
    s0, s1 = int(3.0 * sr), int(4.0 * sr)
    solo[s0:s1] = 0.40 * np.sin(2 * np.pi * 587.33 * ts[s0:s1])
    assert playing_level_gap_db(solo, rhythm, sr) < 1.0






