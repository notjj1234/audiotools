# Lead versus rhythm coding backlog

Date of the sources below: 8 December 2026. This note is what a coding agent should execute. It ranks harness and checklist fixes. It does not add a separator for two centered guitars.

## Which changes can be unit-tested on synthetic audio, and which require a human listen?

### Takeaway

The repo can already generate the four synthetic cases, and `tests/test_lead_rhythm.py` already locks the mechanism on three of them. A unit test can check which method wrote `lead_guitar.wav` and `rhythm_guitar.wav`, whether the two files sum back to the guitar, and whether a refusal left one Guitar track. A unit test cannot decide that a split is easier to practice. Cano, Schuller, and Dittmar’s listening test is why an SDR, including a high interference score, is not that decision.

### Cited Findings

- `split_lead_rhythm_guitar` writes `lead_guitar.wav` and `rhythm_guitar.wav` only for a temporal who-plays-when split, a left/right pan mask, or a center-versus-wide mask. A repetition mask runs only when `allow_repetition_emit` is true. A high-versus-low register cut is computed and then withheld in every emit mode, with `reason_code=register_withheld`. The crossover constant is `REGISTER_CROSSOVER_HZ = 400.0`. — [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py)
- The repetition mask stays off unless `LeadRhythmThresholds.allow_repetition_emit` is set. `ATT_LR_ALLOW_REPETITION` is the env overlay for that flag. Gates are fixed: 11025 Hz, STFT 2048/512, lags 0.25–2.0 s, autocorrelation peak at least 0.5, at least 3 periods, each part at least 0.15 of the mixture RMS. — [repetition_mask.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/repetition_mask.py)
- The product checkbox sets `lead_rhythm_mode` to `prefer_split`. It does not set `ATT_LR_ALLOW_REPETITION`. `test_repetition_stays_off_for_the_product_checkbox` feeds a looping tone under a chirp and asserts `prefer_split` writes no lead file. — [isolate_state.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/ui/isolate_state.py); [test_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/tests/test_lead_rhythm.py)
- Synthetic cases the repo generates, and the tests that already cover the mechanism:
  - Hard-panned sines: `make_synthetic_clips.hard_pan` (659.25 Hz left, 146.83 Hz right, 2 s) and `test_spatial_pair_hard_pan`, `test_spatial_split_keeps_stereo_and_full_length`, `test_hard_pan_still_beats_repetition`. Those tests check method, stereo, length, and that a passed spatial split is not replaced by repetition. They do not ask a person if the split is easier to practice.
  - Chords, then a solo, then chords: `role_switch_song` and `test_temporal_split_one_guitar_rhythm_then_solo`. The test requires one lead span within 1 s of 20–35 s, lead plus rhythm within `2e-3` of the guitar, and synthetic SI-SDR above 15 dB on each stem. The 15 dB floor is a reconstruction check on tones this file generates.
  - A loop under a chirp: `_repeating_loop_plus_chirp` (eight 0.5 s bursts at 330 Hz plus a 2000–3800 Hz chirp). `test_repetition_splits_a_loop_under_a_changing_line` passes only when the caller sets `allow_repetition_emit=True`. The rhythm stem’s autocorrelation at 0.5 s must beat the lead stem’s. The product path is the other test, and it must keep the flag off.
  - Two centered tones: `centered_overlap` mixes 330 Hz and 349 Hz at equal level with L identical to R. `test_repetition_refuses_two_changing_centered_tones` uses 220 Hz plus 440 Hz, which sit on opposite sides of the 400 Hz cut, and only asserts that no lead file is written and `reason_code != "split"`. — [make_synthetic_clips.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/make_synthetic_clips.py); [test_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/tests/test_lead_rhythm.py)
- The comfort test is a listen on four rights-cleared clips, local only. It says “Listen. Do not chase an SDR number.” Clip 1 is hard-panned lead and rhythm. Clip 2 is chords, then a solo while the vocal drops out, then chords, within about a second. Clip 3 is a looping riff under a changing line, heard only with `ATT_LR_ALLOW_REPETITION=1` on a local run; the flag stays off if the split breaks the rhythm or either stem is mostly clicks. Clip 4 is two similar guitars near the center, both playing; a split is a failure. A pass on clip 3 does not allow clip 4 to split. The same paragraph says `+0.31 dB` on the guitar finetune is a single-stem comparison. `allow_repetition_emit` stays false until a person appends a dated note to `RESULTS.md`. — [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- The same README’s historical synthetic table reports SI-SDR on generated tones (lead / rhythm): temporal role-switch 26.7 / 26.1 dB, a 100 s role-switch 32.6 / 33.7 dB, hard-pan 29.7 / 16.6 dB, doubled wide rhythm plus centered lead 11.9 / 9.7 dB. The file says these tones are not real guitars and that real-song quality is unverified. Those figures are not a target to raise. — [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- The opened abstract of Cano, Schuller, and Dittmar states that a listening test was run to find which signal distortions matter for music-education practice material, and that solo and accompaniment tracks pose different quality requirements and should be optimized differently. The abstract does not give a subject count and does not say interference was preferred to artifacts. — [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- The same article’s listening-test section, opened with the abstract, says 12 subjects took the test in the music practice room at Fraunhofer IDMT. They were intermediate to advanced musicians, ages 15 to 34: 4 guitar, 3 bass, 3 piano, 1 trumpet, 1 saxophone. They rated solo and backing versions on a 0–100 scale while practicing. For both solo and accompaniment, the highest mean scores were the interference signal, and those means were very close to the original mix. For the solo, the artifacts signal was the most disturbing during practice. Subjects’ comments said artifacts are distracting and make it harder to keep the rhythm. The paper’s words are mean scores and “most disturbing,” not a counted ballot of 12 preferences. The figure’s numeric means were not in the extracted text. — [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- The same section describes a second test with 10 musicians. Separated tracks scored a mean of 95.22 (confidence interval 3.3) and the original mix 62.88 (confidence interval 14.87). That test asked whether people wanted separate level controls. It is not the interference-versus-artifacts result. — [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- On their own separator, consistently high interference-related PEASS scores (IPS, 0–100) for solo signals came with low target-related (TPS) and artifact-related (APS) scores. The authors read that as spectral estimation that was too strict. The conclusion says minimizing interference in the solo does not play a major role for this use, and higher APS and TPS for the solo are the desired direction. The extracted prose does not give the IPS, TPS, or APS point values. — [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- The overlap sentence already shown for a refused centered case is: “Splitting them would add clicks, dropouts, and musical noise, which is worse for practice than still hearing the other part.” — [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py)

### Inferences

- Hard-panned sines, a chord section then a solo, a loop under a chirp, and two centered tones are valid unit-test inputs because the generator and the tests already build them from numpy. Use them to lock method, refusal, full length, and lead-plus-rhythm equaling the guitar. Leave “easier to practice,” “mostly clicks,” and “Swap fixes a wrong label on a real song” to the four-clip comfort listen.
- Clip 3’s click judgment stays a listen. No opened source gives a crest-factor or SDR cutoff that means “mostly clicks” for guitar. Do not add a click detector, and do not turn `ATT_LR_ALLOW_REPETITION` on by default so that a detector has something to score.
- The existing `> 15` dB check in `test_temporal_split_one_guitar_rhythm_then_solo` is a floor on a synthetic reconstruction. Raising it, or treating the README’s 26.7 / 16.6 / 11.9 dB synthetic rows as a regression target, is an SDR chase. Leave that assertion where it is.
- The 10-subject result (people like having a fader) does not justify emitting a split the 12-subject result would call artifact-heavy. The product already has an opt-in split for the cases the gates accept.

### Gaps

- Figure 9a’s mean scores for interference, artifacts, target, the authors’ separator, and the mix were not in the extracted article text. No interference-versus-artifact point values are stated here.
- No rights-cleared comfort-test result was opened. `RESULTS.md` is gitignored and was not read. This note does not claim a listen has passed.
- Foulon et al. 2013 and Pati and Lerch 2017 are named in the module docstring and were not opened. No claim from those papers is used.
- No primary guitar-versus-guitar SDR was opened in this pass. None is reported. The synthetic SI-SDR rows above are the README’s own generator, cited as such.

## Which code changes should run next, in order?

### Takeaway

Run four changes, in this order. Each one edits one file, starts from a test that fails on the code as it is today, and must still refuse centered simultaneous similar guitars. None of them turns the 400 Hz cut back on, turns repetition on by default, adds a package, or adds a model, an API, or a note-mask aimed at centered twins. There is no fifth change: the opened sources do not justify a new split.

### Cited Findings

- `aggregate()` in `eval/lead_rhythm/score_lead_rhythm.py` sets `split_recall` to the fraction of every `gt_parts == 2` row that emitted, with no exception for `mix_type == "centered_overlap"`. `test_eval_scorer_aggregate_metrics` builds four `ClipResult` rows (two emitted `hard_pan`, one refused `mono_single`, one refused `centered_overlap`) and expects `split_recall == 2/3`. The README says centered same-register overlap is not a pass gate, and comfort-test clip 4 says a split of that case is a failure. — [score_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/score_lead_rhythm.py); [test_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/tests/test_lead_rhythm.py); [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- The Cases table still says a centered overlapping pair “best_effort may force emit with warning,” and that register-separated mono dual parts “May emit via `method=register` when gates pass.” The Policy bullet says “Always emit” lead and rhythm whenever a guitar stem exists. `test_register_cut_is_not_labeled_lead_rhythm` already asserts the opposite for the 400 Hz cut in `best_effort`, `prefer_split`, and `confident`. The overlap message already tells the user a centered simultaneous pair stays one track because clicks are worse for practice than bleed. — [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md); [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py)
- `write_results_md` tells a later reader that binary pass means listeners can tell lead from rhythm on hard-pan and mild-pan, “prefer label correctness + SI-SDR + listening,” and that always-emit recall is not quality. It does not say that mean SI-SDR is not a pass, and it does not say an emit on `centered_overlap` fails. The comfort test says not to chase an SDR number. The 12-subject test found artifact-heavy solos more disturbing than interference. — [score_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/score_lead_rhythm.py); [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md); [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- `score_clip` builds thresholds with `LeadRhythmThresholds.from_env()`, and `from_env` maps `ATT_LR_ALLOW_REPETITION` onto `allow_repetition_emit`. The CLI `--emit-mode` choices are only `confident` and `best_effort`. The checkbox path is `prefer_split`, and the repetition flag is not part of that path. — [score_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/score_lead_rhythm.py); [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py); [isolate_state.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/ui/isolate_state.py)

### Inferences

Rank 1 through 4. Implement in order. For each rank, add the named test and run it so it fails before editing the implementation. Then make the smallest edit that turns that test green. After all four, run `python -m pytest tests/test_lead_rhythm.py -q` with the repo’s Python 3.11 environment. Do not add a package. One song at a time; do not add parallel isolate jobs.

**Rank 1. Stop scoring a centered-twin refusal as missed recall.**

- File: `eval/lead_rhythm/score_lead_rhythm.py`, function `aggregate`.
- Test that fails first: `test_split_recall_excludes_centered_overlap`, in `tests/test_lead_rhythm.py`. Build it from the same four `ClipResult` rows as `test_eval_scorer_aggregate_metrics`. On today’s `aggregate`, `split_recall` is `2/3` and there is no kept-whole field, so the new assertions fail.
- After the edit: `split_recall`’s denominator is rows with `gt_parts == 2` and `mix_type != "centered_overlap"` (that fixture becomes `1.0`, two of two hard-pan emits). Add `centered_twins_kept_whole`: the fraction of `centered_overlap` rows with `emitted` false; `1.0` on that fixture; `0.0` if a fifth row emits `centered_overlap`. An emitted centered-overlap row must not increase `split_recall`. In `by_mix_type`, do not publish a `recall_gt2` of 0 for `centered_overlap` as if keeping one track were a miss; publish `centered_twins_kept_whole` for that mix type.
- Then update `test_eval_scorer_aggregate_metrics` so it expects the new recall. The old `2/3` expectation is the bug, not a number to preserve.
- Source: the comfort-test rule that clip 4 must stay one Guitar track, and the README line that `centered_overlap` is not a pass gate. — [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- Case it must refuse: centered twins. This change is the metric that records the refusal. It does not add a way to split them.

**Rank 2. Make the eval checklist match the withhold and the centered-twin refusal.**

- File: `eval/lead_rhythm/README.md`, the Policy bullets and the Cases table only. Leave the historical v2 SI-SDR table in place; it describes an old generator run and already says real songs are unverified.
- Test that fails first: `test_eval_readme_keeps_register_withheld_and_centered_twins`, in `tests/test_lead_rhythm.py`. Read the Policy and Cases text. Today it fails because those sections contain “Always emit”, “May emit via `method=register`”, and “best_effort may force emit” on the centered-overlap row.
- After the edit, those three instructions are gone. The replacement sentences say: a high-versus-low cut stays withheld in every emit mode (`register_withheld`); `best_effort` may still emit a left/right or center-versus-wide split that missed the confidence gate; centered simultaneous similar guitars stay one Guitar track in every emit mode, including `best_effort`. Keep the comfort-test section, the sentence that `centered_overlap` is not a pass gate, and the sentence that `+0.31 dB` is a single-stem comparison.
- Source: `split_lead_rhythm_guitar`’s docstring and `test_register_cut_is_not_labeled_lead_rhythm`, plus comfort-test clip 4. — [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py); [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- Case it must refuse: centered twins. The edit records that refusal. It must not change `lead_rhythm.py` to make the old table true.

**Rank 3. State in the scorer’s written gate that a listen decides, and that an SDR does not.**

- File: `eval/lead_rhythm/score_lead_rhythm.py`, function `write_results_md`.
- Test that fails first: `test_results_gate_requires_a_listen`. Call `write_results_md` on a summary whose `mean_si_sdr_when_gt` is high and whose rows include one emitted `centered_overlap`. Today the Gate section fails the test: it tells the reader to prefer “label correctness + SI-SDR + listening” and it never says an SDR is not the pass.
- After the edit, the Gate section says to listen, says not to chase an SDR number, says mean SI-SDR is not a pass, and says an emit on `centered_overlap` fails the run. Keep the existing remark that always-emit recall is not quality. Do not add a `passed: true` derived from `mean_si_sdr_when_gt`.
- Source: the comfort-test line “Listen. Do not chase an SDR number,” and the 12-subject result that artifact-heavy solos were more disturbing in practice than leftover interference. — [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md); [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- Case it must refuse: centered twins. A high SI-SDR on an emitted centered-overlap row is still a failed gate.

**Rank 4. Score the checkbox mode, and keep the repetition mask out of that score unless a person asks.**

- File: `eval/lead_rhythm/score_lead_rhythm.py`, `score_clip` and the argument parser.
- Test that fails first: `test_score_clip_ignores_repetition_env`. Write a short loop-under-chirp guitar with the same construction as `_repeating_loop_plus_chirp`, set `ATT_LR_ALLOW_REPETITION=1` in the test environment, and call `score_clip`. Today `from_env()` turns the mask on, the clip emits, and `method` is `repetition`, so an assertion that `method != "repetition"` and that the clip did not emit fails.
- In the same change, extend the parser so `--emit-mode` accepts `prefer_split`, still defaulting to `confident`. A one-line parser test can sit beside the env test; the env test is the one that fails first.
- After the edit: the default score uses `allow_repetition_emit=False` even when `ATT_LR_ALLOW_REPETITION` is set. Add an explicit flag, default off, for a person who is running comfort-test clip 3 on purpose. Do not wire that flag to `prefer_split`. Leave `test_repetition_splits_a_loop_under_a_changing_line` as the direct-threshold test, and leave `test_repetition_stays_off_for_the_product_checkbox` green.
- Source: the checkbox sets `prefer_split` only, and the comfort test keeps `allow_repetition_emit` false until a dated note. — [isolate_state.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/ui/isolate_state.py); [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- Case it must refuse: centered twins. `prefer_split` and a leftover repetition env must still write no lead file for `centered_overlap` (330 Hz + 349 Hz, L identical to R). Do not satisfy the test by splitting that clip.

### Gaps

- No fifth or sixth code change is listed. A click gate, a tighter SI-SDR floor, a new mask, and a stage-1 weights change were considered against the opened sources and left out. The click gate has no primary threshold. The SI-SDR floor would judge practice by the number Cano, Schuller, and Dittmar say is the wrong distortion. A new mask for centered twins is the kept decision in the next section.

## What stays decided for centered simultaneous guitars?

### Takeaway

Do nothing to centered twins. That is a kept decision. It is not a task, and ranks 1–4 exist so a later agent does not implement it again under another name.

### Cited Findings

- Comfort-test clip 4 passes only when the app keeps one Guitar track and can show “Both guitars are in the center and playing at the same time.” A split on that clip is a failure. A pass on the repetition clip does not allow this clip to split. The README also says `centered_overlap` is not a pass gate. — [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)
- The mixer sentence for `reason_code == "overlap"` says both guitars are in the center and playing at the same time, and that clicks, dropouts, and musical noise are worse for practice than still hearing the other part. `test_overlap_message_says_why_it_stays_one_track` locks that sentence. — [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py); [test_lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/tests/test_lead_rhythm.py)
- The module docstring says fully simultaneous, dead-centered, same-register overlap stays unresolved without a trained separator, and that adding such a model was excluded. The generator’s `centered_overlap` clip is 330 Hz plus 349 Hz, equal level, L identical to R, `gt_parts` 2, `mix_type` `centered_overlap`. — [lead_rhythm.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/src/audio_to_tab/lead_rhythm.py); [make_synthetic_clips.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/make_synthetic_clips.py)
- The 12-subject test found the artifacts signal most disturbing for solo practice, with comments that artifacts make the rhythm harder to keep, while the interference signal scored nearest the original mix. — [Cano, Schuller, and Dittmar, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- The guitar finetune’s own card says that when a mix contains three or more overlapping guitars, the model extracts all of them into a single stem and does not separate individual guitar layers, and that this is by design. — [htdemucs-6s-guitar-ft model card](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)

### Inferences

- The allowed response on this case is the one Guitar track and the overlap sentence. A model, an API, a note-mask, a repetition mask, or a 400 Hz cut aimed at 330 Hz plus 349 Hz is outside this backlog.
- Ranks 1–4 may add tests and scorer fields that treat an emit on `mix_type == "centered_overlap"` as a failure. They may not add an algorithm whose success is an emit on that clip.
- `test_repetition_refuses_two_changing_centered_tones` (220 Hz + 440 Hz) also straddles `REGISTER_CROSSOVER_HZ`. It is a refusal lock, and it is not a clean same-register twin. Leave it. Do not replace it with a separator. A same-register lock, if someone adds one later, uses 330 Hz and 349 Hz and expects no lead file. If that lock already passes, the splitter stays untouched.

### Gaps

- This pass did not execute `split_lead_rhythm_guitar` on the 330 Hz + 349 Hz clip in `best_effort`. The ranked work does not depend on that run: rank 1 scores an emit as failure either way, and the kept decision is still refusal.

## How is stage-1 guitar cleanliness separate from lead versus rhythm?

### Takeaway

Stage 1 is one guitar stem against the rest of the band. Lead versus rhythm is a later, optional cut of that one stem. The finetune’s +0.31 dB SDR is a stage-1 number. It is not a ranked lead-versus-rhythm task.

### Cited Findings

- The model card for `adityalakhani/htdemucs-6s-guitar-ft`, opened 8 December 2026, reports a 24-track held-out split of MoisesDB v0.1, full-track BSS, deterministic `shifts=0`. Stock `htdemucs_6s` guitar SDR 8.42 dB, SIR 20.41 dB, SAR 6.28 dB. The finetune: SDR 8.73 dB, SIR 21.30 dB, SAR 6.65 dB. Deltas printed on the card: SDR +0.31 dB, SIR +0.89 dB, SAR +0.37 dB. The card labels the evaluation results self-reported. The quick-start snippet on the same page uses `shifts=1`; that is not the table’s setting. — [htdemucs-6s-guitar-ft model card](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- The same card’s limitations say heavy multi-guitar polyphony (lead plus rhythm plus acoustic) comes out as one stem, and the model does not separate individual guitar layers. High-gain metal with cymbal wash is reduced and not eliminated. Synth pads can bleed into the guitar stem. — [htdemucs-6s-guitar-ft model card](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- The desktop help for the guitar-focused weights checkbox already says the option does not split lead and rhythm, and that the published gain versus stock is about +0.31 dB SDR on one guitar stem. The comfort test says the same +0.31 dB is a single-stem comparison, not a lead-versus-rhythm result. Stage 1 in that README is guitar SIR and listening against stock `htdemucs_6s`, with piano bleed and bass bleed named as known limits. — [ui/pages/isolate.py](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/ui/pages/isolate.py); [eval/lead_rhythm/README.md](file:///Users/JJ/Documents/-%20PERSONAL%20PROJECTS%20GITHUB%20-/jj_audio_website/eval/lead_rhythm/README.md)

### Inferences

- Do not edit weights, `score_guitar_stage1.py`, or the guitar-ft checkbox as part of this backlog. A cleaner single stem still arrives at `split_lead_rhythm_guitar` as one stem. Centered twins remain one track after that, which is the card’s own limitation and the kept decision above.
- Do not announce +0.31 dB, +0.89 dB, or +0.37 dB as a lead-versus-rhythm gain. They are the card’s self-reported guitar-versus-other deltas on 24 songs.

### Gaps

- The card does not publish a lead-versus-rhythm SDR, and this pass did not find one elsewhere that was opened. No lead-versus-rhythm SDR is stated.
