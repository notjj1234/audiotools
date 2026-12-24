# Papers after July 2025 on two-guitar and same-instrument separation

Window checked: 1 July 2025 through 8 December 2026, plus any 2024–mid-2025 electric-guitar duet the prior pass might have missed. Today’s arXiv API clock in the responses below is 2026-12-08. Established results (GuitarDuets arXiv 2507.01172, Yamanishi et al. GCCE 2025, Foulon 2013, Pati & Lerch 2017, unsupervised NMF SIR near 0 dB) were not re-litigated. GuitarDuets HTML was re-opened only to check for a contradiction; none was found. The second classical guitar is still reported near or under 1 dB SDR on the real leakage-free test set. — [GuitarDuets HTML](https://arxiv.org/html/2507.01172)

## What did ISMIR 2025, ICASSP 2026, DAFx 2025, DAFx 2026, WASPAA 2025, and Interspeech 2025/2026 publish on same-instrument separation, guitar separation, or solo-versus-accompaniment?

### Takeaway
None of those six venues published a two-electric-guitar waveform separator with SDR for both parts. The only same-instrument waveform result opened in the window is a string-quartet paper that needs a known seat index. Guitar work at these venues is either one guitar-versus-the-rest stem, a strum timeline, or a listening study whose “duet” task is chamber or choral, not lead versus rhythm guitar.

### Cited Findings

#### ISMIR 2025 (Daejeon, 21–25 September 2025) — proceedings online

The official paper list is online. Separation and guitar titles on that list are below. Full-proceedings PDF: [Zenodo 17717337](https://zenodo.org/records/17717337). Title list: [ISMIR 2025](https://ismir.net/conferences/ismir-2025/).

- **Sarkar, Moomijan, Woods, Benetos, Sandler, “Perceptual Errors in Music Source Separation: looking beyond SDR averages,” pp. 839–846.** Listening study, not a new separator. Three tasks: 6-stem (vocals, bass, drums, keys, guitars, other), lead-versus-backing **vocals**, and **duet** separation. The duet task uses URMP chamber-ensemble duets and the Bach Chorales and Barbershop Quartet dataset, with a Dual-path Transformer Network and permutation-invariant training. The 6-stem guitar target “includes both electric and acoustic guitar stems,” so it does not split two guitars. Output of the systems under test is waveforms; this paper itself reports listener ratings against SDR, not a new guitar SDR table. Zenodo HTML of the paper was opened through the start of §3.3 (p. 840). The results tables were **not opened** (direct PDF fetch returned 404). — [Zenodo record, HTML includes paper text](https://zenodo.org/records/17706608); program abstract [poster 221](https://ismir2025program.ismir.net/poster_221.html)
- **Wen, Kim, Smaragdis, “User-Guided Generative Source Separation,” pp. 821–829 (GuideSep).** Diffusion separator conditioned on a time-aligned waveform mimic (hum or play the target) plus optional mel-spectrogram masks. Output is a waveform. Code and demo claimed at https://yutongwen.github.io/GuideSep/. Program page and reviews opened; **PDF not opened**, so no SDR numbers are copied here. The cue is a performance of the target line, which this app does not have. — [ISMIR 2025 program page](https://ismir2025program.ismir.net/poster_147.html)
- Other separation titles on the same list, abstracts not opened as PDFs: Namballa, Roginska, Fuentes, “Do Music Source Separation Models Preserve Spatial Information in Binaural Audio?” pp. 671–678; Kim et al., “Joint Object Detection and Sound Source Separation,” pp. 813–820 (visual cue); Plaja-Roglans, Serra, Rocamora, “Singing Voice Separation From Carnatic Music Mixtures…” pp. 830–838 (vocals; ignored). Guitar titles that are not separators: GOAT tablature dataset pp. 655–662; strumming-direction transcription pp. 477–483; rhythm-guitar learning pp. 296–302. — [ISMIR 2025 paper list](https://ismir.net/conferences/ismir-2025/)

#### ICASSP 2026 (Barcelona, 4–8 May 2026) — program online; most PDFs not opened

Music session AASP-P5 (5 May 2026) and oral AASP-L8 were opened as program pages. No title is a two-guitar separator. — [AASP-P5 session](https://cmsworkshops.com/ICASSP2026/view_session.php?SessionID=1308)

- **Watcharasupat and Lerch, “Separate This, and All of These Things Around It: Music Source Separation via Hyperellipsoidal Queries.”** arXiv submitted 27 January 2025 (before this window); IEEE version dated 21 April 2026. Output is a waveform of whatever sources fall inside a query hyperellipsoid in an embedding space. Test set is MoisesDB. Metric is SNR, not SDR/SI-SDR. Single-source, clip-wise median SNR with the query centered on the target embedding (an oracle centroid): distorted electric guitar **4.0 dB**, clean electric guitar **2.3 dB**, acoustic guitar **2.8 dB**, bass guitar **10.5 dB**. These are class-versus-rest scores, not two guitars in one mixture scored separately. The reported single-source protocol needs that embedding centroid. Banquet code (the 2024 predecessor) is at https://github.com/kwatcharasupat/query-bandit; a separate weight release for this 2026 paper was **not found**. HTML opened. — [arXiv HTML](https://arxiv.org/html/2501.16171); [IEEE DOI](https://doi.org/10.1109/icassp55912.2026.11462687)
- **Chen et al., “MC-MRX: Reference- and MIDI-Guided Music Source Extraction with Contrastive Learning.”** Program entry only. **PDF not opened.** The title requires a reference and MIDI, cues this app does not have. No guitar numbers on the program page. — [program entry](https://www.cmsworkshops.com/ICASSP2026/view_paper.php?PaperNum=13260&bare=1)
- Other AASP-P5 titles opened only as program lines, not PDFs: Diff-VS (vocals; ignored); Gui et al., “Towards Blind Data Cleaning: A Case Study in Music Source Separation” (Sony AI); Torres, Peeters, Richard, “The Inverse Drum Machine” (drums; ignored); Jeon, Wichern, Germain, Le Roux, “Embracing Cacophony: Explaining and Improving Random Mixing in Music Source Separation.” None of these titles is same-instrument guitar. — [AASP-P5](https://cmsworkshops.com/ICASSP2026/view_session.php?SessionID=1308)

#### DAFx 2025 (Ancona) — archive online; no two-guitar paper found

Site search of `dafx.de/paper-archive/2025` for source separation and guitar returned guitar-effects classification and a panning-feature comparison, not a separator.

- Rossi, Iacca, Turchet, “Automatic classification of chains of guitar effects…” Output is an effect-chain label, not waveforms. PDF abstract opened. — [DAFx25 paper 16](https://www.dafx.de/paper-archive/2025/DAFx25_paper_16.pdf)
- Mitic and Rossholm, “Towards an objective comparison of panning feature algorithms for unsupervised learning.” Compares pan-feature extractors on commercial excerpts. Cites source separation as a downstream use of pan features. No SDR and no guitar split. PDF opened. — [DAFx25 paper 26](https://www.dafx.de/paper-archive/2025/DAFx25_paper_26.pdf)
- Program page confirms guitar content is effects, pedals, and amp models (aliasing, overdrive, DS-1), not stem splitting. — [DAFx25 detailed program](https://dafx25.dii.univpm.it/detailed-program/)

#### DAFx 2026 (Cambridge, MA, 1–4 September 2026) — proceedings are online

The archive exists. A keyword search did not return a guitar-duet or same-instrument separation paper. Not every PDF title was opened.

- Tong and Collins, “PAEDB: A Synthetic Primary-Ambient Dataset Generation Pipeline…” Uses ordinary MSS (vocals, bass, drums, other) inside stereo-to-5.1 upmixing. Dataset from MUSDB18-HQ and MoisesDB, 1,809 primary–ambient pairs. Not a guitar split. PDF opened. — [DAFx26 paper 14](https://www.dafx.de/paper-archive/2026/papers/DAFx26_paper_14.pdf)
- A demo, “Diffusion-based music audio editing…,” estimates synthesis parameters of harmonic mixtures “without explicit source separation.” PDF snippet opened; not a two-guitar separator. — [DAFx26 demo 69](https://www.dafx.de/paper-archive/2026/papers/DAFx26_demo_69.pdf)
- Archive index: [dafx.de/paper-archive](https://dafx.de/paper-archive/)

#### WASPAA 2025 (Tahoe City, 12–15 October 2025) — program online

Program page opened. No two-guitar waveform paper.

- **Lukoianov and Klapuri, “Transcribing Rhythmic Patterns of the Guitar Track in Polyphonic Music.”** Also arXiv:2510.05756, submitted in the window. Output is a **timeline** of strum onsets, bar lines, and a pattern sequence, not two waveforms. Front end is HTDemucs 4-stem (“other”) or 6-stem (guitar); the 6-stem guitar stem is one stem. Test set: 931 proprietary covers of 410 songs (Yousician); a few examples at https://github.com/YousicianGit/rhythmic-pattern-transcription. Strum detection F1 (mir_eval, 50 ms), fine-tuned MERT: isolated guitar 98.3±0.1 (oracle); HTDemucs guitar stem 95.4±0.2; “other” stem **96.9±0.2**; full mix 96.5. Pattern decoding with estimated bars keeps reconstructed-strum F1 at 94.7. No separation SDR. The separator is stock HTDemucs, which leaves extra guitars inside the stem; the paper says backing tracks often contain other guitars. arXiv HTML opened. — [arXiv HTML](https://arxiv.org/html/2510.05756v1); [WASPAA program](https://www.waspaa.com/waspaa25/technical-program-schedule/); [IEEE abstract](https://ieeexplore.ieee.org/document/11230935)
- **Jaffe and Burgoyne, “Musical Source Separation Bake-Off…”** arXiv:2507.06917, submitted 9 July 2025. Listener study on **MUSDB18** (vocals, drums, bass). Abstract: SDR best matches vocals; SI-SAR better for drums and bass. Guitar is named only as an example of a source, with no guitar SDR in the opened abstract. Not a two-guitar result. Abstract and program entry opened; **PDF not opened**. — [arXiv abstract via API](https://arxiv.org/abs/2507.06917); [WASPAA program](https://www.waspaa.com/waspaa25/technical-program-schedule/)
- Scheibler et al., “Source Separation by Flow Matching” (FLOSS), is a general K-source flow model. Program abstract opened; no guitar test. **PDF not opened.** — [WASPAA program](https://www.waspaa.com/waspaa25/technical-program-schedule/)
- Kusaka and Maezawa, “Learn from Virtual Guitar,” is transcription (SynthTab vs GAPS), not separation. Program abstract only. — [WASPAA program](https://www.waspaa.com/waspaa25/technical-program-schedule/)

#### Interspeech 2025 — one same-instrument paper, not guitar

Site search of `isca-archive.org/interspeech_2025` for guitar, monotimbral, and “same instrument” returned only:

- **Xu et al., “Position also matters! Separating Same Instruments in String Quartet using Timbral and Positional Cues.”** Output is four waveforms (violin 1, violin 2, viola, cello). Dataset SQR Set: EnsembleSet (train/validation, synthetic BBCSO) and URMP (test, real anechoic parts), convolved with one OpenAIR hall IR, two seating plans. Zenodo: https://zenodo.org/records/14793971. Metric is median SDR in dB, mean of three runs. Test, same seating as training (“ours”): violin 1 **7.94**, violin 2 **6.24**, viola **7.35**, cello **7.63**. Different seating: **7.85 / 6.01 / 7.25 / 7.57**. BS-RoFormer test, same seating: 13.35 / 6.02 / 5.76 / 11.81; different seating violin 2 **−0.59** and cello **−0.62**. HTDemucs test, different seating: violin 2 **−0.25**, viola **−1.96**, cello **−0.74**. The network is a 46M conditional U-Net (GPoCM). It requires a discrete seat index and a timbre class (violin / viola / cello). That cue is not in a single guitar stem. Demo page https://logicino.github.io/SeparatingSameInstrumentsInStringQuartet/. Baselines point at https://github.com/ZFTurbo/Music-Source-Separation-Training. No training-code repository for their own model is stated in the opened PDF. PDF opened. — [PDF](https://www.isca-archive.org/interspeech_2025/xu25b_interspeech.pdf)

#### Interspeech 2026 (Sydney, 27 September–1 October 2026) — archive online

The full ISCA 2026 listing was opened. The “Source Separation 2” session is speech (MeCo, AV-FlowSep, TF-Locoformer, and so on), not music. — [Interspeech 2026 archive](https://www.isca-archive.org/interspeech_2026)

- **Ji, Yang, Xu, Liu, Ji, Han, “Automatic Curation of Large-Scale, High-Quality, Multi-Category Music Source Separation Dataset” (ACMID).** Also arXiv:2510.07840 (first version 9 October 2025; v2 dated 24 August 2026 in the API). Output of the separation experiment is seven waveforms: piano, drums, bass, **acoustic guitar**, **electric guitar**, strings, wind-brass. Acoustic and electric are different classes. Two electric parts would share one stem; the paper never scores that case. Test set: MoisesDB and MedleyDB validation/test. SDR, best row (MoisesDB + MedleyDB + ACMID-Cleaned): acoustic guitar **5.49 dB**, electric guitar **5.72 dB**, average **6.05 dB**, versus 4.93 / 4.28 / 4.89 without ACMID. The opened text says “state-of-the-art models” and does not name which network produced Table 4. Code and detector weights: https://github.com/scottishfold0621/ACMID (crawling and single-source detectors, not a two-guitar separator). PDF opened. — [PDF](https://www.isca-archive.org/interspeech_2026/ji26_interspeech.pdf); [arXiv](https://arxiv.org/abs/2510.07840)
- Ni et al., “DTT-BSR+: A Generative-Regression Cascade for Music Source Restoration,” is restoration of mixed stems, not a guitar duet. HTML abstract only; **PDF not opened**. — [ISCA HTML](https://www.isca-archive.org/interspeech_2026/ni26b_interspeech.html)

### Inferences
- A useful local method did not appear. The closest runnable idea in this window is still “one guitar stem, then DSP,” which Lukoianov already treats as approximate: HTDemucs guitar or “other” is good enough to timestamp strums (F1 about 95–97) and is not a split of two guitars.
- Xu shows that a seat-index cue can hold the second violin near 6 dB SDR when the seat changes, while HTDemucs and a dedicated BS-RoFormer fall to around 0 dB or below on the moved part. The app has pan, not a labeled seat.
- ACMID’s electric-guitar SDR of 5.72 dB is electric-versus-other-instruments on pop multitracks. It is evidence that acoustic-versus-electric is treated as ordinary multi-timbral separation, not that two distorted guitars can be split.

### Gaps
- Sarkar results tables (SDR distributions and listener scores) were not opened.
- GuideSep, MC-MRX, Jaffe, FLOSS, Embracing Cacophony, and Blind Data Cleaning PDFs were not opened.
- DAFx 2026 and Interspeech 2025 were searched by keyword and, for Interspeech 2026, by the archive title list. A paper whose title omits guitar, duet, monotimbral, and source separation could have been missed.
- Which network Ji et al. trained for Table 4 is not stated in the opened PDF.

## Is there any electric-guitar duet result, not nylon-string classical, with SDR/SI-SDR for both guitars?

### Takeaway
No. In this pass the only peer-reviewed numbers for both electric parts remain the already-established Yamanishi GCCE 2025 scores (−0.21 dB and 2.85 dB). Nothing opened here contradicts that, and nothing adds a second electric duet with both parts scored.

### Cited Findings
- arXiv queries on 8 December 2026 (see the next section) returned no electric-guitar duet preprint after 1 July 2025.
- Watcharasupat and Lerch report distorted-electric-guitar median SNR of 4.0 dB and clean-electric 2.3 dB on MoisesDB, one class at a time, with an oracle query center. Not a duet, and not SDR for two simultaneous guitars. — [arXiv HTML, Table B.II](https://arxiv.org/html/2501.16171)
- Ji et al. report electric-guitar SDR 5.72 dB and acoustic-guitar SDR 5.49 dB as separate stems against the rest of a pop mix, test MoisesDB + MedleyDB. Not two electrics. — [Interspeech 2026 PDF, Table 4](https://www.isca-archive.org/interspeech_2026/ji26_interspeech.pdf)
- A non-paper product page, MVSep, lists “Lead/Rhythm Guitar” API type 101: two-stage model “SDR: 9.21” (default) and one-stage “SDR: 9.02.” The page does not name the test set, does not split the score by guitar, and the service is a closed API. Introduced in MVSep news dated 21 March 2026. Not usable under the local-Python constraint, and not a paper. — [API catalog](https://mvsep.com/en/full_api); [March 2026 news](https://www.mvsep.com/news/67)
- A non-paper GitHub note (SoloTrace, dated 2026-07-20 in the file) runs that same MVSep lead/rhythm API on one 30-second mix built from EGSet12 (CC BY 4.0) lead takes plus guitar track 06. It reports lead SI-SDR 6.43 dB (one-stage) and 2.16 dB (two-stage), plus rhythm-leakage percentages, not SDR for both guitars. Full markdown was only partially returned by search; treat the figures as unverified beyond that snippet. — [lead-separation-benchmark-results.md](https://github.com/EzraCerpac/solotrace/blob/main/docs/lead-separation-benchmark-results.md)

### Inferences
- Commercial lead/rhythm separation exists as a closed service with an unpublished test set. That does not supply a number a local 8–16 GB Python job can reproduce.
- Distorted electric guitar as a single stem against a full mix is measured around 4 dB SNR (oracle query, MoisesDB) or about 5.7 dB SDR (ACMID training, Moises/Medley). Those figures are not the two-guitar problem.

### Gaps
- Yamanishi’s GCCE PDF was not re-opened; the −0.21 / 2.85 dB pair is taken as given.
- No second academic electric-duet paper from 2024 through mid-2025 surfaced in the “electric guitar duet SDR” search. Absence is from that search, not from a full IEEE Xplore download.
- The SoloTrace markdown and the MVSep test-set definition were not opened as complete primary documents beyond the API page and the search snippet.

## Did anyone release code for a two-guitar separator after July 2025?

### Takeaway
Training and evaluation code for the classical GuitarDuets HTDemucs setup appeared on GitHub on 10 March 2026. The releases page is empty, and the README tells the user to bring their own checkpoint. No pretrained two-guitar weights were found.

### Cited Findings
- https://github.com/mariosgly/guitarduets — repository metadata in search: created 2026-03-10. It trains an HTDemucs with sources `guitar1` and `guitar2`, can run `scripts/separate.py` given a checkpoint, and scores SDR, SIR, ISR, SAR, and SI-SDR. Score-informed training needs ground-truth `notes.csv` (start, end, guitar id, MIDI pitch). The joint transcription-and-separation network from the paper is explicitly not in the release. — [README content via search](https://github.com/mariosgly/guitarduets)
- Releases page opened 8 December 2026: “There aren’t any releases here.” — [releases](https://github.com/mariosgly/guitarduets/releases)
- Weights that extract **one** guitar stem, not two, and that are not papers:
  - chenCFD, GitHub issue comment 23 January 2026: Mel-Band RoFormer, guitar versus other, MoisesDB, “SDR results (7.98),” checkpoint `model_mel_band_roformer_ep_314_sdr_7.9825.ckpt`. The yaml was **not opened**, so the 7.98 figure is the commenter’s claim. — [ZFTurbo issue comment](https://github.com/ZFTurbo/Music-Source-Separation-Training/issues/1); [release files](https://github.com/chenCFD/Guitar_Source_Separation/releases/download/v1.0/model_mel_band_roformer_ep_314_sdr_7.9825.ckpt)
  - `adityalakhani/htdemucs-6s-guitar-ft`: fine-tune of htdemucs_6s on MoisesDB. Held-out 24 tracks, shifts=0: guitar SDR 8.73 dB, SIR 21.30 dB, SAR 6.65 dB, versus stock 8.42 / 20.41 / 6.28. The model card states that three or more overlapping guitars “are extracted into a single stem” and the model “does not separate individual guitar layers.” Model card opened via search snippet. — [Hugging Face card](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- Xu et al. publish the quartet dataset and a demo page, not a stated training repository (see previous section). ACMID publishes detector code, not a two-guitar separator. Morocutti et al., arXiv:2610.08284 (6 October 2026), release code for an eight-stem restoration stack whose guitar output is one “guitars” stem: https://github.com/theMoro/music_source_restoration. Abstract opened via the arXiv API; **PDF not opened**. — [arXiv API record](https://arxiv.org/abs/2610.08284)

### Inferences
- “Code after July 2025” is true only for GuitarDuets training code. It still needs the GuitarDuets dataset and a GPU training run. The paper’s own real-test second guitar stays near or under 1 dB SDR, and score-informed mode needs note labels this app does not have.
- Public guitar checkpoints found here collapse every guitar into one stem. That matches the app’s current htdemucs_6s stage and does not replace the DSP split.

### Gaps
- The GuitarDuets README was read from search extraction; the live GitHub HTML fetch returned almost no body text. A checkpoint could sit on a branch or Zenodo that the releases page does not list. Zenodo dataset record cited by the paper is https://zenodo.org/records/12802440 (data, not confirmed here as weights).
- chenCFD’s config yaml was not opened, so the 7.98 dB claim is unchecked.
- Papers with Code was not queried as its own site.

## What does an arXiv search after 2025-07-01 return for the requested phrases?

### Takeaway
The exact phrase query returns one hit: GuitarDuets, submitted 1 July 2025, which is the ISMIR 2024 paper, not a new method. A broader “guitar” plus “source separation” query after 2 July 2025 returns six preprints. None separates two guitars.

### Cited Findings
- API query on 2026-12-08 for `guitar duet` OR `lead rhythm guitar` OR `monotimbral` OR `same instrument source separation` OR `electric guitar separation`, sorted by submission date, `max_results=30`: **total results 1**, id `2507.01172v1`, submitted 2025-07-01T20:22:56Z. Journal ref is ISMIR 2024, pp. 95–102. — [API query](https://export.arxiv.org/api/query?search_query=all:%22guitar%20duet%22+OR+all:%22lead%20rhythm%20guitar%22+OR+all:monotimbral+OR+all:%22same%20instrument%20source%20separation%22+OR+all:%22electric%20guitar%20separation%22&start=0&max_results=30&sortBy=submittedDate&sortOrder=descending)
- API query `guitar` AND `"source separation"` with `submittedDate` from 2025-07-02 through 2026-12-08: **6 hits**, none a two-guitar separator. — [API query](https://export.arxiv.org/api/query?search_query=all:guitar+AND+all:%22source+separation%22+AND+submittedDate:[20250702+TO+20261208]&start=0&max_results=25&sortBy=submittedDate&sortOrder=descending)
  - 2507.06917 Jaffe and Burgoyne, 9 July 2025. MUSDB perception bake-off. See WASPAA above.
  - 2510.07840 Ji et al., 9 October 2025. ACMID. See Interspeech 2026 above. PDF opened.
  - 2603.12854 Bernardes, Moura, Sá Pinto, 13 March 2026. Voice–guitar interaction in eight Carlos Paredes recordings. Uses existing source-separated stems for analysis. Not a separator. Abstract only via API. — [arXiv](https://arxiv.org/abs/2603.12854)
  - 2605.12135 Opria, “STRUM,” 12 May 2026. Chart generation. Uses htdemucs_6s, then onset detection. Guitar onset F1 **0.651** at ±100 ms on a 30-song screen. Output is a rhythm-game chart, not two waveforms. Code URL in the abstract is a placeholder (`github.com/<your-github-username>/autocharter`). Abstract only. — [arXiv](https://arxiv.org/abs/2605.12135)
  - 2609.26956 Namballa, Rigaud, Hennequin, 22 September 2026. Detects synthetic stems inside a mix. Says separation quality is the bottleneck. Not a separator. Submitted toward ICASSP 2027. Abstract only. — [arXiv](https://arxiv.org/abs/2609.26956)
  - 2610.08284 Morocutti, Karystinaios, Widmer, 6 October 2026. Eight-stem restoration including one guitars stem. Code and models claimed. Abstract only; PDF not opened. — [arXiv](https://arxiv.org/abs/2610.08284)

### Inferences
- As of 8 December 2026, arXiv has no preprint whose text matches “lead rhythm guitar,” “electric guitar separation,” or “same instrument source separation” except GuitarDuets under “monotimbral” / “guitar duet.”
- Work that mentions guitar and source separation in this window uses separation as a front end (strum timing, oral-tradition analysis, synthetic-stem detection, chart generation) or splits acoustic from electric as ordinary instrument classes.

### Gaps
- The phrase query is literal. A paper that says “two guitar parts” without those strings would not appear. The broader guitar-plus-source-separation query is the check on that, and it still found no duet separator.
- Five of the six broader hits were not opened as PDFs (Jaffe, Bernardes, STRUM, Namballa, Morocutti). Only titles, abstracts, and the API dates are verified for those five. Ji et al. was opened as the Interspeech PDF.
