"""Diagnostic CLI for stem separation + lead/rhythm guitar debug telemetry.

Runs an unseen custom audio file (or synthesizes a realistic unseen full-band
custom rock mix with ``--synthesize-unseen``) with ``DEBUG_STEM_TELEMETRY=1``,
validates the generated ``debug_telemetry_bundle.zip``, checks leakage/cache
invariants, and prints a structured stem & lead/rhythm failure summary.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def _ad_envelope(n: int, sr: int, attack_s: float = 0.006, decay_s: float = 0.25) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / float(sr)
    att = np.minimum(1.0, t / max(attack_s, 1e-4))
    dec = np.exp(-t / max(decay_s, 1e-3))
    return att * dec


def _midi_to_hz(midi: float | np.ndarray) -> float | np.ndarray:
    return 440.0 * (2.0 ** ((np.asarray(midi, dtype=np.float64) - 69.0) / 12.0))


def synthesize_unseen_custom_track(out_wav: Path, *, sr: int = 44100, duration_sec: float = 18.0) -> Path:
    """Create a realistic unseen custom full-band track (drums, bass, vocals, rhythm + lead guitar)."""
    rng = np.random.default_rng(20261218)
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float64) / float(sr)
    beat_sec = 0.5  # 120 BPM

    drums_l = np.zeros(n, dtype=np.float64)
    drums_r = np.zeros(n, dtype=np.float64)
    bass = np.zeros(n, dtype=np.float64)
    vocals = np.zeros(n, dtype=np.float64)
    rhythm = np.zeros(n, dtype=np.float64)
    lead = np.zeros(n, dtype=np.float64)

    # 1) Drums at 120 BPM (kick on 1/3, snare on 2/4, hihat 8ths).
    n_eighths = int(duration_sec / (beat_sec * 0.5))
    for k in range(n_eighths):
        idx0 = int(round(k * beat_sec * 0.5 * sr))
        # Closed hat
        h_len = min(int(0.06 * sr), n - idx0)
        if h_len > 16:
            hat = rng.normal(0.0, 1.0, h_len) * np.exp(-np.arange(h_len) / (0.015 * sr))
            drums_l[idx0 : idx0 + h_len] += 0.08 * hat
            drums_r[idx0 : idx0 + h_len] += 0.06 * hat
        if k % 2 == 0:
            beat_idx = k // 2
            if beat_idx % 2 == 0:  # Kick
                k_len = min(int(0.18 * sr), n - idx0)
                tk = np.arange(k_len, dtype=np.float64) / float(sr)
                freq = 55.0 + 95.0 * np.exp(-tk / 0.03)
                phase = 2.0 * np.pi * np.cumsum(freq) / float(sr)
                kick = 0.42 * np.sin(phase) * np.exp(-tk / 0.07)
                drums_l[idx0 : idx0 + k_len] += kick
                drums_r[idx0 : idx0 + k_len] += kick
            else:  # Snare
                s_len = min(int(0.16 * sr), n - idx0)
                ts = np.arange(s_len, dtype=np.float64) / float(sr)
                snare = (0.18 * rng.normal(0.0, 1.0, s_len) + 0.16 * np.sin(2 * np.pi * 190.0 * ts)) * np.exp(-ts / 0.05)
                drums_l[idx0 : idx0 + s_len] += snare
                drums_r[idx0 : idx0 + s_len] += snare

    # 2) Bass & Rhythm guitar power chords (E1/C2/D2 roots -> E2/C3/D3 chords) across bars.
    chord_prog = [28, 28, 36, 38]  # Bass MIDI: E1, E1, C2, D2 (bar = 2.0s)
    for k in range(n_eighths):
        idx0 = int(round(k * beat_sec * 0.5 * sr))
        chord_idx = int((k * beat_sec * 0.5) // 2.0) % len(chord_prog)
        bass_midi = chord_prog[chord_idx]
        f0_b = float(_midi_to_hz(bass_midi))
        seg_len = min(int(0.24 * sr), n - idx0)
        if seg_len > 32:
            tb = np.arange(seg_len, dtype=np.float64) / float(sr)
            env_b = _ad_envelope(seg_len, sr, 0.008, 0.22)
            bass_sig = (0.65 * np.sin(2 * np.pi * f0_b * tb) + 0.30 * np.sin(2 * np.pi * 2 * f0_b * tb) + 0.12 * np.sin(2 * np.pi * 3 * f0_b * tb)) * env_b
            bass[idx0 : idx0 + seg_len] += 0.32 * bass_sig

        # Rhythm guitar eighth-note chug / power chord (root + fifth + octave)
        root_g = float(_midi_to_hz(bass_midi + 12))
        r_len = min(int(0.23 * sr), n - idx0)
        if r_len > 32:
            tr = np.arange(r_len, dtype=np.float64) / float(sr)
            env_r = _ad_envelope(r_len, sr, 0.004, 0.16)
            raw_chord = (
                np.sin(2 * np.pi * root_g * tr)
                + 0.85 * np.sin(2 * np.pi * (root_g * 1.498) * tr)
                + 0.55 * np.sin(2 * np.pi * (root_g * 2.0) * tr)
                + 0.25 * np.sin(2 * np.pi * (root_g * 3.0) * tr)
            )
            dist = np.tanh(2.4 * raw_chord) * env_r
            rhythm[idx0 : idx0 + r_len] += 0.24 * dist

    # 3) Vocals during 0..10s (formant-rich melody).
    vocal_notes = [(0.5, 2.0, 64), (2.2, 4.0, 67), (4.5, 6.2, 66), (6.5, 8.2, 64), (8.4, 9.8, 62)]
    for s0, s1, midi in vocal_notes:
        i0, i1 = int(s0 * sr), min(n, int(s1 * sr))
        tv = np.arange(i1 - i0, dtype=np.float64) / float(sr)
        f_v = float(_midi_to_hz(midi)) * (1.0 + 0.008 * np.sin(2 * np.pi * 5.2 * tv))
        ph = 2.0 * np.pi * np.cumsum(f_v) / float(sr)
        env_v = np.sin(np.pi * np.linspace(0, 1, i1 - i0)) ** 0.4
        v_sig = (0.55 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.22 * np.sin(3 * ph) + 0.10 * np.sin(4 * ph)) * env_v
        vocals[i0:i1] += 0.24 * v_sig

    # 4) Lead guitar: brief fill during vocal gap (4.0..5.2s) + sustained solo (10.0..17.8s).
    lead_phrases = [
        (4.0, 5.1, 76.0, 0.35),
        (10.0, 11.4, 71.0, 0.5),
        (11.4, 12.8, 74.0, 0.8),
        (12.8, 14.3, 76.0, 1.0),
        (14.3, 15.8, 79.0, 0.0),
        (15.8, 17.6, 76.0, -1.0),
    ]
    for s0, s1, midi_base, bend in lead_phrases:
        i0, i1 = int(s0 * sr), min(n, int(s1 * sr))
        tl = np.arange(i1 - i0, dtype=np.float64) / float(sr)
        midi_curve = midi_base + bend * np.clip(tl / 0.5, 0.0, 1.0) + 0.25 * np.sin(2 * np.pi * 5.6 * tl)
        f_l = _midi_to_hz(midi_curve)
        ph = 2.0 * np.pi * np.cumsum(f_l) / float(sr)
        env_l = _ad_envelope(i1 - i0, sr, 0.012, 1.1)
        l_raw = np.sin(ph) + 0.45 * np.sin(2 * ph) + 0.20 * np.sin(3 * ph)
        lead[i0:i1] += 0.28 * np.tanh(2.1 * l_raw) * env_l

    # Mix with realistic slight pan offsets (Rhythm 58% L / 42% R, Lead 44% L / 56% R).
    mix_l = drums_l + bass + 0.9 * vocals + 0.58 * rhythm + 0.44 * lead
    mix_r = drums_r + bass + 0.9 * vocals + 0.42 * rhythm + 0.56 * lead
    stereo = np.column_stack([mix_l, mix_r]).astype(np.float32)
    peak = float(np.max(np.abs(stereo))) if stereo.size else 1.0
    if peak > 0.89:
        stereo *= 0.89 / peak
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_wav), stereo, sr, subtype="PCM_16")
    return out_wav


def main() -> int:
    parser = argparse.ArgumentParser(description="Run stem separation + lead/rhythm debug telemetry diagnostic.")
    parser.add_argument("--audio", type=Path, default=None, help="Path to custom unseen audio file")
    parser.add_argument("--synthesize-unseen", action="store_true", help="Synthesize an unseen full-band rock mix")
    parser.add_argument("--output", "-o", type=Path, default=Path("./output/debug_telemetry_diag"), help="Output directory")
    parser.add_argument("--model", default="htdemucs_6s", help="Separation model (default: htdemucs_6s)")
    parser.add_argument("--quality", default="fast", help="Separation quality (default: fast)")
    parser.add_argument("--device", default="cpu", help="Device cpu|cuda|mps (default: cpu)")
    parser.add_argument(
        "--lead-rhythm-mode",
        choices=["confident", "prefer_split", "best_effort"],
        default="prefer_split",
        help="Lead/rhythm emit mode (default: prefer_split)",
    )
    parser.add_argument(
        "--skip-separation",
        action="store_true",
        help="Skip Demucs/RoFormer separation and run lead/rhythm + telemetry directly on --audio",
    )
    args = parser.parse_args()

    os.environ["DEBUG_STEM_TELEMETRY"] = "1"

    from audio_to_tab.debug_telemetry import (
        BUNDLE_FILENAME,
        validate_debug_telemetry_bundle,
        write_debug_telemetry_bundle,
    )
    from audio_to_tab.isolate import IsolateConfig, separate_stems
    from audio_to_tab.lead_rhythm import split_lead_rhythm_guitar

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.audio is not None:
        audio_path = Path(args.audio)
        if not audio_path.is_file():
            print(f"ERROR: audio file not found: {audio_path}", file=sys.stderr)
            return 2
    elif args.synthesize_unseen:
        audio_path = synthesize_unseen_custom_track(out_dir / "unseen_custom_mix.wav")
    else:
        print("ERROR: pass --audio PATH or --synthesize-unseen", file=sys.stderr)
        return 2

    if args.skip_separation:
        lr_trace: dict = {}
        extra, _diag = split_lead_rhythm_guitar(
            audio_path,
            out_dir,
            emit_mode=args.lead_rhythm_mode,
            telemetry_out=lr_trace,
        )
        artifacts = {"guitar": audio_path, **extra}
        bundle_path = write_debug_telemetry_bundle(
            output_dir=out_dir,
            input_audio_path=audio_path,
            original_source_path=audio_path,
            artifacts=artifacts,
            lead_rhythm_trace=lr_trace,
        )
    else:
        cfg = IsolateConfig(
            model=args.model,
            quality=args.quality,
            device=args.device,
            lead_rhythm=True,
            lead_rhythm_mode=args.lead_rhythm_mode,
        )
        artifacts = separate_stems(audio_path, out_dir, config=cfg)
        bundle_path = Path(artifacts.get("debug_telemetry_bundle") or (out_dir / BUNDLE_FILENAME))

    report = validate_debug_telemetry_bundle(bundle_path)
    manifest = report["manifest"]
    flags = manifest["provenance_and_leakage_audit"]["cache_and_lookup_flags"]
    assert flags["track_hash_lookup_used"] is False
    assert flags["metadata_shortcut_used"] is False
    assert flags["youtube_id_conditioned_separation"] is False

    print(f"Bundle valid: {bundle_path} ({report['size_bytes']} bytes, {len(report['members'])} files)")
    print("Leakage audit:", flags)
    print("\nStem metrics:")
    for name, m in manifest.get("stem_metrics", {}).items():
        st = m.get("stereo") or {}
        print(
            f"  - {name:14s}: rms={m.get('rms_dbfs')} dBFS, lufs={m.get('integrated_lufs')}, "
            f"crest={m.get('crest_factor_db')} dB, corr_lr={st.get('corr_lr')}, "
            f"side/mid={st.get('side_to_mid_ratio')}, onset/s={m.get('onset_density_per_sec')}"
        )

    lr = manifest.get("lead_rhythm_trace") or {}
    print("\nLead/Rhythm decision:", lr.get("final_decision"))
    print("Simultaneous candidates:")
    for c in lr.get("simultaneous_candidates") or []:
        print(
            f"  - {c.get('method')}: status={c.get('status')}, reason={c.get('rejection_reason')}, "
            f"sep={c.get('separability')}, corr={c.get('corr_lr')}, spread={c.get('pan_spread')}"
        )
    if lr.get("temporal_trace"):
        tt = lr["temporal_trace"]
        print(
            f"Temporal trace: confident={tt.get('confident')}, r2={tt.get('r2')}, "
            f"voiced_lead={tt.get('voiced_lead')}, voiced_rhythm={tt.get('voiced_rhythm')}, "
            f"failed_gates={tt.get('failed_gates')}"
        )
    if lr.get("role_classification"):
        rc = lr["role_classification"]
        print(
            f"Role classification: source={rc.get('feature_source')}, margin={rc.get('role_margin')}, "
            f"gate_failures={rc.get('gate_failures')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
