# Lead / Rhythm split — handoff (2026-12-18)

For the next agent (Grok Build). Read `AGENTS.md` and `PROJECT_TREE.md` first.
Nothing here is committed. Do not commit/push unless the user approves it.

## 1. What the user reported

Debug pack: `~/Downloads/フルスピード・ボーイ/フルスピード・ボーイ_debug_telemetry (2)/`
(`AGENT_REPORT.md`, `manifest.json`, `pipeline_steps.json`, `raw_diagnostics/`).
Run dir on disk: `~/Library/Application Support/AudioTools/runs/137b4ccf-5f1e-4dd4-ba09-30b2e05361e4/`
(`guitar.wav`, `lead_guitar.wav`, `rhythm_guitar.wav`, `vocals.wav`, `bass.wav`,
`drums.wav`, `tab/transcription.mid`). Reading `~/Downloads` / `~/Library` needs the
sandbox bypass.

Tester note: "rhythm guitar isn't even the rhythm... the rhythm is much louder than
the lead, it got mistaken for lead and barely had any rhythm".

Settings: htdemucs_6s, Lite, `lead_rhythm_mode=prefer_split`, Basic Pitch on.

## 2. Root cause (measured, not guessed)

1. **The guitar stem is near-mono.** Source mp3 corr_lr 0.966, side/mid 0.13.
   `guitar.wav` corr 0.977, side/mid 0.108, per-bin |pan| ≈ 0.005–0.05 in every
   band. There is no left/right or centered/wide second guitar to separate.
2. **Spatial was rejected** (corr 0.977 > 0.92, pitch-divergence rescue failed:
   2.4 semitones, confidence 0.0017).
3. **Mid/side was "built" and chosen** (separability 0.865). `_center_mask` sent
   90 % of STFT power to the centered stream. Result: `lead_guitar` = 96.3 % of the
   energy (all the loud chords), `rhythm_guitar` = 3.7 % (stereo width / reverb,
   mostly < 950 Hz). That is one part + its leftover, not two parts.
4. **The level gate missed it.** `_playing_rms` measures frames within 12 dB of each
   stem's own peak, so brief bursts in the leftover gave a 7.9 dB gap (< 12 dB cap)
   even though the energy gap is 14.2 dB.
5. **Temporal** was not confident (r2 0.37, lead 1 s). pYIN voiced prob ≈ 0.01 on
   almost every window (dense distorted chords). Only 190–200 s shows a real
   single-note lead (voiced 0.10, f0 ≈ MIDI 76). Basic Pitch on the full stem shows
   the real lead content: 170–200 s has many notes ≥ MIDI 64 (solo); verses/choruses
   are almost all < MIDI 60 (rhythm), with a few ≥ 64 fills in the 11–25 s hook.
6. **Not memorization / cache leakage.** `track_hash_lookup_used=false`, no
   metadata shortcut. YouTube songs "work better" only because those mixes are wide
   (corr 0.07–0.44, side/mid 0.62–0.93), so mid/side has real stereo to use.
   Note: the old Teen Spirit / Brianstorm splits were also leftovers (lead at
   −35 / −33 dB, minority share 2–3 %). Yorushika runs are genuine (22–26 %).

Measured minority-stream energy share across the 5 on-disk splits:

| run | method | minority share | verdict |
|---|---|---|---|
| フルスピード・ボーイ | midside | 0.045 | leftover |
| Teen Spirit | midside | 0.021 | leftover |
| Brianstorm | midside | 0.033 | leftover |
| ヨルシカ 八月 | midside | 0.264 | genuine |
| ヨルシカ 言って。 | midside | 0.223 | genuine |

## 3. What was changed this session

`src/audio_to_tab/lead_rhythm.py`:
- New `SIMULTANEOUS_MIN_ENERGY_SHARE = 0.08` and
  `LeadRhythmThresholds.simultaneous_min_energy_share` (env
  `ATT_LR_SIMULTANEOUS_MIN_ENERGY_SHARE`).
- `_level_imbalance(..., min_energy_share=None)` now also writes
  `features["minority_energy_share"]` and withholds a split when the quieter
  stream's energy share is below the floor. Passed **only** for the simultaneous
  emit path (spatial / mid-side), never for temporal (a short solo legitimately has
  a small energy share).
- Effect: this song (and the bogus Teen Spirit / Brianstorm splits) now keeps one
  Guitar track with `reason_code=level_imbalance` instead of a mislabeled split.
  Honest refusal beats a wrong split (repo policy: "prefer ambiguous over wrong").

`tests/test_lead_rhythm.py`:
- `test_split_withholds_leftover_whose_bursts_dodge_the_level_gap` reproduces the
  report (gap < 12 dB but minority share < 8 %).

Earlier in the same conversation (already done, uncommitted): version 0.1.7 bump,
opt-in debug telemetry + sidebar Debug Pack (`src/audio_to_tab/debug_telemetry.py`,
`ui/app.py`, `ui/pages/isolate.py`, `scripts/diagnose_lead_rhythm.py`,
`tests/test_debug_telemetry.py`), the `list_recent_runs` crash fix, the
Queue/Refresh header alignment fix.

## 4. Verify first (before anything else)

```bash
.venv311/bin/python -m pytest tests/test_lead_rhythm.py tests/test_debug_telemetry.py tests/test_isolate_state.py -q
.venv311/bin/ruff check src/audio_to_tab
make test          # full suite (~1030 tests)
```
`.venv311/bin/pytest` has a broken shebang — always use `python -m pytest`.
If the new gate breaks an existing synthetic test, check that fixture's minority
energy share before changing the 0.08 floor.

Re-run the real song (needs sandbox bypass for `~/Library`):
```python
from pathlib import Path
from audio_to_tab.lead_rhythm import split_lead_rhythm_guitar
rd = Path.home()/"Library/Application Support/AudioTools/runs/137b4ccf-5f1e-4dd4-ba09-30b2e05361e4"
_, d = split_lead_rhythm_guitar(rd/"guitar.wav", Path("/tmp/lr_out"), emit_mode="prefer_split",
    vocals_path=rd/"vocals.wav", bass_path=rd/"bass.wav", drums_path=rd/"drums.wav")
print(d.reason_code, d.features.get("minority_energy_share"))   # expect level_imbalance, ~0.04
```

## 5. Melody split — implemented in this working tree (not committed)

This section used to say the note mask was not implemented. It now is.
`_emit_melody_fallback` in `src/audio_to_tab/lead_rhythm.py` (method `"melody"`)
runs only after the split would otherwise keep one Guitar, and only when the
stem is near-mono or the placement split was withheld as a leftover. A spatial
or mid-side split that already passed is left alone.

Gates: at least 20 upper notes (MIDI ≥ 58) spanning at least 2 semitones. While those
notes are on, the lead stem must hold at least 15% of that audio (a whole-song
3% floor refused this song: the solo is short and the chords are louder). The
rhythm stem must still hold at least 3% of the guitar. Lead harmonics use
rolloff 0.90 — 0.35 kept only the fundamental on the distorted solo (9% of that
clip); 0.90 kept 33%, near the scratch measurement of 38%. Basic Pitch runs in
60 s chunks when `use_basic_pitch` is true. Tests pass `melody_transcript` and
leave Basic Pitch off, so a transcription failure keeps the earlier decision.

Still open: the listen-test in `eval/lead_rhythm/README.md`, a local
`eval/lead_rhythm/RESULTS.md` row, and the follow-ups below.

## 5b. Original mask notes (the constants the code follows)

The gate only stops wrong splits. To actually split a **mono / near-mono** guitar
stem (common on Japanese rock, home recordings, custom uploads) the split must come
from pitch content, not stereo. Prototype that worked in this session (scratch only,
no repo code):

**Transcription-guided harmonic Wiener mask** (Basic Pitch is already a dependency):
1. Run `basic_pitch.inference.predict(path, model_or_model_path=basic_pitch_model_path(),
   onset_threshold=0.40, frame_threshold=0.22, minimum_note_length=50.0)` on the
   mono guitar. Installed signature has **no** `include_pitch_bends` kwarg; events are
   `(start, end, pitch, amplitude, pitch_bends|None)`; `out["note"]` is (T, 88) MIDI
   21–108; `out["contour"]` is (T, 264), 3 bins/semitone from MIDI 21.
2. Label each note event lead if `pitch >= split+4` or (`pitch >= split` and ≤ 1
   lower-register onset within 35 ms); else rhythm. `split = 58`. Add low note
   posteriors (MIDI 36–57) to rhythm, upper note posteriors (≥ split+2, > 0.25) to lead.
3. Build harmonic comb matrices W (1025 STFT bins × 264 pitch bins; Gaussian per
   harmonic, sigma = hypot(1.15·bin_hz, f·(2^(0.6/12)−1)); lead 16 harmonics
   rolloff 0.35, rhythm 10 harmonics rolloff 0.75). `P_lead = min(W_lead @ lead_act.T, 1.8)`,
   `P_rhy = min(W_rhy @ rhy_act.T, 1.1) + 0.18`; zero P_lead below the split pitch and
   on frames with no lead note. Mask = P_lead^1.35 / (P_lead^1.35 + P_rhy^1.35),
   smoothed `uniform_filter(size=(3,5))`. Apply to both channels' STFT
   (n_fft 2048, hop 512), rhythm = input − lead (exact sum).
4. Measured on this song: solo 175–198 s lead 38.5 % / rhythm 32.5 % energy;
   verse 34–48 s lead 0.9 % (correct — no lead there); hook 11–25 s lead 12.9 %;
   ~0.2–0.8 s per 15–25 s clip.

Integration plan:
- New candidate `build_melody_pair` (method name e.g. `"melody"`; add to the
  `Method` literal, `_METHOD_PHRASE`, `web/src/leadRhythm.ts` fallback, and the
  reason-code tests). Try it only when spatial is rejected and mid/side fails the
  new energy-share gate (or the stem is near-mono: corr > 0.95, side/mid < 0.15).
- Run Basic Pitch in ~60 s chunks for the whole song (bounded RAM), not just the
  90 s analysis window.
- Do not emit it if lead energy share over the song is < ~3 % (no real lead) —
  keep one Guitar then.
- Must keep every refusal test passing: centered same-register twins, mono single
  tone, register_withheld, chords-only (`test_temporal_refuses_single_rhythm_part`).
  A melody split must not fire on a stationary 150 Hz + 1500 Hz tone (Basic Pitch
  gives 1 note each there — require ≥ ~20 upper events with pitch movement).
- Listen-test via `eval/lead_rhythm/README.md` comfort test before trusting it.
  Threshold changes need a row in `eval/lead_rhythm/RESULTS.md` (local only).

Other findings worth a follow-up:
- `_playing_rms` peak anchor is a single 50 ms frame; a p90 anchor over 250 ms
  windows was more robust in testing (kept the short-solo test at 0 dB gap).
- htdemucs_6s guitar stem has heavy vocal overlap (0.57) and bass low-band share
  0.40 on this song; BS-RoFormer guitar may give a cleaner stem to split.
- Debug pack Step 1 shows `ram_gb: null` / `device_available: null` — the hardware
  probe in `collect_environment_and_jobs_snapshot` silently fails inside the UI.
- Server log tail is 200 lines of "missing ScriptRunContext" noise; filter those.
- Record the change in `docs/issues.md` / `docs/ui-issues.md` (next UI ID I-654;
  never reuse IDs).
