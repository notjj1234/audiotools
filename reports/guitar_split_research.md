# Lead versus rhythm on one guitar stem

Research date: 8 December 2026. Scope: methods that might improve a lead-versus-rhythm split of **one already-isolated guitar stem**, and what to try next. No file under `src/`, `ui/`, `web/`, `backend/`, or `packaging/` was edited. No model weights and no datasets were downloaded.

This pass did not re-measure the song. Figures below that come from the task brief are marked as such. A second pass on 8 December 2026 opened the sources that were still missing where a free copy existed. X search was tried again and is still unavailable for this account. No weights and no datasets were downloaded in the second pass either.

## What to do next

Confident mode should keep one Guitar track on this stem. The forced split described in the task brief is a loud rhythm file and a much quieter lead file, and the temporal path’s R² of 0.30 is under the 0.7 gate in `src/audio_to_tab/lead_rhythm.py`. The useful next work is on the stem you already have.

1. Measure the RMS level ratio of the forced lead and rhythm files. A far-quieter lead is a failed split. Choose the cutoff by listening. Do not copy the brief’s “about 19 dB” in as a constant.
2. Listen to the roughly 13 seconds the temporal path already marked. Do not lower the 0.7 gate.
3. Only if that span is a real single-note solo, try a harmonic mask of one pitch inside that span, using the soft mask the renderer already has. Refuse it when two similar pitches are both strong. Do not use a fixed cut near 400 Hz.
4. Run the existing repetition mask once, only with an explicit yes. The default stays off.
5. A GuitarDuets-style two-guitar Demucs is the only training idea worth a later experiment. The authors report the second guitar often under 1 dB SDR, the audio is classical guitar, the code repository lists no license, and no pretrained checkpoint was found. Zenodo has the audio, not a model.

These two checks need a yes before anyone continues with them:

- Downloading GuitarDuets (`GuitarDuets.zip`, 3.5 GB, MD5 `b4f03550a01f1dd35b9b3c258702b982` on `https://zenodo.org/records/12802440`) or GuitarSet audio.
- Running the repetition flag on this song.

Paid stem APIs (LALAL.AI, Moises / Music.ai) stay out. MUSDB18 and MoisesDB stay out as training sets for a shipped model: non-commercial terms, and neither has a lead-versus-rhythm label. Banquet’s published weights are CC BY-NC-SA. AudioSep has a public checkpoint and a SHA-256, and it still needs a yes before any download, because nobody has shown that the text queries “lead guitar” and “rhythm guitar” partition one guitar stem.

## Song this report is about

The task brief describes a real Japanese rock song, フルスピード・ボーイ, about 4:50. Its guitar stem is nearly mono (left/right correlation 0.993 in the brief). Confident mode keeps one Guitar track. Forced `prefer_split` emits Lead and Rhythm, and the brief says the lead file is about 19 dB quieter than the rhythm file, with unreliable labels. Temporal analysis in the brief found about 13 s of lead and R² 0.30, against the code gate `TEMPORAL_R2_MIN = 0.7` in `src/audio_to_tab/lead_rhythm.py`.

Those three measurements (correlation, 19 dB, 13 s / R² 0.30) are the brief’s report of a listen and a run. They were not repeated here.

## What the product already does

`src/audio_to_tab/lead_rhythm.py` takes a Demucs guitar stem and may emit `lead_guitar` / `rhythm_guitar`. The module docstring and `EmitMode` say the default is confident-only emit. A high-versus-low register pair is computed and then withheld. HPSS spectral pairs are diagnostics only unless spectral emit is explicitly turned on. The original guitar stem is kept.

Rendering is `stft_mask_render`: `n_fft` 2048, hop 512 (a quarter of the window), soft mask in `[0, 1]` applied to both channels, second stream = input minus first stream, so the two streams sum to the input. Blocks overlap so a full song is not one STFT.

The temporal path resamples to 11025 Hz, uses pYIN (`fmin` 75 Hz, `fmax` 1400 Hz), and refuses when R² is below 0.7, when a role section is too short, or when the lead section is not a clear single-note line (`analyze_temporal_roles`).

`src/audio_to_tab/repetition_mask.py` is off unless `allow_repetition_emit` is set. It resamples to 11025 Hz, STFT 2048 / hop 512, 30 s blocks.

Mid/side admission already rejects a stem whose side/mid RMS is below `MIDSIDE_SIDE_RATIO_MIN = 0.04`.

Stage 1 (mix to one guitar stem) is a different problem. `eval/lead_rhythm/README.md` keeps `htdemucs_6s` for that stage. Official Demucs **code** is MIT (`https://github.com/facebookresearch/demucs/blob/main/LICENSE`). The Demucs maintainer wrote that the **pretrained weights** are not under MIT and are for scientific use, because of the MUSDB data terms (`https://github.com/facebookresearch/demucs/issues/327`, `https://github.com/facebookresearch/demucs/issues/384`). Those weights do not output lead versus rhythm. This report does not recommend downloading another copy of them.

`eval/lead_rhythm/RESEARCH.md` (local note, 2026-08-24) still draws an “always-emit” arrow. The current code and `eval/lead_rhythm/README.md` do not. The code is the behavior to trust.

## How a candidate was judged

Each candidate below has the same fields. “Confirmed” means the claim showed up in two independent sources, or the copyright holder’s own license file was opened. A number that appears only in the authors’ paper, even if a second page repeats that abstract, is marked **unverified** as an independent result.

Locked decisions, treated as fixed:

- Two centered, similar-register guitars stay one Guitar track. Forcing a split there is out of scope.
- A high-versus-low cut near 400 Hz stays withheld and is never written as Lead/Rhythm. `REGISTER_CROSSOVER_HZ = 400.0`.
- The repetition mask stays off unless explicitly enabled.
- No new model or API ships without a license that allows a desktop product, a public URL, and a content hash.

Fit marks: **eligible**, **blocked** (with why), or **needs owner approval**.

Cost on a 16 GB Apple Silicon Mac was not timed in this pass. DSP candidates are an STFT on one song, in the same class as the current post-process, which already runs on CPU inside `split_lead_rhythm_guitar`. Isolate jobs are serial and budgeted at 8–16 GB (`AGENTS.md`). Training a Demucs-sized network was not measured.

## Evaluation tools that already exist

`eval/lead_rhythm/score_lead_rhythm.py` calls `split_lead_rhythm_guitar` only. It records outcome, method, emit, label correctness, separability, role confidence, and, when `gt_lead_wav` and `gt_rhythm_wav` exist, a scale-invariant energy ratio it names SI-SDR (`_si_sdr`). The formula is the one in Le Roux, Wisdom, Erdogan, and Hershey, “SDR – Half-baked or Well Done?”, ICASSP 2019, equation (5): one scale \(\alpha=\hat{s}^{\mathsf T}s/\|s\|^2\), then \(10\log_{10}(\|\alpha s\|^2/\|\alpha s-\hat{s}\|^2)\) (`https://arxiv.org/html/1811.02508` and the author PDF `https://www.jonathanleroux.org/pdf/LeRoux2019ICASSP05sdr.pdf`). The equations opened there do not subtract the mean, and `_si_sdr` does not either. It picks the better of the two label swaps. SI-SDR can stay high for a quiet residual after the scale fit, so a level ratio has to sit beside it. Aggregate recall **excludes** `mix_type=centered_overlap`. Any emit on that mix type fails the written gate in `write_results_md`. A person listening decides the binary pass (`eval/lead_rhythm/README.md`).

`mir_eval>=0.7` is the eval extra in `pyproject.toml`. `score_lead_rhythm.py` does not import it. `mir_eval.separation.bss_eval_sources` returns SDR, SIR, and SAR and is deprecated in mir_eval 0.8, removed in 0.9 (`https://mir-eval.readthedocs.io/stable/api/separation.html`, `https://github.com/mir-evaluation/mir_eval/blob/main/LICENSE.txt` MIT). The pin `>=0.7` can install a build where that function is gone. The scorer’s own SI-SDR is the metric this repo already runs.

`make_synthetic_clips.py` writes 44.1 kHz, 2-second clips. `hard_pan` and `mild_pan` are a 659.25 Hz tone (E5) against a 146.83 Hz tone (D3), and they have ground-truth WAVs. That is a register split across 400 Hz, which the product is locked to withhold. `centered_overlap` is 330 Hz + 349 Hz, identical in L and R, and it does **not** write ground-truth WAVs, so the scorer cannot compute SI-SDR for it. A high SI-SDR on `hard_pan_example` does not say anything about フルスピード・ボーイ.

## X search

Two X searches were attempted: one for lead/rhythm and same-instrument guitar separation since 2023, and a second for two-guitar or lead-versus-rhythm stem models. Both returned: “X search is not available for this account.” No X posts are cited.

---

## 1. GuitarDuets two-guitar Demucs

Glytsos, Garoufis, Zlatintsi, and Maragos, “Classical Guitar Duet Separation using GuitarDuets,” ISMIR 2024, pages 95–102. Paper: `https://arxiv.org/abs/2507.01172` (CC BY 4.0 on that abs page) and the same text at `https://arxiv.org/html/2507.01172`. Dataset: `https://zenodo.org/records/12802440` (CC BY 4.0, DOI 10.5281/zenodo.12802440). Code: `https://github.com/mariosgly/guitarduets`.

**Claim check.** The 44.1 kHz 16-bit stereo export is on both the arXiv HTML and the Zenodo record. Confirmed. Duration is not consistent inside the authors’ own text. The abstract and the Zenodo record say about three hours. The paper body says 58.6 minutes of real audio plus 106 minutes of synthesized audio, 164.6 minutes in total (`https://arxiv.org/html/2507.01172`). Both sentences are theirs. Use 164.6 minutes when a number is required, and treat “about three hours” as the looser abstract wording. The authors write that the second guitar’s SDR often fell below 1 dB while the first guitar’s was higher, and that the guitars had similar average amplitude, so the gap is not an obvious loudness trick. One table row in the HTML (all of GuitarDuets real, GuitarDuets synthesized, and GuitarSet) shows G1 SDR 4.297 dB and G2 SDR 0.835 dB, with G2 SI-SDR −2.880 dB. Those figures are the authors’ table. **Unverified** as an independent replication. Zenodo and the GitHub README do not repeat the table.

**Input.** A mixture of two classical guitar recordings. Files are 44.1 kHz stereo. The separation net is Hybrid Transformer Demucs with two stereo outputs (`guitar1`, `guitar2`). The transcription side path, which is separate, resampled audio to 11 kHz mono. A single guitar stem is the right *kind* of input only when that stem really is two guitars mixed together. The published recordings are classical guitars in a treated room, plus a nylon sample library (Native Instruments Session Guitarist – Picked Nylon, named in the paper). This rock stem is a different instrument and a different mix.

**License, size, hash.** Dataset license CC BY 4.0, confirmed on Zenodo and on the arXiv abs page. Zenodo lists one archive, `GuitarDuets.zip`, 3.5 GB, MD5 `b4f03550a01f1dd35b9b3c258702b982`. No SHA-256 was on that record. The GitHub repo metadata showed **no license file**. The README says the tree contains Demucs code under MIT, that separation expects a checkpoint you pass on the command line, and that the joint transcription-separation network from the paper is not in the release. No pretrained public checkpoint, URL, or content hash was on that README or on the Zenodo record (the Zenodo object is the dataset). Shipping a new weight is **needs owner approval**. The dataset itself was not downloaded.

**Mac cost.** Inference of a Demucs-sized model is the same class of machine as today’s isolate job. Training was not measured. [uncertain] whether a training run fits in 16 GB.

**Eval.** Can be scored with `_si_sdr` only after someone writes two WAVs and ground truth. The current scorer will not call this model. On GuitarDuets’ own metric the paper uses SDR and SI-SDR. `mir_eval.separation.bss_eval_sources` would add SIR and SAR if the installed mir_eval still has it. The synthetic sine clips are the wrong test (register-split tones, not two classical guitars, and not this song).

**Fit.** **Needs owner approval** before any dataset download or any new checkpoint. Even then it must refuse centered similar-register overlap, because the locked decision forbids forcing that split, and the authors’ own G2 collapse is the same failure mode as a quiet second stem. A 400 Hz crossover remains withheld. Repetition stays off.

## 2. SpaIn-Net (pan-angle-conditioned two-guitar separation)

Petermann and Kim, “SpaIn-Net: Spatially-Informed Stereophonic Music Source Separation,” arXiv:2202.07523 (`https://arxiv.org/html/2202.07523`). Author page: `https://www.dariuspetermann.com/spain-net/`. Code: `https://github.com/darius522/spain-net` (MIT in the GitHub license field). A peer-reviewed venue was not on the pages opened. [uncertain] preprint only.

**Claim check.** The abstract’s “+1.8 dB SI-SDR” on Slakh-based simulations is on the arXiv HTML and on the author page. Those are the same authors, so the number is **unverified** as an independent result. The paper’s two-guitar task (4S2G) reports gains above 3 dB and 2.6 dB SI-SDR for the two guitars when the test angles are accurate, and says an uninformed baseline had guitar SIR around −2.3 dB and −3.2 dB. That detail was in the arXiv HTML only. **Unverified** beyond the paper.

**Input.** Stereo mixture plus a panning angle per source. The method’s point is that two guitars can be told apart when their pan positions differ. Sample rate was not copied from the pages opened. A stem with correlation 0.993, as reported in the brief, does not supply two pan angles.

**License, size, hash.** Code MIT, confirmed by the GitHub license field and the repo page. The README excerpt says the code was adapted from Asteroid and that refactoring was underway. No weight file, public weight URL, or content hash was on the pages opened. Slakh training audio was not licensed in this pass. **Needs owner approval** before any weight or dataset download.

**Mac cost.** Not measured. A trained X-UMX-sized model is an inference network, not a free STFT. Training cost was not measured.

**Eval.** Same as candidate 1: SI-SDR / SIR once WAVs and ground truth exist. The current scorer does not call it. Pan-conditioned gains do not apply to a centered stem.

**Fit.** **Blocked for this song**, because the brief’s stem has essentially no side energy and the method requires a pan angle. Eligible later only for a hard-panned or mild-panned clip where the current spatial path is already the right family, and only with a refuse rule for centered overlap. Not a reason to download weights now.

## 3. Three-layer BLSTM for two electric guitars

Yamanishi, Muramatsu, and Yoshida, “BLSTM-Based Music Source Separation Method for Separating Two Electric Guitar Parts,” IEEE GCCE 2025, Osaka, 23–26 September 2025, pages 1344–1346. DOI `https://doi.org/10.1109/GCCE65946.2025.11274787`. University record: `https://tus.elsevierpure.com/en/publications/blstm-based-music-source-separation-method-for-separating-two-ele/`.

**Claim check.** Both pages carry the same abstract: a 3-layer BLSTM, two electric guitar parts with different timbres, SDR −0.21 dB and 2.85 dB. The university page is the authors’ institution reposting the abstract. **Unverified** as an independent result. The full PDF was not opened (IEEE). No GitHub, checkpoint, sample rate, or channel count was found in a search for the authors plus “code” or “weights.”

**Input.** Unknown beyond “two electric guitar parts.” The abstract says the parts have different timbres. This stem’s brief describes one nearly mono guitar stem, not two clearly different guitars.

**License, size, hash.** No code, no weights, no public URL, no hash. The paper is IEEE-copyrighted. Nothing here can ship.

**Mac cost.** Unknown. A 3-layer BLSTM would be small if the weights existed. They do not.

**Eval.** Could be scored with SI-SDR or `bss_eval_sources` if outputs and ground truth existed. They do not. An author-reported −0.21 dB on one part is already a failed split.

**Fit.** **Blocked.** No license, no URL, no hash, and the reported SDR does not clear a useful bar. Do not pay for the PDF for this round unless the owner wants the missing method details. Ask before buying it.

## 4. Electric-guitar solo detector (Pati and Lerch)

Pati and Lerch, “A Dataset and Method for Electric Guitar Solo Detection in Rock Music,” AES International Conference on Semantic Audio, Erlangen, 22–24 June 2017. PDF: `https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf`. Project: `https://musicinformatics.gatech.edu/project/guitar-solo-detection/`. Code and annotations: `https://github.com/ashispati/GuitarSoloDetection`.

**Claim check.** The PDF states 60 full songs, about 355 minutes, solo defined as the guitar in the foreground, best macro-accuracy 78.6%, solo precision 63.3%, using spectral and temporal features plus predominant pitch and structure, then an SVM. The Georgia Tech page and the GitHub README confirm the paper, the 60-song annotation set, and that the repo holds annotations plus SVM code. The accuracy pair was read in the PDF only. **Unverified** as an independent replication. The GitHub README excerpt did not state a license.

**Input.** Full rock mixes, not a guitar-only stem. The detector’s job is “solo section versus the rest of the band.” On a stem that is already only guitar, “foreground versus the band” is gone. Sample rate was not copied from the PDF. The repo’s audio of commercial songs is not in the public annotation folder described by the README; the songs are copyrighted recordings. Do not download those recordings.

**License, size, hash.** No weights. The model is an SVM on features. Code license: **not stated** on the README excerpt. Annotations are times, not audio. No content hash.

**Mac cost.** Feature extraction plus an SVM is CPU-cheap on one song. Not timed.

**Eval.** This does not emit two WAVs. The scorer’s SI-SDR does not apply until something turns section times into audio. The right score is section timing against a human mark-up, which this repo does not automate. `mir_eval`’s separation metrics do not score a section label.

**Fit.** **Eligible as a listening aid, not as a splitter.** It must not force a split on centered simultaneous guitars. It must not become a 400 Hz cut. Useful only to propose *when* a solo might be, after a person checks the transfer to a guitar-only stem. That transfer was not tested in the paper.

## 5. Guitar playing-mode classifier (Foulon, Roy, Pachet)

Foulon, Roy, and Pachet, “Automatic Classification of Guitar Playing Modes,” CMMR 2013, published in *Sound, Music, and Motion*, Springer LNCS, pages 58–71, DOI `https://doi.org/10.1007/978-3-319-12976-1_4`. Author PDF: `https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf`. ACM record: `https://dl.acm.org/doi/abs/10.1007/978-3-319-12976-1_4`.

**Claim check.** The PDF and the ACM/Springer records agree on authors, year, and venue. The PDF describes three modes recorded separately (bass, chords, melody), four guitars, seven jazz standards, 84 files, about 1 h 39 min, 50 ms frames at 75% overlap, features YIN pitch, YIN inharmonicity, harmonic-to-noise ratio, and spectral spread. Confirmed as a description of that paper. Accuracy numbers were not copied in this pass. The PDF points at `http://flow-machines.com/mode_classification_sets`. That URL was not opened. Availability **unverified**.

**Input.** One guitar, one mode at a time, already isolated. It classifies a chunk. It does not separate a chunk where melody and chords sound together. Sample rate was not copied.

**License, size, hash.** No model weights, no hash, no public weight URL. The PDF does not grant a software license. Reimplementing the feature idea on top of librosa (ISC, `https://github.com/librosa/librosa/blob/main/LICENSE.md`) does not require their dataset.

**Mac cost.** A few features per frame on one stem. CPU. Not timed.

**Eval.** Same as candidate 4: labels, not WAVs. SI-SDR does not apply until a mask is built. A human listen has to decide whether a “melody” frame on this stem is actually the solo.

**Fit.** **Eligible as extra features inside the existing temporal path**, after the listen in the shortlist. It must not emit on centered simultaneous overlap, and it must not be implemented as a fixed 400 Hz split. The paper’s modes were recorded separately, so a mixed frame is outside the training setup.

## 6. Mid/side and center-channel extraction

Already in the product as `build_midside_pair` / `_center_mask`, with a side/mid RMS floor of 0.04.

Literature opened:

- Mid = (L+R)/2, side = (L−R)/2. A hard-panned sound remains in the mid at a lower level. Mikhail Naganov, “Finding the Best Stereo-to-LCR Upmixer,” August 2025, `https://mnaganov.github.io/2025/08/finding-best-stereo-to-lcr-upmixer.html`. He also describes STFT correlation center extract and musical noise from phase reconstruction.
- iZotope RX 11 Center Extract docs: the process is unavailable on mono files; Keep Center / Keep Sides need a stereo field. `https://docs.izotope.com/rx11/en/center-extract.html`.
- VirtualDub “center cut” (Avery Lee): frequency-domain center estimate, stereo required. `https://www.virtualdub.org/blog2/entry_102.html`.

**Claim check.** “Center extract does nothing useful on mono” is the iZotope documentation plus the definition Naganov gives for mid/side. Confirmed as a property of the method, not as a measurement of this song. The brief’s correlation of 0.993 is the reason it applies here.

**Input.** Stereo with real side energy. Mono, or L copied to R, has an empty side. Sample rate: whatever the file already is. No network.

**License, size, hash.** The product’s own code. iZotope RX is a paid commercial plugin; it is not a shippable library. VirtualDub’s algorithm text is a blog post, not a licensed library with a hash. No weights.

**Mac cost.** Negligible. Already running.

**Eval.** The scorer already records a `midside` method when that path emits. On this stem the side-ratio gate is the relevant check. SI-SDR on `hard_pan_example` flatters a left/right split of two sine tones and is the wrong picture for correlation 0.993.

**Fit.** **Blocked for this song** as a way to invent a second guitar. Eligible, and already shipped, when side energy clears 0.04 and the other gates pass. Forcing it on a centered pair is the locked failure.

## 7. Soft time-frequency mask and Wiener filtering

The product already applies a soft mask and reconstructs the second stream by subtraction (`stft_mask_render`).

Norbert (`https://github.com/sigsep/norbert`, MIT license file and README) implements a multichannel Wiener filter and `norbert.softmask`. It needs nonnegative spectrogram estimates for the sources. It does not invent those estimates. No weights. PyPI release noted in search: 0.2.1. File size of the package was not measured. CPU, one STFT plus a few iterations. Not timed.

An ideal ratio mask (each bin assigned by the ground-truth energy of the two sources) is an upper bound only when ground truth exists. `hard_pan_example` and `mild_pan_example` have that ground truth, and they are E5 versus D3. An oracle mask there mostly measures a crossover the product is locked not to ship. `centered_overlap` has no ground-truth files. The real song has none.

Demucs’s own `htdemucs.py` documents Wiener filtering via Open-Unmix as one spectrogram option (`https://github.com/facebookresearch/demucs/blob/main/demucs/htdemucs.py`). That is inside a model trained to emit instrument stems, not lead versus rhythm.

**Claim check.** Norbert’s role (Wiener given source spectrograms, MIT, no weights) is confirmed by the README and the LICENSE file. The ideal-mask ceiling on this song was not computed, because there is no ground truth.

**Input.** The guitar stem at its native rate, stereo or mono. Wiener on a mono stem cannot use inter-channel spatial covariance. The missing piece is the two source spectrograms.

**Fit.** **Eligible as the renderer once a mask exists.** **Blocked as a splitter by itself.** Do not add Norbert until a mask source beats the current subtraction renderer on a listen. The current renderer already sums back to the stem.

HPSS (harmonic/percussive) is the spectral pair the module already computes and refuses to emit as Lead/Rhythm (`lead_rhythm.py` module docstring and `SPECTRAL_*` comments). Librosa, which provides HPSS, is ISC. **Blocked** as a lead/rhythm label. Leave it diagnostic.

## 8. Pitch and melody assignment

Three primary texts were opened:

- Cano, Dittmar, and Schuller-style solo/accompaniment masking, “Efficient Implementation of a System for Solo and Accompaniment Separation in Polyphonic Music,” EUSIPCO 2012, `https://www.eurasip.org/Proceedings/Eusipco/Eusipco2012/Conference/papers/1569588731.pdf`. Pitch track, harmonic mask, soft mask, inverse STFT. Written for a solo instrument against accompaniment, not for two guitars in the same register.
- “Pitch-informed solo and accompaniment separation towards its use in music education applications,” EURASIP Journal on Advances in Signal Processing, 2014, `https://link.springer.com/article/10.1186/1687-6180-2014-23`. Same family: one predominant melody, binary then refined masks.
- Rafii, Duan, and Pardo, “Combining Rhythm-Based and Pitch-Based Methods for Background and Melody Separation,” `https://zafarrafii.com/Documents/Journals/Rafii-Duan-Pardo%20-%20Combining%20Rhythm-Based%20and%20Pitch-Based%20Methods%20for%20Background%20and%20Melody%20Separation%20-%202014.pdf`. Repeating background mask plus a predominant-pitch harmonic mask. The pitch path assumes the melody is the predominant harmonic part and varies more (vibrato) than the accompaniment.

**Claim check.** The method shape (F0, then a harmonic mask, mixture phase, inverse STFT) is in the 2012 PDF and the 2014 open article. Confirmed as a method description. No SDR number from those papers is repeated here, because this pass did not pull a figure that a second source also states. They do not claim a lead-versus-rhythm guitar result.

The product already runs pYIN on the guitar stem for the temporal decision (11025 Hz, 75–1400 Hz). basic-pitch is already a dependency (`pyproject.toml`, `basic-pitch[onnx]>=0.3.0`). Its license is Apache-2.0 (`https://github.com/spotify/basic-pitch/blob/main/LICENSE` and the repo license field). It transcribes notes, including pitch bend. It does not output two stems. Its ONNX file size and hash were not re-measured; the weights are the ones already installed with the package, not a new download.

**Input.** One stem, mono or stereo. The single-F0 assumption fails when the guitar plays a chord, and when two similar-register lines are simultaneous. That is the centered-twin case.

**License, size, hash.** No new weights if the mask is built with librosa pYIN or the basic-pitch already in the environment. No new hash required for that experiment. A newly trained transcription net would need owner approval.

**Mac cost.** pYIN on a 5-minute stem at 11025 Hz is the cost the temporal path already pays. Not re-timed.

**Eval.** SI-SDR against ground truth when both WAVs exist. On `hard_pan_example` a harmonic mask of the E5 partials will look like the locked 400 Hz split, because the “lead” sine is at 659 Hz and the “rhythm” sine is at 147 Hz. Do not use that score as a pass. On the real song, listen. `mir_eval` multipitch metrics could score a transcription; they do not score a stem split. This pass did not wire them.

**Fit.** **Eligible** only as a mask inside time ranges a person has already accepted as a single-line solo, with the second stream equal to stem minus mask, a level check (candidate 10), and a refuse when two similar pitches are both strong. **Blocked** as a whole-song splitter and **blocked** if implemented as a fixed crossover near 400 Hz.

## 9. Repetition (REPET and the in-repo mask)

Rafii and Pardo, “REpeating Pattern Extraction Technique (REPET): A Simple Method for Music/Voice Separation,” IEEE, PDF `https://zafarrafii.com/Documents/Journals/Rafii-Pardo%20-%20REpeating%20Pattern%20Extraction%20Technique%20(REPET)%20A%20Simple%20Method%20for%20Music-Voice%20Separation%20-%202013.pdf`. A later chapter by Rafii, Liutkus, and Pardo repeats the procedure: autocorrelation beat spectrum, median repeating model, soft time-frequency mask (`https://zafarrafii.com/Documents/Other/Rafii-Liutkus-Pardo%20-%20REPET%20for%20Background-Foreground%20Separation%20in%20Audio%20-%202014.pdf`). Code: `https://github.com/zafarrafii/REPET-Python`. The GitHub listing showed **no license**. Do not vendor that file.

The product’s own mask is `repetition_mask.py`. It returns None unless a stable period exists, both parts clear an RMS floor of 0.15, and the repeating part is more periodic than the varying part. The scorer turns it on only with `--allow-repetition`. Default env is off (`_repetition_env` in `score_lead_rhythm.py`). The comfort test for a looping riff is clip 3 in `eval/lead_rhythm/README.md`, and that README says a pass there does not allow a centered-twin split.

**Claim check.** The algorithm description is in the 2013 paper and the 2014 chapter. Confirmed. This pass did not re-run it on the song.

**Input.** One mixture. The 2014 chapter averages stereo channels when building the beat spectrum. The in-repo function takes the stem at any rate and analyzes at 11025 Hz. It does not need a second instrument class. It fails, by design, when nothing repeats.

**License, size, hash.** In-repo code, no weights, no hash. Upstream REPET-Python has no license on the listing. Use the in-repo function.

**Mac cost.** One song, CPU, STFT in 30 s blocks. Not timed. Well inside a 16 GB machine.

**Eval.** The scorer can run it (`--allow-repetition`) and will record method `repetition` if the engine emits. SI-SDR only if ground-truth WAVs exist. This song has none. The README’s listen is the judge. Also apply the level-ratio check: a “varying” part that is ~19 dB down (brief) is a residual, not a lead.

**Fit.** **Needs owner approval to run the flag once on this song.** **Blocked as a default.** The lock stays: off unless explicitly enabled. A listen that sounds good still must not split centered simultaneous guitars.

## 10. Loudness and level balance

The failure in the brief is a level failure as much as a label failure: lead about 19 dB quieter than rhythm.

What is already in the repo:

- `_rms` in `lead_rhythm.py` and `repetition_mask.py`.
- `_si_sdr` in the scorer: 10 log10 of target energy over error energy after one scale factor. It is not a loudness meter, and it needs ground truth.
- `TEMPORAL_ACTIVE_DB = -35.0` is an activity gate, not a lead-versus-rhythm balance gate.

What was checked outside the repo:

- pyloudnorm implements ITU-R BS.1770-4 integrated loudness (`https://github.com/csteinmetz1/pyloudnorm/`, MIT LICENSE file and README). The ITU recommendation text was not opened. The library’s claim to implement BS.1770-4 is the README plus the AES citation in that README (Steinmetz and Reiss, 150th AES Convention, 2021). **Unverified** against the ITU document. No weights. Not a current dependency. Do not add it until a numpy RMS ratio has been looked at.
- `mir_eval.separation.bss_eval_sources` SDR/SIR/SAR, MIT, deprecated as above. SIR is the interference ratio, not a loudness ratio. A quiet residual can still get a confusing SI-SDR because SI-SDR scales the estimate before scoring. That is why a level ratio has to be reported beside SI-SDR.

**Input.** The two emitted WAVs, or the stem alone. Mono or stereo. Any sample rate `soundfile` already reads.

**Fit.** **Eligible.** A balance check does not split anything. It can only refuse a split the engine already wants to write. It does not violate the centered-twin rule, the 400 Hz rule, or the repetition rule. The numeric cutoff is an open listen question. Do not hard-code “19 dB” from the brief; that number was not re-measured.

## 11. Benchmarks (datasets, not splitters)

### MUSDB18

`https://sigsep.github.io/datasets/musdb.html` and `https://zenodo.org/records/1117372`. 150 full tracks, stereo, 44.1 kHz. Stems: drums, bass, other, vocals. Guitar is inside “other” when it is present at all. Zenodo: educational use, not commercial, without permission of the rights holders. MedleyDB tracks inside it are CC BY-NC-SA. Confirmed on both pages.

**Fit.** **Blocked** as training data for a public desktop model (non-commercial). **Blocked** as a lead-versus-rhythm test (no lead guitar class, no rhythm guitar class).

### MoisesDB

Pereira et al. description, arXiv `https://arxiv.org/abs/2307.15913`. 240 tracks, 45 artists, over 14 hours, twelve genres. Guitar stem tracks are Acoustic Guitar, Clean Electric Guitar, and Distorted Electric Guitar. The paper text says the dataset is free for non-commercial research. GitHub `https://github.com/moises-ai/moises-db` states CC BY-NC-SA 4.0, and the LICENSE file matches. Confirmed.

**Fit.** **Blocked** for training a model that ships in this desktop product (non-commercial, share-alike). The labels are timbre, not lead versus rhythm. Individual raw tracks might be mixed into a synthetic two-guitar stem, but that use is still under CC BY-NC-SA. Do not download it for this product unless the owner accepts that limit. Ask first.

### GuitarSet

Xi, Bittner, Pauwels, Ye, and Bello, ISMIR 2018, pages 453–460. Paper PDF: `https://archives.ismir.net/ismir2018/paper/000188.pdf`. Zenodo `https://zenodo.org/records/3371780`, DOI 10.5281/zenodo.3371780, CC BY 4.0. The listing returned in search showed “Files (8.2 GB)”, `annotation.zip` 39.1 MB with an md5, and `audio_hex-pickup_debleeded.zip` 3.6 GB with an md5. SHA-256 was not on that listing. GitHub `https://github.com/marl/GuitarSet` is MIT for the **code**, which is a different license from the audio.

The ISMIR paper says six players each played 30 excerpts, about 30 seconds, just over 3 hours in total, on one acoustic guitar with a hexaphonic pickup plus a Neumann U87. Players comped, and then soloed over their own comping. The project page says the same shape: comping recorded first, soloing later, 360 excerpts (`https://guitarset.weebly.com/`). Annotation names on the Zenodo listing include `*_comp.jams` and `*_solo.jams`. Those are two versions of one player, not two guitarists in one mix. The GuitarDuets paper builds mixtures by adding comping and solo excerpts. A sample rate of 44.1 kHz is stated on the Hugging Face mirror `https://huggingface.co/datasets/jhartquist/guitarset`. The ISMIR PDF text opened here does not contain a sample-rate sentence, so 44.1 kHz is **one source**.

**Fit.** **Eligible as training or test audio** under CC BY 4.0, with attribution, after the owner approves the download (the Zenodo listing shows on the order of 8.2 GB). It is not a ready lead/rhythm model. Hexaphonic channels are the six strings. Grouping high strings against low strings would be a register split, which stays withheld. A model trained here still needs a public URL and a SHA-256 before it can ship, and it still must refuse centered similar-register overlap.

### IDMT-SMT-GUITAR

Fraunhofer’s dataset page, `https://www.idmt.fraunhofer.de/en/publications/datasets/guitar.html`, states CC BY-NC-ND 4.0, mono WAV, 44100 Hz, seven guitars, and four subsets: playing techniques (about 4700 note events), isolated notes, five short pieces, and 64 short pieces for chords and rhythm-style. Zenodo `https://zenodo.org/records/7544110` repeats the 44100 Hz description and lists `IDMT-SMT-GUITAR_V2.zip`, 1.3 GB, MD5 `06796e08731bccffaed6ae59361486e4`. No SHA-256. The labels are technique, chord, and texture (monophonic or polyphonic), not lead versus rhythm.

**Fit.** **Blocked** for a shipped product. Non-commercial, and NoDerivatives forbids sharing an adapted copy. It does not label lead and rhythm. Not downloaded.

---

## 12. DUET (two mixtures, attenuation and delay)

Origin: Jourjine, Rickard, and Yılmaz, “Blind separation of disjoint orthogonal signals: demixing N sources from 2 mixtures,” ICASSP 2000. Yılmaz’s publication list calls that paper the origin of DUET (`https://personal.math.ubc.ca/~oyilmaz/publications.html`). The follow-up used here is Yılmaz and Rickard, “Blind Separation of Speech Mixtures via Time-Frequency Masking,” IEEE Transactions on Signal Processing, 2004, DOI `https://doi.org/10.1109/tsp.2004.828896`. Author PDF: `https://www.ee.columbia.edu/~dpwe/papers/YilR02-bsstfm.pdf`. The ICASSP preprint is `https://personal.math.ubc.ca/~oyilmaz/preprints/icassp_bss1.pdf`.

**Claim check.** Both the 2004 abstract and the PDF say the same thing: perfect demixing by a binary mask needs W-disjoint orthogonality (the windowed Fourier supports do not overlap); finding those masks from **one** mixture is an open problem; with **two** anechoic mixtures the method clusters relative attenuation and delay and builds the masks. Confirmed as the authors’ statement in the abstract and the paper. Speech SDR figures in the paper were not copied. No independent replication was opened.

**Input.** Two channels that differ by attenuation and delay. A stem with L copied to R, which is what correlation 0.993 implies, puts every bin in one cluster at attenuation 1 and delay 0. Sample rate is whatever the file uses. No network.

**License, size, hash.** No code release was opened, no weights, no hash. The method is a few FFTs. Reimplementing it does not require a download.

**Mac cost.** One song, CPU. Not timed.

**Eval.** SI-SDR where ground truth exists. On `hard_pan_example` the two sines are already on opposite channels, so a pan mask can separate them without DUET, and they are also on opposite sides of 400 Hz. On this song there is no ground truth.

**Fit.** **Blocked for this song.** The 2004 paper’s own limit is the one-mixture case, and this stem is that case. Eligible only when the two channels actually differ, which the existing spatial path already covers with a soft pan mask. It must not be used to force a centered-twin split.

## 13. Six-string Wave-U-Net (not lead versus rhythm)

Bastas, Katsouros, and Maragos, “Separate and Transcribe: Deep Guitar String Separation and its Application for Tablature Transcription Enhancement,” IEEE/ACM Transactions on Audio, Speech, and Language Processing, 2025, DOI `https://doi.org/10.1109/taslpro.2025.3614466`. PDF: `https://robotics.ntua.gr/wp-content/uploads/sites/2/2025_Bastas_Deep-Guitar-StringSeparation-TablatureTranscription_TASLP_final.pdf`. Code: `https://github.com/gbastas/deep-guitar-separation` (MIT on the GitHub license field). Demos: `https://gbastas.github.io/separate-and-transcribe-vis/`.

**Claim check.** The abstract on the DOI page and the PDF agree: the targets are the six strings, the model is a multi-channel Wave-U-Net, training uses hexaphonic recordings or synthesized string targets (GS-Aux from GuitarSet, ADGP from DadaGP), and the network sees mono audio at 44.1 kHz in segments of 97,961 samples (about 2.22 s). The PDF says training used an NVIDIA GeForce RTX 2080 Ti. The README expects you to train and then load `best_checkpoint`. No published weight URL or hash. Confirmed as a string separator. No lead-versus-rhythm claim was in the abstract.

**Input.** One guitar recording, mono, 44.1 kHz. It can run on a single stem. The outputs are six strings, not Lead and Rhythm.

**License, size, hash.** Code MIT. No checkpoint file size, because no checkpoint is published. GuitarSet audio, if used for training, is the CC BY download above.

**Mac cost.** Inference of a Wave-U-Net on one song was not measured. Training in the paper used a discrete GPU. [uncertain] whether training fits in 16 GB.

**Eval.** The paper’s metric is string separation, then tablature. The lead/rhythm scorer does not know about six strings. SI-SDR against a lead and a rhythm ground truth would require someone to sum strings into two roles first, which is a new labeling decision.

**Fit.** **Blocked as a lead/rhythm method.** Six strings are not two musical roles. Summing the higher strings into “lead” and the lower strings into “rhythm” is a register split and stays withheld. No weights to ship.

## 14. AudioSep text query

Liu and coauthors, “Separate Anything You Describe.” Code: `https://github.com/Audio-AGI/AudioSep/` (MIT LICENSE file). The README says inference resamples to 32 kHz, STFT window 2048, hop 320, and loads `checkpoint/audiosep_base_4M_steps.ckpt`. That file is published at `https://huggingface.co/spaces/Audio-AGI/AudioSep/blob/main/checkpoint/audiosep_base_4M_steps.ckpt`: the page states 1.26 GB and SHA-256 `f8cda01bfd0ebd141eef45d41db7a3ada23a56568465840d3cff04b8010ce82c`. This pass did not download it and did not recompute the hash. A different DCASE 2024 baseline checkpoint, 16 kHz, is CC BY 4.0, 1.2 GB, MD5 `20b366aea37204f7da292d21f1fce814` (`https://zenodo.org/records/10887460`). That is not the 32 kHz checkpoint.

**Claim check.** The README and the Hugging Face file page agree that a checkpoint exists, with that size and hash on the file page. **Unverified** that a text query “lead guitar” versus “rhythm guitar” splits one guitar stem. No such experiment was in the pages opened. The training-data license for the 4M-step checkpoint was not traced past the MIT code license. [uncertain] whether those weights may ship in a desktop product. The DCASE baseline’s CC BY grant does not transfer to the other file.

**Input.** One mixture plus a text description. Mono or stereo; the code resamples to 32 kHz. Two queries do not guarantee two signals that sum back to the stem.

**Mac cost.** Not measured. A 1.26 GB checkpoint plus the CLAP/text tower is a GPU-leaning model. The README’s example uses CUDA when it is present. [uncertain] on a 16 GB Mac.

**Eval.** SI-SDR only with ground truth, which this song lacks. The current scorer cannot call it.

**Fit.** **Needs owner approval before the download.** Even with a yes, it is not in the shortlist: there is no published result on two guitars in one stem, and the locked centered-twin case would still have to be refused. Do not call the API or the checkpoint in this round.

## 15. Banquet query-by-example

Watcharasupat and Lerch, “A Stem-Agnostic Single-Decoder System for Music Source Separation Beyond Four Stems,” arXiv `https://arxiv.org/abs/2406.18747`. Code: `https://github.com/kwatcharasupat/query-bandit` (MIT). Weights: `https://zenodo.org/records/13694558`, CC BY-NC-SA 4.0. The record lists `ev-pre-aug.ckpt` at 645.5 MB, MD5 `4dfb91d6d27c2dfd4992a15070915541`, among other checkpoints, 8.7 GB for the whole deposit. No SHA-256 on the listing. The README says 24.9 M parameters, that a guitar query clip can extract guitar, and that batch size 12 usually fits on an RTX 4090. The same README says it beat 6-stem HT-Demucs on guitar and piano on MoisesDB. That comparison is the authors’ claim. **Unverified** as an independent result. MoisesDB’s guitar classes are acoustic, clean electric, and distorted electric, not lead and rhythm (candidate 11).

**Input.** A full mix plus an example recording of the target instrument. It returns one stem. It does not return a lead file and a rhythm file that sum to a guitar stem.

**Mac cost.** Not measured. The published batch note is for an RTX 4090, not a 16 GB Mac.

**Fit.** **Blocked for shipping.** The weights are non-commercial and share-alike, and using them requires a download this task forbids until the owner agrees. **Blocked as a lead/rhythm splitter** even in a private test: the query picks an instrument class. Two queries named “lead” and “rhythm” are not a published experiment, and `eval/lead_rhythm/RESEARCH.md` already marked that idea uncertain. Ask before any download. It is not shortlist item 5.

---

## Ranked shortlist

At most five. Each one is something to do next. None of them reverses a locked decision.

### 1. Level ratio on the forced split (eligible)

Measure RMS of the lead file against RMS of the rhythm file for the `prefer_split` outputs of this song, in dB. Numpy is already in the environment. Do not add pyloudnorm yet.

Next step: one offline measurement on the existing WAVs, plus the same ratio on `hard_pan_example` and `mild_pan_example` so a true two-part clip has a comparison number. If one part is far quieter, treat that emit as a failed split and keep one Guitar track. The cutoff is chosen after the listen in the open questions, not copied from the brief’s “about 19 dB.”

Judge with that dB ratio. SI-SDR does not apply to the song (no ground truth). SI-SDR on the sine clips is only a plumbing check.

### 2. Listen to the temporal path’s own sections (eligible)

The brief says R² 0.30 and about 13 s of lead. The code refuses below 0.7 and also refuses a lead section that is not a clear single-note line.

Next step: open the diagnostics JSON for this run (`r2`, lead seconds, segment times) and listen to those seconds against the rest of the stem. Do not lower `TEMPORAL_R2_MIN`. If the 13 s is not a solo, the detector is right to refuse and the work stops at the level gate. If it is a solo and the features missed the rest of it, add Foulon-style frame features (harmonic-to-noise, spectral spread, the pYIN the file already has) inside `analyze_temporal_roles`, still requiring R² and the single-note check.

Judge by ear. There is no ground-truth timeline in the repo for this song.

### 3. Harmonic mask only where step 2 found a real solo (eligible)

Build a soft mask on the partials of one predominant F0 (the 2012 / 2014 method), render with the existing `stft_mask_render` (sum-to-one), and only inside the time range a person marked as a single line. Run the level-ratio check from step 1. Refuse the mask where two close pitches are both strong, and refuse a fixed split at 400 Hz.

Next step: a local script on this stem after the listen, not a change to the default emit. Judge by ear. Do not promote it because `hard_pan_example` SI-SDR went up; that clip is E5 versus D3.

### 4. One opt-in repetition listen (needs owner approval)

The mask already exists and already stays off.

Next step: only if the owner says to run it, call the scorer or the engine once with repetition allowed on this guitar stem, listen, and leave the default off. Pass condition is the one already written for comfort-test clip 3 in `eval/lead_rhythm/README.md`: the loop and the line are easier to practice, and neither file is mostly clicks or a near-silent residual (use the level ratio). A pass does not allow a centered-twin split.

No new dependency, no weight, no hash.

### 5. Two-guitar Demucs in the GuitarDuets setup (needs owner approval)

Do not download the dataset or any checkpoint until the owner agrees. Zenodo’s file is the audio, `GuitarDuets.zip`, 3.5 GB, MD5 `b4f03550a01f1dd35b9b3c258702b982`. There is no public pretrained file to hash. The GitHub tree has no license file; train with the MIT Demucs code already in the product, not by vendoring that tree.

Next step, only after a yes: train with the MIT Demucs code the project already depends on, on GuitarDuets audio (CC BY 4.0), not on MUSDB or MoisesDB. Put the checkpoint at a public URL with a SHA-256 before anyone talks about shipping it. Evaluate SI-SDR on a GuitarDuets test track **and** on a mono sum of the two guitars. Stop if the second guitar collapses the way the paper’s G2 numbers do (author-reported SDR often under 1 dB). Then, and only then, listen on this rock stem. Domain gap: their audio is classical guitar, including a nylon library, not a distorted or clean electric part inside a Japanese rock mix.

This candidate does not get to force a split on centered similar-register guitars.

---

## Ruled out

- **Lowering the 0.7 R² gate, or turning `prefer_split` into “always write two files,”** so this song emits more often. The brief’s emit is already a quiet, poorly labeled pair. Recall is not the quality metric (`score_lead_rhythm.py` gate text).
- **400 Hz register cut** as Lead/Rhythm. Locked, and already withheld in code.
- **Forcing a split on two centered, similar-register guitars.** Locked.
- **Mid/side or center-cut on this stem.** Correlation in the brief is 0.993. iZotope’s own docs say center extract does not apply to mono. The product’s side/mid floor is 0.04.
- **SpaIn-Net for this stem.** It needs a pan angle. No weights with a hash were found.
- **Yamanishi BLSTM.** Abstract-only SDR down to −0.21 dB, no code, no weights, no hash, IEEE paper not fully opened.
- **HPSS as Lead/Rhythm.** Already diagnostic-only in `lead_rhythm.py`.
- **MUSDB18 and MoisesDB as lead/rhythm benchmarks or as training sets for a shipped model.** Wrong labels (no lead/rhythm roles). Non-commercial licenses. Ask before any download if someone still wants them for a private experiment.
- **Official Demucs checkpoints as a lead/rhythm model.** They do not have those outputs. Maintainer: weights are research-use, not MIT (`demucs` issues 327 and 384). No new download.
- **Community BS-RoFormer / UVR guitar weights.** This pass did not find a lead-versus-rhythm checkpoint with a license, a public URL, and a content hash. A third-party notes file that quotes hashes was not treated as the weight’s own model card. Not a candidate.
- **iZotope RX Center Extract.** Commercial plugin. Docs used only to confirm the mono limitation.
- **LALAL.AI API.** Paid. The pricing page lists paid plans, and API access is on the Pro plan (`https://www.lalal.ai/pricing/`, `https://www.lalal.ai/api/`). Cloud service. Out of scope for this local app.
- **Moises / Music.ai stem API.** Paid cloud API. A legacy developer page lists stem separation and a per-minute price (`https://developer-legacy-stage.moises.ai/`). An aggregator says it transcribed `music.ai/pricing` on 7 October 2026 (`https://apis.io/plans/moises/moises-plans-pricing/`). The live provider pricing page was not opened, so the exact current rate is **unverified**. The service is still a paid API. Out of scope.
- **Vendoring `REPET-Python` or the GuitarDuets GitHub tree.** No license file on either listing. Reimplement from the papers, or use the in-repo repetition mask and the MIT Demucs code.
- **IDMT-SMT-GUITAR.** CC BY-NC-ND 4.0 on the Fraunhofer page. Technique and chord labels, not lead versus rhythm. Section 11.
- **DUET on this stem.** The 2004 paper says a blind mask from one mixture is an open problem. L and R are effectively one mixture here. Section 12.
- **Six-string Wave-U-Net as Lead/Rhythm.** It separates strings. Folding them into high versus low is the withheld register cut. No published checkpoint. Section 13.
- **AudioSep “lead guitar” / “rhythm guitar” queries.** A 1.26 GB checkpoint and a SHA-256 are public. No published result shows those two queries partition one guitar stem. Download only after a yes. Not a shortlist item. Section 14.
- **Banquet guitar query.** Code is MIT. Weights are CC BY-NC-SA, so they do not ship. The query extracts one instrument class from a mix, which this pipeline already did in stage 1. Section 15.

## Open questions for a human listen

1. On this stem, can a person hear two guitar parts at all, or one guitar that the forced split carved into a loud file and a quiet file?
2. Is the brief’s ~13 s region actually a solo, a fill, or a feature error? Listen to that span and to a chorus.
3. After a corrected section mark, is the line a single pitch (a harmonic mask is worth trying) or a chord (a single-F0 mask will punch a hole in the chord)?
4. Does a riff loop under a changing line? That is the only reason to run the repetition flag, and only with an explicit yes.
5. What level gap, in dB RMS or LUFS, makes an emitted “lead” useless for practice? Decide on this song and on one hard-panned real multitrack if one is available. Do not decide it on the 2-second E5-versus-D3 sines.
6. If two guitars are audible and both sit in the center in a similar register, the correct product result is still one Guitar track. The listen should confirm that sentence, not look for a model that overrides it.

## Sources checked

Papers and docs opened or returned in full enough to cite:

- `https://arxiv.org/html/2507.01172` and `https://arxiv.org/abs/2507.01172`
- `https://zenodo.org/records/12802440`
- `https://github.com/mariosgly/guitarduets`
- `https://arxiv.org/html/2202.07523`
- `https://www.dariuspetermann.com/spain-net/`
- `https://github.com/darius522/spain-net`
- `https://doi.org/10.1109/GCCE65946.2025.11274787`
- `https://tus.elsevierpure.com/en/publications/blstm-based-music-source-separation-method-for-separating-two-ele/`
- Pati and Lerch PDF on `musicinformatics.gatech.edu` (path in candidate 4)
- `https://github.com/ashispati/GuitarSoloDetection`
- Foulon PDF on `francoispachet.fr` (path in candidate 5)
- `https://doi.org/10.1007/978-3-319-12976-1_4`
- Rafii and Pardo 2013 REPET PDF; Rafii, Liutkus, and Pardo 2014 chapter; Rafii, Duan, and Pardo 2014 pitch-plus-rhythm PDF (zafarrafii.com paths above)
- `https://github.com/zafarrafii/REPET-Python`
- EUSIPCO 2012 solo/accompaniment PDF (eurasip.org path above)
- `https://link.springer.com/article/10.1186/1687-6180-2014-23`
- `https://github.com/sigsep/norbert` and its LICENSE
- `https://sigsep.github.io/datasets/musdb.html`
- `https://zenodo.org/records/1117372`
- `https://arxiv.org/abs/2307.15913`
- `https://github.com/moises-ai/moises-db` and its LICENSE
- `https://zenodo.org/records/3371780`
- `https://github.com/marl/GuitarSet` LICENSE (MIT code)
- `https://github.com/librosa/librosa/blob/main/LICENSE.md`
- `https://github.com/spotify/basic-pitch` and its LICENSE
- `https://github.com/facebookresearch/demucs/blob/main/LICENSE`
- `https://github.com/facebookresearch/demucs/issues/327` and `issues/384`
- `https://github.com/csteinmetz1/pyloudnorm/` and its LICENSE
- `https://mir-eval.readthedocs.io/stable/api/separation.html`
- `https://github.com/mir-evaluation/mir_eval/blob/main/LICENSE.txt`
- `https://mnaganov.github.io/2025/08/finding-best-stereo-to-lcr-upmixer.html`
- `https://docs.izotope.com/rx11/en/center-extract.html`
- `https://www.virtualdub.org/blog2/entry_102.html`
- `https://www.lalal.ai/pricing/` and `https://www.lalal.ai/api/`
- `https://developer-legacy-stage.moises.ai/`
- `https://apis.io/plans/moises/moises-plans-pricing/`
- `https://arxiv.org/html/1811.02508` and `https://www.jonathanleroux.org/pdf/LeRoux2019ICASSP05sdr.pdf`
- `https://doi.org/10.1109/tsp.2004.828896` and `https://www.ee.columbia.edu/~dpwe/papers/YilR02-bsstfm.pdf`
- `https://personal.math.ubc.ca/~oyilmaz/preprints/icassp_bss1.pdf`
- `https://personal.math.ubc.ca/~oyilmaz/publications.html`
- `https://archives.ismir.net/ismir2018/paper/000188.pdf`
- `https://guitarset.weebly.com/`
- `https://huggingface.co/datasets/jhartquist/guitarset` (44.1 kHz claim, single source)
- `https://www.idmt.fraunhofer.de/en/publications/datasets/guitar.html`
- `https://zenodo.org/records/7544110`
- `https://doi.org/10.1109/taslpro.2025.3614466`
- `https://robotics.ntua.gr/wp-content/uploads/sites/2/2025_Bastas_Deep-Guitar-StringSeparation-TablatureTranscription_TASLP_final.pdf`
- `https://github.com/gbastas/deep-guitar-separation`
- `https://github.com/Audio-AGI/AudioSep/` and its LICENSE
- `https://huggingface.co/spaces/Audio-AGI/AudioSep/blob/main/checkpoint/audiosep_base_4M_steps.ckpt` (size and SHA-256 as stated on the page; file not downloaded)
- `https://zenodo.org/records/10887460` (DCASE AudioSep baseline, CC BY 4.0; a different checkpoint)
- `https://github.com/kwatcharasupat/query-bandit`
- `https://zenodo.org/records/13694558` (Banquet weights, CC BY-NC-SA 4.0)
- `https://arxiv.org/abs/2406.18747`

Local files read:

- `src/audio_to_tab/lead_rhythm.py` (header, emit modes, render constants, temporal gate)
- `src/audio_to_tab/repetition_mask.py` (header and constants)
- `eval/lead_rhythm/score_lead_rhythm.py`
- `eval/lead_rhythm/make_synthetic_clips.py` (clip definitions through `double_track_wide`)
- `eval/lead_rhythm/README.md` (stage-2 comfort test and thresholds)
- `eval/lead_rhythm/RESEARCH.md` (older local note)
- `pyproject.toml` (basic-pitch and mir_eval extras)

## Sources not accessed

- X. Two attempts. The search tool is not available for this account. No posts were read.
- IEEE GCCE 2025 full PDF for the BLSTM paper. Abstract only, via the DOI page and the Tokyo University of Science record.
- J-GLOBAL / JDream full text for that paper (the J-GLOBAL page said the summary was not on the free record).
- Springer paywall for Foulon. The author PDF was used instead. ACM abstract page was opened only for the citation.
- `http://flow-machines.com/mode_classification_sets` (linked from the Foulon PDF). Not requested.
- ITU-R BS.1770-4 itself. pyloudnorm’s README claims that standard.
- `music.ai/pricing` as the live Moises price page. Only a legacy developer page and an aggregator were opened.
- GuitarDuets pretrained checkpoint. The README describes training. The Zenodo record is a 3.5 GB dataset zip, not a model file.
- SpaIn-Net weight files. Not linked from the README excerpt.
- Pati commercial-song audio. Not in the public annotation tree described by the README, and not something to fetch.
- MUSDB18, MoisesDB, GuitarSet, IDMT-SMT-GUITAR, GuitarDuets, Banquet, and AudioSep **files**. Licenses, sizes, and published hashes were read. Nothing was downloaded, so no hash was recomputed locally.
- The training-data license behind `audiosep_base_4M_steps.ckpt`, beyond the MIT code license and the separate CC BY DCASE baseline.
- DadaGP’s license. It is a source of the ADGP string-separation set in section 13 and was not opened.

## Ask before going further

These need a yes before anyone downloads or calls them. The first two are the ones that unblock the shortlist. The rest stay blocked for a shipped build even after a private experiment.

1. GuitarDuets audio, CC BY 4.0, `GuitarDuets.zip` 3.5 GB, MD5 on the Zenodo record, no SHA-256, no pretrained checkpoint. Required before shortlist item 5.
2. Running the repetition flag on this song. Shortlist item 4. Default stays off until that yes.
3. GuitarSet audio, CC BY 4.0, listing on the order of 8.2 GB. Optional data. Not needed for the first four shortlist steps.
4. AudioSep `audiosep_base_4M_steps.ckpt`, 1.26 GB, SHA-256 published on the Hugging Face file page, not recomputed here. A download is a listen experiment only. It is not evidence that the queries split this stem.
5. Banquet weights on Zenodo record 13694558. CC BY-NC-SA. They do not ship in this product.
6. MoisesDB (CC BY-NC-SA) and MUSDB18 (non-commercial). Blocked for a shipped model.
7. LALAL.AI and the Moises/Music.ai stem API. Paid cloud APIs. They stay out unless the owner explicitly wants a paid comparison.
8. The IEEE PDF for the 2025 BLSTM paper. Not needed for the shortlist. Buy it only if the missing sample rate and architecture details become important.
