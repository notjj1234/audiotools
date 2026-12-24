"""Tests for the opt-in stem/lead-rhythm debug telemetry bundle (`DEBUG_STEM_TELEMETRY=1`)."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pretty_midi
import pytest
import soundfile as sf

from audio_to_tab.debug_telemetry import (
    BUNDLE_FILENAME,
    collect_all_run_artifacts,
    collect_readonly_lead_rhythm_trace,
    compute_full_split_autopsy,
    compute_quick_split_autopsy,
    compute_stem_metrics,
    export_general_debug_pack,
    export_run_debug_bundle,
    integrated_lufs,
    is_stem_telemetry_enabled,
    parse_timestamp_sec,
    redact_text,
    validate_debug_telemetry_bundle,
    write_debug_telemetry_bundle,
)
from audio_to_tab.isolate import IsolateConfig, separate_stems
from audio_to_tab.lead_rhythm import split_lead_rhythm_guitar
from audio_to_tab.phase3 import stem_names_from_artifacts


def _write_stereo(path: Path, left: np.ndarray, right: np.ndarray, sr: int = 22050) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.column_stack([left, right]).astype(np.float32), sr, subtype="PCM_16")
    return path


def test_flag_disabled_produces_no_bundle_or_artifacts(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("DEBUG_STEM_TELEMETRY", raising=False)
    assert is_stem_telemetry_enabled() is False

    sr = 22050
    t = np.arange(sr * 2, dtype=np.float32) / sr
    src = _write_stereo(tmp_path / "mix.wav", 0.2 * np.sin(2 * np.pi * 220 * t), 0.2 * np.sin(2 * np.pi * 220 * t), sr)
    out = tmp_path / "out"

    def fake_demucs(_audio, demucs_out, _cfg, **_kwargs):
        stem_dir = Path(demucs_out) / "htdemucs_6s" / "mix"
        stem_dir.mkdir(parents=True, exist_ok=True)
        for name in ("vocals", "drums", "bass", "guitar", "piano", "other"):
            _write_stereo(stem_dir / f"{name}.wav", 0.1 * np.sin(2 * np.pi * 220 * t), 0.1 * np.sin(2 * np.pi * 220 * t), sr)

    with (
        patch("audio_to_tab.isolate.is_demucs_available", return_value=True),
        patch("audio_to_tab.isolate._run_demucs_model", side_effect=fake_demucs),
    ):
        artifacts = separate_stems(src, out, config=IsolateConfig(lead_rhythm=True, emit_metronome=False))

    assert "debug_telemetry_bundle" not in artifacts
    assert not (out / BUNDLE_FILENAME).exists()


def test_lufs_and_stem_metrics_sanity(tmp_path: Path):
    sr = 48000
    t = np.arange(sr * 2, dtype=np.float64) / sr
    # -20 dBFS RMS sine (amplitude = 10^(-20/20) * sqrt(2))
    amp = 0.1 * np.sqrt(2.0)
    sine = (amp * np.sin(2 * np.pi * 1000.0 * t)).astype(np.float32)
    lufs_mono = integrated_lufs(sine, sr)
    assert lufs_mono is not None
    assert -21.0 <= lufs_mono <= -19.0

    # BS.1770-4 sums L and R mean-square channel energies (+3.01 dB for identical L/R)
    lufs_stereo = integrated_lufs(np.column_stack([sine, sine]), sr)
    assert lufs_stereo is not None
    assert -18.0 <= lufs_stereo <= -16.0

    wav = _write_stereo(tmp_path / "sine.wav", sine, sine, sr)
    metrics, _, _ = compute_stem_metrics(wav)
    assert 2.5 <= metrics["crest_factor_db"] <= 3.6
    assert metrics["stereo"]["corr_lr"] == pytest.approx(1.0, abs=1e-3)
    assert metrics["is_silent"] is False

    rng = np.random.default_rng(7)
    u1 = rng.normal(0.0, 0.05, sr * 2).astype(np.float32)
    u2 = rng.normal(0.0, 0.05, sr * 2).astype(np.float32)
    uncorr_wav = _write_stereo(tmp_path / "uncorr.wav", u1, u2, sr)
    um, _, _ = compute_stem_metrics(uncorr_wav)
    assert abs(um["stereo"]["corr_lr"]) < 0.05

    zeros = np.zeros(sr * 2, dtype=np.float32)
    sil_wav = _write_stereo(tmp_path / "sil.wav", zeros, zeros, sr)
    sm, _, _ = compute_stem_metrics(sil_wav)
    assert sm["is_silent"] is True
    assert sm["integrated_lufs"] is None


def test_redaction_strips_home_paths_and_tokens():
    sample = (
        "Failed reading /Users/alice/Music/secret_song.wav and "
        r"C:\Users\bob\Desktop\demo.wav; "
        "GET https://example.com/v1/a?token=supersecret123&uid=u1 "
        "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abc.def"
    )
    cleaned = redact_text(sample)
    assert "/Users/alice" not in cleaned
    assert r"C:\Users\bob" not in cleaned
    assert "supersecret123" not in cleaned
    assert "eyJhbGciOiJIUzI1NiJ9" not in cleaned
    assert "secret_song.wav" in cleaned
    assert "demo.wav" in cleaned


def test_lead_rhythm_trace_captures_candidates_rejections_and_temporal_timeline(tmp_path: Path):
    sr = 22050
    t = np.arange(sr * 4, dtype=np.float32) / sr
    # Duplicated mono signal -> spatial & midside should record exact rejections.
    mono = (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    guitar_mono = _write_stereo(tmp_path / "mono_guitar.wav", mono, mono, sr)

    trace_mono: dict = {}
    _extra, diag = split_lead_rhythm_guitar(
        guitar_mono,
        tmp_path / "out_mono",
        use_basic_pitch=False,
        emit_mode="confident",
        telemetry_out=trace_mono,
    )
    assert diag.outcome == "ambiguous"
    assert trace_mono["final_decision"]["outcome"] == "ambiguous"
    cands = {c["method"]: c for c in trace_mono["simultaneous_candidates"]}
    assert "spatial" in cands and cands["spatial"]["status"] == "rejected"
    assert cands["spatial"]["rejection_reason"] == "corr_above_relaxed_max"
    assert "midside" in cands and cands["midside"]["status"] == "rejected"
    assert cands["midside"]["rejection_reason"] == "side_ratio_below_min"

    # 14 s hard-panned distinct dual guitar -> spatial succeeds AND temporal window_timeline populates.
    t14 = np.arange(sr * 14, dtype=np.float32) / sr
    lead_sig = (0.25 * np.sin(2 * np.pi * 660.0 * t14)).astype(np.float32)
    rhy_sig = (
        0.15 * np.sin(2 * np.pi * 110.0 * t14)
        + 0.12 * np.sin(2 * np.pi * 165.0 * t14)
        + 0.10 * np.sin(2 * np.pi * 220.0 * t14)
    ).astype(np.float32)
    guitar_hp = _write_stereo(tmp_path / "hp_guitar.wav", lead_sig, rhy_sig, sr)
    trace_hp: dict = {}
    extra_hp, diag_hp = split_lead_rhythm_guitar(
        guitar_hp,
        tmp_path / "out_hp",
        use_basic_pitch=False,
        emit_mode="prefer_split",
        telemetry_out=trace_hp,
    )
    assert diag_hp.outcome == "lead_rhythm"
    assert "lead_guitar" in extra_hp
    assert trace_hp["role_classification"]["attempted"] is True
    assert trace_hp["role_classification"]["feature_source"] == "audio_stats_disabled"
    assert trace_hp["temporal_trace"] is not None
    assert trace_hp["temporal_trace"]["too_short"] is False
    assert len(trace_hp["temporal_trace"]["window_timeline"]) > 0


def test_basic_pitch_midi_telemetry_capture_and_fallback(tmp_path: Path):
    sr = 22050
    t = np.arange(sr * 3, dtype=np.float32) / sr
    left = (0.25 * np.sin(2 * np.pi * 659.25 * t)).astype(np.float32)
    right = (0.2 * np.sin(2 * np.pi * 146.83 * t) + 0.15 * np.sin(2 * np.pi * 220.0 * t)).astype(np.float32)
    guitar = _write_stereo(tmp_path / "g.wav", left, right, sr)

    def fake_predict(audio_path, **_kwargs):
        pm = pretty_midi.PrettyMIDI()
        inst = pretty_midi.Instrument(program=25)
        inst.notes.append(pretty_midi.Note(velocity=95, pitch=76, start=0.1, end=1.0))
        inst.notes.append(pretty_midi.Note(velocity=85, pitch=79, start=1.1, end=2.0))
        pm.instruments.append(inst)
        model_output = {
            "onset": np.array([[0.1, 0.9], [0.2, 0.4]], dtype=np.float32),
            "note": np.array([[0.15, 0.85], [0.25, 0.6]], dtype=np.float32),
        }
        note_events = [(0.1, 1.0, 76, 0.91, None), (1.1, 2.0, 79, 0.83, None)]
        return model_output, pm, note_events

    trace_ok: dict = {}
    with patch("basic_pitch.inference.predict", side_effect=fake_predict):
        split_lead_rhythm_guitar(
            guitar, tmp_path / "out_ok", use_basic_pitch=True, emit_mode="prefer_split", telemetry_out=trace_ok
        )
    rc_ok = trace_ok["role_classification"]
    assert rc_ok["feature_source"] == "basic_pitch"
    assert rc_ok["stream_a_midi"]["total_note_count"] == 2
    assert rc_ok["stream_a_midi"]["note_confidence"]["mean"] == pytest.approx(0.87, abs=1e-3)
    assert "onset" in rc_ok["stream_a_midi"]["model_output_stats"]
    assert len(rc_ok["stream_a_midi"]["sample_notes"]) == 2

    trace_fb: dict = {}
    with patch("basic_pitch.inference.predict", side_effect=RuntimeError("mocked bp failure")):
        split_lead_rhythm_guitar(
            guitar, tmp_path / "out_fb", use_basic_pitch=True, emit_mode="prefer_split", telemetry_out=trace_fb
        )
    rc_fb = trace_fb["role_classification"]
    assert rc_fb["feature_source"] == "audio_stats_fallback"
    assert "mocked bp failure" in (rc_fb["basic_pitch_error"] or "")


def test_bundle_size_cap_truncates_cleanly(tmp_path: Path):
    sr = 22050
    t = np.arange(sr * 3, dtype=np.float32) / sr
    g = _write_stereo(tmp_path / "guitar.wav", 0.2 * np.sin(2 * np.pi * 440 * t), 0.1 * np.sin(2 * np.pi * 220 * t), sr)
    b = _write_stereo(tmp_path / "bass.wav", 0.2 * np.sin(2 * np.pi * 82 * t), 0.2 * np.sin(2 * np.pi * 82 * t), sr)
    cap = 260_000
    bundle = write_debug_telemetry_bundle(
        output_dir=tmp_path / "out",
        input_audio_path=g,
        artifacts={"guitar": g, "bass": b},
        max_bytes=cap,
    )
    assert bundle.is_file()
    assert bundle.stat().st_size <= cap
    report = validate_debug_telemetry_bundle(bundle, max_bytes=cap)
    assert report["valid"] is True


def test_separate_stems_flagged_bundle_and_api_download(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("DEBUG_STEM_TELEMETRY", "1")
    monkeypatch.setenv("ATT_REQUIRE_AUTH", "false")
    monkeypatch.setenv("ATT_DATA_DIR", str(tmp_path / "api_data"))

    sr = 22050
    t = np.arange(sr * 3, dtype=np.float32) / sr
    mix_wav = _write_stereo(
        tmp_path / "user_mix.wav",
        0.25 * np.sin(2 * np.pi * 440 * t) + 0.15 * np.sin(2 * np.pi * 90 * t),
        0.20 * np.sin(2 * np.pi * 220 * t) + 0.15 * np.sin(2 * np.pi * 90 * t),
        sr,
    )
    out = tmp_path / "sep_out"

    def fake_demucs(_audio, demucs_out, _cfg, **_kwargs):
        stem_dir = Path(demucs_out) / "htdemucs_6s" / "mix"
        stem_dir.mkdir(parents=True, exist_ok=True)
        _write_stereo(stem_dir / "guitar.wav", 0.25 * np.sin(2 * np.pi * 440 * t), 0.20 * np.sin(2 * np.pi * 220 * t), sr)
        _write_stereo(stem_dir / "bass.wav", 0.15 * np.sin(2 * np.pi * 90 * t), 0.15 * np.sin(2 * np.pi * 90 * t), sr)
        _write_stereo(stem_dir / "drums.wav", 0.05 * np.sin(2 * np.pi * 150 * t), 0.05 * np.sin(2 * np.pi * 150 * t), sr)
        _write_stereo(stem_dir / "vocals.wav", 0.08 * np.sin(2 * np.pi * 330 * t), 0.08 * np.sin(2 * np.pi * 330 * t), sr)
        _write_stereo(stem_dir / "piano.wav", np.zeros_like(t), np.zeros_like(t), sr)
        _write_stereo(stem_dir / "other.wav", np.zeros_like(t), np.zeros_like(t), sr)

    with (
        patch("audio_to_tab.isolate.is_demucs_available", return_value=True),
        patch("audio_to_tab.isolate._run_demucs_model", side_effect=fake_demucs),
        patch("basic_pitch.inference.predict", side_effect=RuntimeError("skip heavy tf/onnx in unit test")),
    ):
        artifacts = separate_stems(
            mix_wav,
            out,
            config=IsolateConfig(lead_rhythm=True, lead_rhythm_mode="prefer_split", emit_metronome=False),
        )

    bundle = artifacts.get("debug_telemetry_bundle")
    assert bundle is not None and Path(bundle).is_file()
    report = validate_debug_telemetry_bundle(bundle)
    assert "visuals/stems_overview_mel.png" in report["members"]
    assert "guitar" in report["manifest"]["stem_metrics"]
    assert "input_mix" in report["manifest"]["stem_metrics"]
    assert report["manifest"]["provenance_and_leakage_audit"]["cache_and_lookup_flags"]["track_hash_lookup_used"] is False
    assert "debug_telemetry_bundle" not in stem_names_from_artifacts(list(artifacts.keys()))

    # Verify API artifact endpoint serves debug_telemetry_bundle as application/zip and stems.zip excludes it.
    from fastapi.testclient import TestClient
    import backend.jobs.runner as runner_mod
    from tests.backend_test_utils import configure_backend, login_headers

    main_mod = configure_backend(tmp_path / "api_data", monkeypatch, ATT_REQUIRE_AUTH="false")
    with TestClient(main_mod.app) as client:
        headers = login_headers(client)
        up = client.post(
            "/v1/uploads/audio",
            headers=headers,
            files={"file": ("mix.wav", mix_wav.read_bytes(), "audio/wav")},
        )
        assert up.status_code == 200
        upload_id = up.json()["upload_id"]

        def api_fake_separate(audio_path, output_dir, **_kwargs):
            out_d = Path(output_dir)
            out_d.mkdir(parents=True, exist_ok=True)
            g_p = _write_stereo(out_d / "guitar.wav", 0.2 * np.sin(2 * np.pi * 440 * t), 0.1 * np.sin(2 * np.pi * 220 * t), sr)
            b_p = write_debug_telemetry_bundle(output_dir=out_d, input_audio_path=audio_path, artifacts={"guitar": g_p})
            return {"guitar": g_p, "debug_telemetry_bundle": b_p}

        monkeypatch.setattr(runner_mod, "separate_stems", api_fake_separate)
        resp = client.post(
            "/v1/isolate/jobs",
            headers=headers,
            json={"upload_id": upload_id, "lead_rhythm": True, "lead_rhythm_mode": "prefer_split"},
        )
        assert resp.status_code == 200
        job_id = resp.json()["id"]
        job_data = client.get(f"/v1/jobs/{job_id}", headers=headers).json()
        assert "debug_telemetry_bundle" in job_data["artifacts"]

        dl = client.get(f"/v1/artifacts/{job_id}/debug_telemetry_bundle", headers=headers)
        assert dl.status_code == 200
        assert dl.headers["content-type"].startswith("application/zip")
        z_check = tmp_path / "dl.zip"
        z_check.write_bytes(dl.content)
        assert validate_debug_telemetry_bundle(z_check)["valid"] is True

        stems_zip = client.get(f"/v1/artifacts/{job_id}/zip", headers=headers)
        assert stems_zip.status_code == 200
        sz = tmp_path / "stems.zip"
        sz.write_bytes(stems_zip.content)
        with zipfile.ZipFile(sz, "r") as zf:
            assert BUNDLE_FILENAME not in zf.namelist()


def test_sidebar_debug_mode_persists_and_syncs_env(tmp_path: Path, monkeypatch):
    from ui.isolate_state import (
        DEBUG_TELEMETRY_UI_KEY,
        load_debug_telemetry_mode,
        write_debug_telemetry_mode,
    )

    monkeypatch.delenv("DEBUG_STEM_TELEMETRY", raising=False)
    state_path = tmp_path / "isolate_ui_state.json"

    session: dict = {}
    assert load_debug_telemetry_mode(session, state_path) is False
    assert session[DEBUG_TELEMETRY_UI_KEY] is False
    assert is_stem_telemetry_enabled() is False

    write_debug_telemetry_mode(state_path, True)
    assert is_stem_telemetry_enabled() is True

    reopened_session: dict = {}
    assert load_debug_telemetry_mode(reopened_session, state_path) is True
    assert reopened_session[DEBUG_TELEMETRY_UI_KEY] is True

    write_debug_telemetry_mode(state_path, False)
    assert is_stem_telemetry_enabled() is False

    app_src = (Path(__file__).resolve().parents[1] / "ui" / "app.py").read_text(encoding="utf-8")
    assert 'st.sidebar.toggle(\n    "Debug mode"' in app_src


def test_parse_timestamp_sec():
    assert parse_timestamp_sec("0:20") == pytest.approx(20.0)
    assert parse_timestamp_sec("1:05.5") == pytest.approx(65.5)
    assert parse_timestamp_sec("0:42 - 0:55 check rhythm") == pytest.approx(42.0)
    assert parse_timestamp_sec("4:50") == pytest.approx(290.0)
    assert parse_timestamp_sec("12.5") == pytest.approx(12.5)
    assert parse_timestamp_sec("") is None


def test_autopsy_detects_dominant_stem_starvation_and_spike_bypass(tmp_path: Path):
    sr = 22050
    dur = 14.0
    n = int(sr * dur)
    t = np.arange(n, dtype=np.float32) / sr
    run_dir = tmp_path / "run_starved"
    run_dir.mkdir()

    # Continuous lead across 14s, rhythm silent except a 0.35s loud burst at 10s
    # that fools _playing_rms into seeing a small level gap while 96%+ energy is in lead.
    lead_m = (0.28 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
    rhythm_m = np.zeros(n, dtype=np.float32)
    i0, i1 = int(10.0 * sr), int(10.35 * sr)
    rhythm_m[i0:i1] = (0.26 * np.sin(2 * np.pi * 220.0 * t[i0:i1])).astype(np.float32)
    guitar_m = lead_m + rhythm_m

    _write_stereo(run_dir / "guitar.wav", guitar_m, guitar_m, sr)
    _write_stereo(run_dir / "lead_guitar.wav", lead_m, lead_m, sr)
    _write_stereo(run_dir / "rhythm_guitar.wav", rhythm_m, rhythm_m, sr)
    (run_dir / "guitar_split_diagnostics.json").write_text(
        json.dumps({"outcome": "lead_rhythm", "method": "midside", "reason_code": "split"}),
        encoding="utf-8",
    )

    # Even when caller passes only mixer stems (without guitar.wav), collect_all_run_artifacts finds guitar.wav.
    arts = collect_all_run_artifacts(
        run_dir,
        extra_artifacts={
            "lead_guitar": run_dir / "lead_guitar.wav",
            "rhythm_guitar": run_dir / "rhythm_guitar.wav",
        },
    )
    assert arts["guitar"] == run_dir / "guitar.wav"

    quick = compute_quick_split_autopsy(run_dir, artifacts=arts)
    assert quick["has_guitar"] is True
    assert quick["has_split"] is True
    assert quick["lead_energy_share"] > 0.90
    assert quick["rhythm_energy_share"] < 0.10
    assert quick["duty_cycle"]["rhythm_active_pct"] < 15.0
    assert quick["energy_ratio_db"] > 10.0
    assert quick["playing_level_gap_db"] < 3.0
    codes = {f["code"] for f in quick["anomaly_flags"]}
    assert "DOMINANT_STEM_ENERGY_IMBALANCE" in codes
    assert "DUTY_CYCLE_STARVATION" in codes
    assert "PLAYING_RMS_GATE_BYPASSED_BY_BRIEF_SPIKE" in codes
    assert "CENTER_MASK_STARVATION" in codes


def test_export_run_debug_bundle_readonly_and_probes(tmp_path: Path):
    sr = 22050
    dur = 16.0
    t = np.arange(int(sr * dur), dtype=np.float32) / sr
    run_dir = tmp_path / "full_song"
    export_dir = tmp_path / "Downloads"
    run_dir.mkdir()

    # Centered melody + mildly wide chords + vocals/bass so full autopsy + probes run cleanly.
    center = (0.20 * np.sin(2 * np.pi * 587.33 * t)).astype(np.float32)
    chords_l = (0.14 * np.sin(2 * np.pi * 196.0 * t)).astype(np.float32)
    chords_r = (0.14 * np.sin(2 * np.pi * 246.94 * t + 0.4)).astype(np.float32)
    _write_stereo(run_dir / "guitar.wav", center + chords_l, center + chords_r, sr)
    _write_stereo(run_dir / "lead_guitar.wav", center, center, sr)
    _write_stereo(run_dir / "rhythm_guitar.wav", chords_l, chords_r, sr)
    _write_stereo(run_dir / "vocals.wav", 0.05 * np.sin(2 * np.pi * 330.0 * t), 0.05 * np.sin(2 * np.pi * 330.0 * t), sr)
    _write_stereo(run_dir / "bass.wav", 0.12 * np.sin(2 * np.pi * 98.0 * t), 0.12 * np.sin(2 * np.pi * 98.0 * t), sr)
    (run_dir / "meta.json").write_text(
        json.dumps({"page": "isolate", "title": "Custom Test Song", "config": {"model": "htdemucs_6s"}}),
        encoding="utf-8",
    )
    orig_diag = {"outcome": "lead_rhythm", "method": "midside", "reason_code": "split", "custom_tag": "keep_me"}
    (run_dir / "guitar_split_diagnostics.json").write_text(json.dumps(orig_diag), encoding="utf-8")
    before_bytes = (run_dir / "lead_guitar.wav").read_bytes()

    res = export_run_debug_bundle(
        run_dir,
        export_dir=export_dir,
        base_name="Custom Test Song",
        artifacts={
            "lead_guitar": run_dir / "lead_guitar.wav",
            "rhythm_guitar": run_dir / "rhythm_guitar.wav",
        },
        live_mixer_state={"soloed": {"lead_guitar": True, "rhythm_guitar": True}, "masterVolumeDb": 0.0},
        tester_note="0:08 check rhythm spill",
        focus_timestamp="0:08",
        include_audio_probes=True,
        use_basic_pitch=False,
    )

    # Read-only guarantee: existing run stems and on-disk diagnostics were not overwritten.
    assert (run_dir / "lead_guitar.wav").read_bytes() == before_bytes
    assert json.loads((run_dir / "guitar_split_diagnostics.json").read_text(encoding="utf-8"))["custom_tag"] == "keep_me"

    exported = res["exported_path"]
    assert exported is not None and Path(exported).is_file()
    report = validate_debug_telemetry_bundle(exported)
    assert report["manifest"]["schema_version"] == "1.2"
    assert report["manifest"]["lead_rhythm_trace"]["trace_origin"] == "readonly_reanalysis"
    assert len(report["manifest"]["split_autopsy"]["aligned_2s_timeline"]) >= 4
    assert report["manifest"]["song_and_session_context"]["tester_feedback"]["focus_sec"] == pytest.approx(8.0)
    assert any(m.startswith("audio_probes/") and m.endswith(".wav") for m in report["members"])
    assert "visuals/lead_rhythm_comparison.png" in report["members"]


def test_isolate_debug_inspector_renders_in_apptest(tmp_path: Path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    sr = 22050
    t = np.arange(sr * 2, dtype=np.float32) / sr
    _write_stereo(tmp_path / "guitar.wav", 0.2 * np.sin(2 * np.pi * 440 * t), 0.1 * np.sin(2 * np.pi * 220 * t), sr)
    _write_stereo(tmp_path / "lead_guitar.wav", 0.2 * np.sin(2 * np.pi * 440 * t), 0.01 * np.sin(2 * np.pi * 220 * t), sr)
    _write_stereo(tmp_path / "rhythm_guitar.wav", 0.01 * np.sin(2 * np.pi * 440 * t), 0.01 * np.sin(2 * np.pi * 220 * t), sr)
    (tmp_path / "guitar_split_diagnostics.json").write_text(
        json.dumps({"outcome": "lead_rhythm", "method": "midside", "reason_code": "split"}),
        encoding="utf-8",
    )

    monkeypatch.setenv("DEBUG_STEM_TELEMETRY", "1")
    monkeypatch.setenv("DBG_TEST_DIR", str(tmp_path))

    def app():
        import os
        from pathlib import Path

        from ui.pages import isolate as page

        rdir = Path(os.environ["DBG_TEST_DIR"])
        stems = {
            "guitar": rdir / "guitar.wav",
            "lead_guitar": rdir / "lead_guitar.wav",
            "rhythm_guitar": rdir / "rhythm_guitar.wav",
        }
        page._render_debug_inspector_panel(stems, rdir, {}, base_name="TestTrack")

    at = AppTest.from_function(app).run(timeout=20)
    assert not at.exception
    assert any("Download Debug Pack" in b.label for b in at.button)
    assert len(at.metric) == 0
    visible = " ".join(
        [str(getattr(c, "value", "") or "") for c in at.caption]
        + [str(getattr(m, "value", "") or "") for m in at.markdown]
    )
    assert "Step 1" in visible
    assert "Environment" in visible
    checkbox_labels = [str(getattr(c, "label", "") or "") for c in at.checkbox]
    assert any("probe" in label.lower() for label in checkbox_labels)
    assert any("Basic Pitch" in label for label in checkbox_labels)


def test_export_general_debug_pack_full_pipeline_and_session_only(tmp_path: Path):
    data_dir = tmp_path / "data"
    run_dir = data_dir / "isolate_test_song"
    export_dir = tmp_path / "Downloads"
    log_path = tmp_path / "server.log"
    run_dir.mkdir(parents=True)
    job_fail_dir = data_dir / "isolate_jobs" / "job_fail_1"
    job_ok_dir = data_dir / "isolate_jobs" / "job_ok_2"
    job_fail_dir.mkdir(parents=True)
    job_ok_dir.mkdir(parents=True)

    sr = 22050
    t = np.arange(sr * 4, dtype=np.float32) / sr
    _write_stereo(run_dir / "guitar.wav", 0.2 * np.sin(2 * np.pi * 440 * t), 0.1 * np.sin(2 * np.pi * 220 * t), sr)
    _write_stereo(run_dir / "vocals.wav", 0.1 * np.sin(2 * np.pi * 330 * t), 0.1 * np.sin(2 * np.pi * 330 * t), sr)
    _write_stereo(run_dir / "bass.wav", 0.1 * np.sin(2 * np.pi * 98 * t), 0.1 * np.sin(2 * np.pi * 98 * t), sr)
    (run_dir / "meta.json").write_text(
        json.dumps({"page": "isolate", "title": "Full Pipeline Song", "config": {"model": "htdemucs_6s", "quality": "fast"}}),
        encoding="utf-8",
    )
    (run_dir / "metronome_diagnostics.json").write_text(
        json.dumps({"bpm": 124.0, "beat_count": 16, "confidence": 0.91}),
        encoding="utf-8",
    )
    (run_dir / "analysis.json").write_text(
        json.dumps({
            "schema_version": 1,
            "bpm": 124.0,
            "key": "E",
            "beats": [0.5, 1.0],
            "chords": [{"start": 0.5, "end": 1.5, "symbol": "Em", "confidence": 0.82}],
            "sections": [{"start": 0.0, "end": 4.0, "label": "Verse", "confidence": 0.7}],
            "lyrics": [],
            "warnings": ["test analysis warning"],
        }),
        encoding="utf-8",
    )
    (run_dir / "tab").mkdir()
    (run_dir / "tab" / "tab.json").write_text(
        json.dumps({"tuning": "EADGBE", "capo": 0, "measures": [{"events": [{"pitch": 64}]}]}),
        encoding="utf-8",
    )
    (run_dir / "project.json").write_text(
        json.dumps({"mixer": {"masterVolumeDb": 0.0}}),
        encoding="utf-8",
    )
    (job_ok_dir / "status.json").write_text(
        json.dumps({"id": "job_ok_2", "status": "succeeded", "title": "Full Pipeline Song", "run_dir": str(run_dir), "created_at": 200.0}),
        encoding="utf-8",
    )
    (job_ok_dir / "spec.json").write_text(
        json.dumps({"id": "job_ok_2", "title": "Full Pipeline Song", "output_dir": str(run_dir), "model": "htdemucs_6s", "created_at": 200.0}),
        encoding="utf-8",
    )
    (job_fail_dir / "status.json").write_text(
        json.dumps({
            "id": "job_fail_1",
            "status": "failed",
            "title": "Broken Upload",
            "error": "Demucs exited 1 reading /Users/alice/secret/track.mp3",
            "traceback": "Traceback: /Users/alice/app/fail.py line 10",
            "created_at": 150.0,
        }),
        encoding="utf-8",
    )
    (job_fail_dir / "spec.json").write_text(
        json.dumps({"id": "job_fail_1", "title": "Broken Upload", "created_at": 150.0}),
        encoding="utf-8",
    )
    log_path.write_text("INFO startup ok\nERROR failed /Users/alice/secret.wav ?token=abc123\n", encoding="utf-8")

    res = export_general_debug_pack(
        run_dir=run_dir,
        export_dir=export_dir,
        data_dir=data_dir,
        base_name="Full Pipeline Song",
        tester_note="Chords drift at 0:45 and vocals bled into guitar",
        focus_timestamp="0:45",
        include_audio_probes=True,
        use_basic_pitch=False,
        log_paths=[log_path],
    )
    exported = res["exported_path"]
    assert exported is not None and exported.is_file()
    report = validate_debug_telemetry_bundle(exported)
    assert report["manifest"]["schema_version"] == "1.2"
    assert report["manifest"]["debug_scope"] == "general"
    for req_member in (
        "AGENT_REPORT.md",
        "pipeline_steps.json",
        "environment_and_recent_jobs.json",
        "raw_diagnostics/analysis_excerpt.json",
        "raw_diagnostics/tab_summary.json",
    ):
        assert req_member in report["members"]

    with zipfile.ZipFile(exported) as zf:
        agent_md = zf.read("AGENT_REPORT.md").decode("utf-8")
        steps = json.loads(zf.read("pipeline_steps.json").decode("utf-8"))
        env_snap = json.loads(zf.read("environment_and_recent_jobs.json").decode("utf-8"))

    assert "Chords drift at 0:45 and vocals bled into guitar" in agent_md
    assert "### Step 1:" in agent_md and "### Step 9:" in agent_md
    assert len(steps) == 9
    assert "/Users/alice" not in agent_md
    assert "abc123" not in env_snap["server_log"]["tail"]
    assert len(env_snap["recent_jobs"]) == 2

    # Session-only export (run_dir=None, capturing a failed job + page traceback)
    sess_res = export_general_debug_pack(
        run_dir=None,
        export_dir=export_dir,
        data_dir=data_dir,
        base_name="Session Fail",
        tester_note="App crashed after upload",
        log_paths=[log_path],
        page_error_tb="RuntimeError: /Users/alice/crash.py boom",
    )
    sess_report = validate_debug_telemetry_bundle(sess_res["exported_path"])
    assert "AGENT_REPORT.md" in sess_report["members"]
    assert sess_report["manifest"]["debug_scope"] == "general"


def test_global_sidebar_debug_drawer_renders_with_recent_runs(tmp_path: Path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    import ui.common as ui_common
    import ui.isolate_jobs as ui_jobs
    import ui.update_check as ui_update_check

    data_dir = tmp_path / "data"
    iso_dir = data_dir / "isolate_sample"
    tab_dir = data_dir / "tab_sample"
    iso_dir.mkdir(parents=True)
    tab_dir.mkdir(parents=True)
    (iso_dir / "meta.json").write_text(
        json.dumps({"page": "isolate", "title": "Iso Song", "created_at": 200.0}),
        encoding="utf-8",
    )
    (tab_dir / "meta.json").write_text(
        json.dumps({"page": "tab_pdf", "title": "Tab Song", "created_at": 150.0}),
        encoding="utf-8",
    )

    monkeypatch.setenv("DEBUG_STEM_TELEMETRY", "1")
    monkeypatch.setattr(ui_common, "DATA_DIR", data_dir)
    monkeypatch.setattr(ui_jobs, "DATA_DIR", data_dir)
    monkeypatch.setattr(ui_update_check, "start_daily_check", lambda *a, **k: None)

    app_path = Path(__file__).resolve().parents[1] / "ui" / "app.py"
    at = AppTest.from_file(str(app_path)).run()
    assert not at.exception
    target_boxes = [sb for sb in at.sidebar.selectbox if sb.label == "Target"]
    assert target_boxes
    assert any("Iso Song" in opt for opt in target_boxes[0].options)
    assert any("Tab Song" in opt for opt in target_boxes[0].options)
    assert "Session / jobs & logs only" in target_boxes[0].options


def test_hardware_probe_snapshot_and_report_fields(tmp_path: Path):
    from audio_to_tab.debug_telemetry import (
        build_general_pipeline_steps,
        collect_environment_and_jobs_snapshot,
        render_agent_report_markdown,
    )
    from audio_to_tab.hardware import HostProbe

    fake_probe = HostProbe(cuda=False, mps=True, ram_gb=16.0, cpu_brand="Apple M2 Pro")
    with patch("audio_to_tab.hardware.get_desktop_probe", return_value=fake_probe):
        snap = collect_environment_and_jobs_snapshot(data_dir=tmp_path)

    assert snap["hardware"]["probe"]["ram_gb"] == 16.0
    assert snap["hardware"]["probe"]["mps"] is True
    assert snap["hardware"]["probe"]["cuda"] is False

    steps = build_general_pipeline_steps(tmp_path, env_snapshot=snap)
    step1 = steps[0]
    assert step1["step_number"] == 1
    assert step1["metrics"]["ram_gb"] == 16.0
    assert step1["metrics"]["device_available"] is True

    report_md = render_agent_report_markdown(
        debug_mode_scope="general",
        tester_note="check hw probe",
        focus_timestamp="",
        target_title="Test",
        pipeline_steps=steps,
        env_snapshot=snap,
        autopsy={},
        bundle_members=[],
    )
    assert "**RAM GB:** `16.0`" in report_md
    assert "**MPS/CUDA:** `True` / `False`" in report_md


def test_step8_deduplicates_identical_analysis_warnings(tmp_path: Path):
    from audio_to_tab.debug_telemetry import build_general_pipeline_steps

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "analysis.json").write_text(
        json.dumps(
            {
                "bpm": 120.0,
                "key": "A",
                "warnings": ["faster-whisper is not installed", "second warning"],
            }
        ),
        encoding="utf-8",
    )
    steps = build_general_pipeline_steps(
        run_dir,
        matching_job={"analysis_warning": "faster-whisper is not installed"},
    )
    step8 = next(s for s in steps if s["step_number"] == 8)
    assert step8["warnings"] == ["faster-whisper is not installed", "second warning"]


def test_read_log_tail_filters_script_run_context_spam(tmp_path: Path):
    from audio_to_tab.debug_telemetry import _read_log_tail

    log_file = tmp_path / "server.log"
    spam_lines = [
        f"2026-12-24 00:00:{i:02d} WARNING streamlit.runtime.scriptrunner_utils.script_run_context: Thread 'MainThread': missing ScriptRunContext!"
        for i in range(50)
    ]
    real_lines = [
        "INFO startup complete",
        "ERROR separation failed cleanly",
    ]
    log_file.write_text("\n".join(real_lines + spam_lines) + "\n", encoding="utf-8")

    tail = _read_log_tail([log_file], max_lines=20)
    assert "missing ScriptRunContext!" not in tail["tail"]
    assert "INFO startup complete" in tail["tail"]
    assert "ERROR separation failed cleanly" in tail["tail"]
    assert tail["line_count"] == 2
