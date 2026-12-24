# Conference title sweep for lead versus rhythm guitar separation

Window: papers in the 2024 through 8 December 2026 programs named below, plus arXiv items submitted after 2024-01-01. Method this pass: open the proceedings or program index, read titles, then open a paper only when the title could be guitar separation, lead versus rhythm, same-instrument separation, solo versus accompaniment, or monotimbral separation. A system that only pulls one “guitar” stem out of a band is stage one for this app. The app takes one guitar stem in and may emit lead and rhythm stems. That second step was not measured by any paper opened here.

Known and checked only for contradiction: GuitarDuets (arXiv 2507.01172), Xu et al. Interspeech 2025, Yamanishi et al. GCCE 2025. No contradiction turned up. Details are not repeated.

## Which opened papers separate two guitars, or lead from rhythm?

### Takeaway

None of the opened 2024–2026 papers output a lead-guitar waveform and a rhythm-guitar waveform from one already-isolated guitar stem. The only same-guitar-family waveform split with published numbers is six strings of one acoustic guitar, or two classical guitars (already known). Two violins appear only when the system is also given a seat index or a close microphone per player.

### Cited Findings

- ISMIR 2024 full paper list, read from the society proceedings page, contains one monotimbral guitar-duet title, “Classical Guitar Duet Separation Using GuitarDuets – A Dataset of Real and Synthesized Guitar Recordings” (pp. 95–102). That is the known GuitarDuets paper. The same list’s other separation titles are piano-only, vocal-only, or a single guitar class inside a band. — [ISMIR 2024 proceedings index](https://ismir.net/conferences/ismir-2024/)
- ISMIR 2025 full paper list, read the same way, has no title about a guitar duet, lead versus rhythm, monotimbral separation, or solo-versus-accompaniment waveforms. Guitar titles are learning, strum transcription, tablature data, playability, and fretboard voicing. Separation titles are general music source separation, singing-voice separation, or a user-guided extractor. — [ISMIR 2025 proceedings index](https://ismir.net/conferences/ismir-2025/)
- The GuitarDuets arXiv record still says the second guitar often falls below 1 dB SDR. Submitted 1 July 2025. That matches the known summary. — [arXiv:2507.01172](https://arxiv.org/abs/2507.01172)
- Xu et al., Interspeech 2025, still condition on a seat index. Positions are numbered in `['pos1','pos2','pos3','pos4']` and timbres in `['Violin','Viola','Cello']`. Two violins are not separated by timbre alone. No contradiction with the known summary. — [Xu et al. PDF](https://www.isca-archive.org/interspeech_2025/xu25b_interspeech.pdf)
- A search for a TASLP lead/rhythm title surfaced Yamanishi et al., GCCE 2025, “BLSTM-Based Music Source Separation Method for Separating Two Electric Guitar Parts.” The IEEE abstract still states −0.21 dB and 2.85 dB. That is outside the assigned venues. No contradiction with the known summary, and the paper was not re-opened. — [GCCE 2025 DOI](https://doi.org/10.1109/gcce65946.2025.11274787)

### Inferences

- A title sweep of these programs does not hide a lead/rhythm electric-guitar paper behind a vague name. The indexes that could be read in full (ISMIR 2024, ISMIR 2025, DAFx 2024 programme, DAFx 2025 detailed programme, DAFx 2026 MIT programme, ICASSP 2025 table of contents, WASPAA 2025 schedule, Interspeech 2026 archive index) do not contain that title.
- The app’s second stage, one guitar stem to optional lead and rhythm stems, has no published waveform result in this set. Stage-one “guitar from the band” numbers must not be read as lead-versus-rhythm scores.

### Gaps

- ICASSP 2026 was opened as the session index and the music-separation poster session, not as a complete title list of every paper. A guitar paper outside that session could have been missed. — [ICASSP 2026 technical program](https://www.cmsworkshops.com/ICASSP2026/technical_program.php)
- DAFx 2025 was read from the detailed programme page. The HTML proceedings zip was not unpacked, so a paper absent from that programme page would have been missed. — [DAFx25 detailed program](https://dafx25.dii.univpm.it/detailed-program/)
- IEEE Xplore search for TASLP/TASLPRO 2024–2026 guitar-separation titles returned Bastas et al. and no second article whose title is lead/rhythm or same-instrument guitar separation. A paywalled title with none of those words could still exist.

## What do the opened near-miss papers output, and what guitar or same-timbre numbers do they report?

### Takeaway

Opened papers either emit one instrument stem from a band, six string waveforms from one acoustic guitar, a strum timeline, a dry guitar after effect removal, or same-family strings that are bowed and spatially separated. Distorted electric guitars stacked in the center are not a reported test case.

### Cited Findings

**ISMIR 2024 — Banquet, stage one, not lead/rhythm.**

- Full title: “A Stem-Agnostic Single-Decoder System for Music Source Separation Beyond Four Stems.” Karn N. Watcharasupat and Alexander Lerch. ISMIR 2024, pp. 1051–1059. Also arXiv:2406.18747, submitted 26 June 2024. — [arXiv HTML](https://arxiv.org/html/2406.18747v1) ; [proceedings index](https://ismir.net/conferences/ismir-2024/)
- Output: one waveform stem, the class indicated by a query excerpt. Queries include acoustic guitar, clean electric guitar, and distorted electric guitar, but each query asks for that class as a whole. Fine guitar outputs are summed when the paper compares against a coarse “guitar” stem. — [arXiv HTML, §5.3](https://arxiv.org/html/2406.18747v1)
- Test set: MoisesDB, 240 songs, five-fold genre-stratified split, last fold as test. Metric is full-track multichannel SNR, not SDR, SI-SDR, SIR, or F-measure. — [arXiv HTML, §4](https://arxiv.org/html/2406.18747v1)
- Coarse guitar, different-song queries, Q:VDBGP setup: the proceedings table lists HT-Demucs guitar median SNR at 2.4 dB and Banquet guitar medians of 2.2, 2.3, 2.9, 3.0, 3.2, and 3.3 dB depending on the training variant. Oracle ideal-ratio-mask guitar SNR is 5.2 dB. Piano on the same row is 1.7 dB for HT-Demucs. — [Zenodo/ISMIR text of the paper](https://doi.org/10.5281/zenodo.14877513)
- Fine level, frozen encoder, no data augmentation, no balanced sampling, different-song query, median SNR from Table 4: acoustic guitar 1.8 dB, clean electric guitar 0.7 dB, distorted electric guitar 2.4 dB. With data augmentation and the same frozen encoder: acoustic 1.7 dB, clean electric 0.9 dB, distorted electric 2.8 dB. Trainable-encoder fine-level rows did not survive text extraction cleanly and are not quoted. — [arXiv HTML Table 4](https://arxiv.org/html/2406.18747v1)
- The paper says a query taken from a different track barely changes most stems, so the model is insensitive to fine timbre differences between renditions of the “same” instrument. That is the opposite of what lead versus rhythm needs. — [arXiv HTML, §5.3](https://arxiv.org/html/2406.18747v1)

**ISMIR 2024 titles opened only far enough to reject.**

- “Notewise Evaluation for Music Source Separation: A Case Study for Separated Piano Tracks” evaluates separated piano. A piano note metric does not say whether two distorted electrics in the center can be split. — [ISMIR 2024 index](https://ismir.net/conferences/ismir-2024/)
- “Mel-RoFormer for Vocal Separation and Vocal Melody Transcription” outputs vocals and a vocal melody. Voice timbre and lyrics are cues two distorted guitars do not have. — [ISMIR 2024 index](https://ismir.net/conferences/ismir-2024/)

**ISMIR 2025 — GuideSep, stage one, and polyphonic guitar is the weak case.**

- Full title: “User-Guided Generative Source Separation.” Yutong Wen, Minje Kim, Paris Smaragdis. ISMIR 2025, pp. 821–829. arXiv:2507.01339, submitted 1 July 2025. — [arXiv HTML](https://arxiv.org/html/2507.01339v1) ; [program page](https://ismir2025program.ismir.net/poster_147.html)
- Output: one target waveform, conditioned on a hummed or played melody (simulated from MIDI with FluidSynth) plus optional mel-spectrogram masks. Clips are about 4.1 seconds, mono, 16 kHz. — [arXiv HTML, §3.1](https://arxiv.org/html/2507.01339v1)
- Test set: Slakh2100 official test split. Training mixes a Slakh target with 3–6 MoisesDB backgrounds at −5 to +5 dB SNR. — [arXiv HTML, §3.1](https://arxiv.org/html/2507.01339v1)
- Table 1, column order Piano, Guitar, Bass, Strings, Brass, Synth, Pipe, Reed, Organ, Chromatic Percussion, Overall. “Ours (full)” guitar SDR is 10.53±0.09 dB. The mask-prediction baseline guitar SDR is 8.72±0.08 dB. Overall listening scores, not guitar-only: GuideSep 82.82±2.95, ground truth 90.13±2.06, mask baseline 50.69±3.41. — [arXiv HTML Table 1 and §4.1](https://arxiv.org/html/2507.01339v1)
- The paper says both models do worse on polyphonic sources, explicitly including guitar, because the mimicry is monophonic and can miss chord notes or pull out the wrong instrument when two parts share a melody. Two distorted electrics playing together are that failure case, and the user would still have to perform one of the parts. — [arXiv HTML, §4](https://arxiv.org/html/2507.01339v1)

**ISMIR 2025 — perceptual MSS paper, duet task not identified as guitar.**

- Full title on the program page: “Perceptual Errors in Music Source Separation: looking beyond SDR averages.” Saurjya Sarkar, Victoria Moomijan, Basil Woods, Emmanouil Benetos, Mark Sandler. The proceedings index prints “Looking Beyond Averaged Metrics in Music Source Separation,” pp. 839–846. — [program abstract](https://ismir2025program.ismir.net/poster_221.html) ; [proceedings index](https://ismir.net/conferences/ismir-2025/)
- Output: no new separator. A listening study of existing models on three tasks: 6-stem separation, lead versus backing vocal, and duet separation. The abstract does not say the duet is two guitars and prints no SDR, SI-SDR, SIR, or F-measure. — [program abstract](https://ismir2025program.ismir.net/poster_221.html)

**ISMIR 2025 — GOAT, not a separator.**

- Full title: “GOAT: A Large Dataset of Paired Guitar Audio Recordings and Tablatures.” Jackson Loth, Pedro Sarmento, Saurjya Sarkar, Zixun Guo, Mathieu Barthet, Mark Sandler. pp. 655–662. arXiv:2509.22655, submitted 22 July 2025. — [program page](https://ismir2025program.ismir.net/poster_245.html)
- Output: direct-input electric-guitar recordings paired with tablature, plus amplifier renders. 5.9 hours unique DI in the abstract; the body says 5.17 hours standard-tuning DI plus 43.85 minutes non-standard, and 29.5 hours of amp renders in the abstract. If a song tab has several guitar parts, they were split into separate files before release. That is annotation hygiene, not a separation model, and no SDR is reported. — [arXiv:2509.22655](https://arxiv.org/abs/2509.22655)

**ICASSP 2025 — string quartet synthesis, not guitars.**

- The ICASSP 2025 table of contents (Hyderabad, 6–11 April 2025) was scanned. Guitar titles are “Guitar-TECHS: An Electric Guitar Dataset Covering Techniques, Musical Excerpts, Chords and Scales Using a Diverse Array of Hardware” and “DDSP Guitar Amp: Interpretable Guitar Amplifier Modeling.” Neither is source separation. — [ICASSP 2025 TOC PDF](https://www.proceedings.com/content/081/081086webtoc.pdf)
- Full title opened from that TOC: “Synthetic Dataset Generation for String Ensemble Separation,” Minju Kim, Joonhyeon Bae, Eunsik Shin, Kyogu Lee. DOI 10.1109/ICASSP49660.2025.10887603. Output claimed: separated string-quartet stems from mixtures built with a neural synthesizer, MusicXML expression, and adapted reverberation. The open abstract states an improvement and a listening test but does not print an SDR, SI-SDR, SIR, or F-measure. Two violins here are bowed, scored, and reverberated as a quartet. That does not transfer to two distorted electrics summed in the center with no score and no seat cue. — [IEEE abstract](https://doi.org/10.1109/icassp49660.2025.10887603)
- Other TOC separation titles are speech, language-queried sound, or “Simultaneous Music Separation and Generation Using Multi-Track Latent Diffusion Models.” The last was not opened; the title is band-scale separation plus generation, not two guitars. — [ICASSP 2025 TOC PDF](https://www.proceedings.com/content/081/081086webtoc.pdf)

**ICASSP 2026 — query-by-region, still stage one.**

- Conference: Barcelona, 4–8 May 2026. Music separation poster session AASP-P5 titles include “Towards Blind Data Cleaning: A Case Study in Music Source Separation,” “MC-MRX: Reference- and MIDI-Guided Music Source Extraction with Contrastive Learning,” “The Inverse Drum Machine: Source Separation Through Joint Transcription and Analysis-by-Synthesis” (drums), and “Embracing Cacophony: Explaining and Improving Random Mixing in Music Source Separation.” No guitar, duet, or monotimbral title is in that session list. — [AASP-P5 session](https://cmsworkshops.com/ICASSP2026/view_session.php?SessionID=1308)
- Full title opened: “Separate this, and all of these Things Around It: Music Source Separation Via Hyperellipsoidal Queries.” Karn Watcharasupat and Alexander Lerch. DOI 10.1109/icassp55912.2026.11462687. Output: a waveform for whatever sources fall inside a hyperellipsoid drawn in an embedding space. Extends Banquet. Test set: MoisesDB, same splits as Banquet, but scored clip-wise on 10 s windows with a 1 s stride, whereas Banquet was full-track. Metric: SNR, plus retrieval mAP. The prose gives no guitar, clean-electric, or distorted-electric dB figure; those sit in figures. It says the method is on par with Banquet on lead vocals and bass guitar and better on the remaining plotted classes, and that the comparison is only a rough gauge because of the clip-wise versus full-track difference. — [IEEE/open text](https://doi.org/10.1109/icassp55912.2026.11462687)
- This is still stage one. A region query can ask for “guitar-like” audio. The Banquet result above already says that kind of query does not hear the difference between two renditions of the same instrument.

**WASPAA 2025 is online. WASPAA 2023 was not needed.**

- Program: [WASPAA 2025 technical program](https://www.waspaa.com/waspaa25/technical-program-schedule/). Guitar-relevant title opened: “Transcribing Rhythmic Patterns of the Guitar Track in Polyphonic Music,” Aleksandr Lukoianov and Anssi Klapuri. arXiv:2510.05756, submitted 7 October 2025. Also IEEE WASPAA 2025. — [arXiv](https://arxiv.org/abs/2510.05756)
- Output: a timeline of strum onsets, then a sequence of rhythmic patterns, bar lines, and time signatures. Not lead and rhythm waveforms. — [arXiv §1](https://arxiv.org/abs/2510.05756)
- Test set: 931 proprietary covers of 410 songs, with isolated backing, vocal, and guitar tracks. The target guitar is an acoustic steel-string. Backing tracks often contain other guitars. Synthetic extra guitars (11 acoustic, 6 electric, some distorted) were mixed in for training. — [arXiv §§3–4](https://arxiv.org/abs/2510.05756)
- They do not report their own guitar SDR. They cite other work that vocals, bass, and drums are about 10 dB SNR and “the remaining instruments, including guitars” are barely above 0 dB SNR. Their own number is strum-detection F1 at a 50 ms tolerance. Fine-tuning, all data: guitar stem from 6-stem HT-Demucs, F1 95.4±0.2; residual “other” stem from 4-stem HT-Demucs, F1 96.9±0.2. The guitar stem scored worse because extra guitars in the backing were pulled into it and played different rhythms. — [arXiv Table 1 and §5](https://arxiv.org/abs/2510.05756)
- That is direct evidence for this app: a “guitar” stem is not one player. It can glue a second guitar into the same waveform. Pattern F1 is not a separation score.
- Also on the WASPAA schedule, not opened beyond the abstract: “Source Separation by Flow Matching” (FLOSS) reconstructs K sources from a single-channel mixture and does not mention guitar. “Learn from Virtual Guitar” is transcription. — [WASPAA 2025 program](https://www.waspaa.com/waspaa25/technical-program-schedule/) ; [author index](https://www.waspaa.com/waspaa25/author-index/)

**DAFx 2024, 2025, and 2026 indexes are online. No lead/rhythm paper.**

- DAFx 2024, Guildford, 3–7 September 2024. Proceedings index and full programme were opened. Guitar titles are effect-chain recovery, tablature transcription, physical synthesis, tone-stack modeling, distortion removal, clean-to-rendered tone transfer, and string-wise MIDI-to-waveform synthesis. No title separates two guitars. — [DAFx24 proceedings HTML](https://dafx24.surrey.ac.uk/wp-content/uploads/2024/09/Proceedings_of_DAFx24_ForWeb.html) ; [full programme](https://dafx24.surrey.ac.uk/full-programme/)
- “Distortion Recovery: A Two-Stage Method for Guitar Effect Removal,” Ying-Shuo Lee, Yueh-Po Peng, Jui-Te Wu, Ming Cheng, Li Su, Yi-Hsuan Yang. [PDF](https://www.dafx.de/paper-archive/2024/papers/DAFx24_paper_59.pdf). Output: one dry guitar waveform from one wet guitar. Data: 80 hours of 4-second electric-guitar pairs, 14 guitarists, BIAS FX 2. The authors say distortion recovery is sometimes framed as separating a clean signal from an “effect signal.” That is one player, before and after a pedal, not lead versus rhythm. No two-guitar SDR is in the abstract.
- “Audio Effect Chain Estimation and Dry Signal Recovery From Multi-Effect-Processed Musical Signals,” Osamu Take et al. [PDF](https://www.dafx.de/paper-archive/2024/papers/DAFx24_paper_53.pdf). Output: an effect-chain label and one dry solo-instrument waveform. Experiments are guitar phrases. Same limitation: one guitar, effects off, not a second guitar.
- DAFx 2025, Ancona. The detailed programme’s guitar titles are effect-chain classification, overdrive and amp modeling, and aliasing of distortion networks. No source-separation title for a guitar or a same-timbre pair. The call for papers listed source separation as a topic; the programme that was fetched does not contain such a paper. — [DAFx25 detailed program](https://dafx25.dii.univpm.it/detailed-program/)
- DAFx 2026 archive is online. The MIT program says 29th DAFx, 1–4 September 2026, MIT, Cambridge, MA. Paper PDFs say Cambridge, MA. The dafx.de homepage table says “2026 Boston, USA,” which disagrees with the papers and the conference site. — [dafx.de](https://dafx.de/) ; [DAFx26 program](https://dafx26.mit.edu/program/) ; [example PDF](https://www.dafx.de/paper-archive/2026/papers/DAFx26_paper_14.pdf)
- “PAEDB: A Synthetic Primary-Ambient Dataset Generation Pipeline for Automatic Upmixing Using Deep Neural Networks,” Nicholas N. Tong and Tom Collins. Output: a 5.1 upmix. It runs a pretrained music separator (drums, bass, vocals, other) as a front end. Test material is derived from MUSDB18-HQ and MoisesDB, 1,809 primary–ambient pairs. No guitar-versus-guitar metric. — [PDF](https://www.dafx.de/paper-archive/2026/papers/DAFx26_paper_14.pdf)
- “Diffusion-Based Music Audio Editing System Using Differentiable Digital Signal Processing Mixture Model,” Kengo Takemoto, Tomohiko Nakamura, Hiroshi Saruwatari, is on the DAFx 2026 program. It edits a mixture by resynthesis from score parameters and states that it does not do explicit source separation. Demonstrations are two-instrument mixtures. Output is an edited mixture, not two guitar stems. — [DAFx26 program](https://dafx26.mit.edu/program/)

**Interspeech 2025 and 2026.**

- Interspeech 2025, Rotterdam, 17–21 August 2025. Site search for guitar returned instrument recognition, ambisonic extraction, audiovisual segmentation, watermarking that uses GuitarSet as data, and a deepfake caption set. None split two guitars. The same-instrument paper is Xu et al., already known. — [Xu PDF](https://www.isca-archive.org/interspeech_2025/xu25b_interspeech.pdf)
- “Focal Modulation Network: A Novel Solution for Polyphonic Music Instrument Recognition without Attention and Aggregation Strategy,” Lekshmi C R and Rajeev Rajan. Output: instrument labels on IRMAS, not waveforms. Electric-guitar F1 with their model is 0.61 (precision 0.77, recall 0.50). Acoustic-guitar F1 is 0.68. A classifier that hears “electric guitar” does not split two of them. — [PDF](https://www.isca-archive.org/interspeech_2025/cr25_interspeech.pdf)
- “SoundSculpt: Direction and Semantics Driven Ambisonic Target Sound Extraction,” Chen et al. Output: one ambisonic sound field for a source the user points at. The introduction’s example is a street guitarist. Two distorted electrics panned to the same center have neither a distinct direction nor a video region to point at. No guitar SDR is in the abstract. — [PDF](https://www.isca-archive.org/interspeech_2025/chen25l_interspeech.pdf)
- Interspeech 2026 archive index, Sydney, 27 September–1 October 2026, was scanned. Speech-separation sessions dominate. The music-separation title is Ji et al. No “same instrument,” “monotimbral,” or guitar-duet title is on that index. — [Interspeech 2026 index](https://www.isca-archive.org/interspeech_2026)
- Full title: “Automatic Curation of Large-Scale, High-Quality, Multi-Category Music Source Separation Dataset,” Yu Ji, Shuo Yang, Yuetonghui Xu, Mengmei Liu, Qiang Ji, Zerui Han. Interspeech 2026. arXiv:2510.07840, v1 submitted 9 October 2025, revised submission dated 24 August 2026 on the arXiv search page. — [PDF](https://www.isca-archive.org/interspeech_2026/ji26_interspeech.pdf) ; [arXiv search hit](https://arxiv.org/search/?query=electric+guitar+source+separation&searchtype=all&abstracts=hide&order=-announced_date_first&size=50)
- Output of the paper itself: a 7-class solo-instrument dataset (piano, drums, bass, acoustic guitar, electric guitar, strings, wind-brass) and then a conventional separator trained on it. Acoustic guitar and electric guitar are different classes. That is stage one twice, not lead versus rhythm inside electric guitar. — [PDF §2.1](https://www.isca-archive.org/interspeech_2026/ji26_interspeech.pdf)
- Test sets: MoisesDB and MedleyDB validation and test splits. Metric: SDR. Electric-guitar column: MoisesDB+MedleyDB training 4.28 dB; ACMID-Cleaned alone 3.53 dB; MoisesDB+MedleyDB+ACMID-Cleaned 5.72 dB. Acoustic guitar on those same rows: 4.93 dB, 3.63 dB, 5.49 dB. Average across the seven classes rises from 4.89 dB to 6.05 dB, the stated 1.16 dB gain. — [PDF instrument SDR table](https://www.isca-archive.org/interspeech_2026/ji26_interspeech.pdf)
- Detector accuracy conflicts inside the same PDF: the abstract says 97.14% average accuracy; the conclusion says 97.5%. The SDR table does not depend on that sentence. — [PDF](https://www.isca-archive.org/interspeech_2026/ji26_interspeech.pdf)

**IEEE/ACM TASLP, 2024–2026.**

- Full title: “Separate and Transcribe: Deep Guitar String Separation and its Application for Tablature Transcription Enhancement,” Grigoris Bastas, Vassilis Katsouros, Petros Maragos. IEEE Transactions on Audio, Speech and Language Processing, vol. 33, pp. 4184–4195, 2025. DOI 10.1109/TASLPRO.2025.3614466. — [author PDF](https://robotics.ntua.gr/wp-content/uploads/sites/2/2025_Bastas_Deep-Guitar-StringSeparation-TablatureTranscription_TASLP_final.pdf)
- Output: six waveforms, one per string of a single guitar, from a mono mix of that same guitar, using a multi-channel Wave-U-Net. A second head can emit tablature. Code: https://github.com/gbastas/deep-guitar-separation. — [author PDF](https://robotics.ntua.gr/wp-content/uploads/sites/2/2025_Bastas_Deep-Guitar-StringSeparation-TablatureTranscription_TASLP_final.pdf)
- Test set: GuitarSet hexaphonic, debleeded pickup, comping and solos, split following Senvaityte et al. Also microphone and synthesized sets GS-Aux and ADGP; the main numbers below are the hex pickup. — [author PDF §IV](https://robotics.ntua.gr/wp-content/uploads/sites/2/2025_Bastas_Deep-Guitar-StringSeparation-TablatureTranscription_TASLP_final.pdf)
- Table I, multi-channel Wave-U-Net, train/test on hex data. Total/Comp: SDR 6.1 dB, SIR 14.72 dB, SAR 7.03 dB, SI-SDR 17.35 dB. Comp/Comp: SDR 5.86, SIR 14.15, SAR 6.73, SI-SDR 17.18. Solo/Solo: SDR 9.15, SIR 19.38, SAR 9.51, SI-SDR 6.86. NMF-Ratio baseline on comping, from the cited prior work: SDR 4.0, SIR 13.6, SAR 5.1. Total/Total multi-channel model: SDR 7.40, SIR 16.6, SAR 8.09, SI-SDR 12.17. — [author PDF Tables I–II](https://robotics.ntua.gr/wp-content/uploads/sites/2/2025_Bastas_Deep-Guitar-StringSeparation-TablatureTranscription_TASLP_final.pdf)
- This does not transfer to two distorted electrics in the center. The six sources are the six strings of one acoustic guitar, with different open pitches and a hexaphonic target. Two players share one distorted spectrum and one stereo position, and neither is a single string.

**arXiv hit that is same-family but not guitar, and not a single stem.**

- “Learning Input-Channel Permutation Equivariance for Multi-Channel Source Separation: Reducing Bleeding in Small Music Ensembles,” Ruchi Pandey, Jaime Garcia-Martinez, Pablo Cabanas-Molero, David Diaz-Guerra, Ricardo Falcon Perez, Tuomas Virtanen, Julio J. Carabias-Orti, Pedro Vera-Candeas. arXiv:2606.16551, v1 submitted 15 June 2026, updated 1 July 2026. Accepted at EUSIPCO 2026. — [EUSIPCO PDF](https://eurasip.org/Proceedings/Eusipco/Eusipco2026/pdfs/0000366.pdf)
- Output: five debleeded close-microphone waveforms, one per input mic. P=5. Instruments: violin 1, violin 2, viola, cello, bass. Hybrid Demucs adapted to P mono channels. — [EUSIPCO PDF §III](https://eurasip.org/Proceedings/Eusipco/Eusipco2026/pdfs/0000366.pdf)
- Test: SynthSOD string stems in simulated rooms, plus URMP strings and URMP non-strings placed in those rooms. SDR is the SiSEC 2018 frame median and equals SNR under their definition. On URMP strings, room R6, unseen layout L5, 25 cm mic distance, original average SDR is 17.0 dB because each mic is already close. Magnitude-spectrogram model with channel permutation improves that by +5.3 dB on average (violin 1 +8.4, violin 2 +7.6, viola +6.0, cello +3.1, bass +1.2). Without permutation the average improvement is +0.3 dB. — [EUSIPCO PDF Tables III–IV](https://eurasip.org/Proceedings/Eusipco/Eusipco2026/pdfs/0000366.pdf)
- Violin 1 versus violin 2 is the closest same-timbre pair in this sweep, and the gain comes from inter-microphone bleed, not from a mono mix. The app has one guitar stem and no close mic per player. The method does not apply.

### Inferences

- Where a number is attached to “guitar,” it is the guitar class against the rest of a band (Banquet coarse SNR about 2–3 dB on MoisesDB; Ji et al. electric-guitar SDR 4.28 dB rising to 5.72 dB on MoisesDB/MedleyDB; GuideSep guitar SDR about 10.5 dB on synthetic Slakh clips). None of those experiments contain a second guitar of the same kind as the target.
- Lukoianov’s F1 drop on the dedicated guitar stem is the practical warning: the stage-one guitar stem already mixes in the other guitars. Feeding that stem to a lead/rhythm splitter would start from a contaminated waveform, and nobody in this sweep measured that second split for distorted electrics.
- Same-timbre successes that do exist need an extra channel the app does not have: a seat index (Xu), a close mic per instrument (Pandey), a hexaphonic pickup (Bastas), or a note roll (known GuitarDuets result, not repeated).

### Gaps

- GuideSep’s guitar 10.53±0.09 dB is read from a linearized HTML table whose headers run Piano, Guitar, Bass, then the rest. The polyphonic-versus-monophonic discussion matches that order, but a camera-ready column swap would move the number. — [arXiv HTML](https://arxiv.org/html/2507.01339v1)
- Banquet trainable-encoder fine-level SNR for clean versus distorted electric guitar was not recoverable as a clean table. Only the frozen-encoder block and the coarse guitar column are cited.
- “Looking Beyond Averaged Metrics” may discuss a guitar duet inside the PDF. Only the program abstract was opened, and it does not identify the duet instruments.
- Kim et al., ICASSP 2025, claim a string-quartet SDR gain and do not print the number in the abstract. The PDF was not available without IEEE login.
- Watcharasupat and Lerch, ICASSP 2026, plot per-stem SNR, including guitar classes, only in figures. No guitar dB value is in the prose.
- DAFx 2026 homepage says Boston; the papers say Cambridge, MA. The archive exists either way. A paper added after this fetch would not be in the notes.

## What does each requested arXiv search return?

### Takeaway

Exact and all-fields searches on arXiv, then filtered to submissions after 2024-01-01, do not add a lead-versus-rhythm electric-guitar paper. “Lead rhythm guitar separation” returned no papers. The guitar-duet and monotimbral queries return only the known GuitarDuets preprint. The electric-guitar query returns the Ji et al. dataset paper. The same-instrument query returns a long list, almost all of it off-topic, plus GuideSep and the EUSIPCO close-mic debleed paper.

### Cited Findings

Searches were run on the arXiv all-fields search. Submitted dates below are the dates printed on the result list. The site does not apply a submitted-after filter in the URL used here, so older hits are listed and then marked outside the window.

**guitar duet source separation** — [search](https://arxiv.org/search/?searchtype=all&query=guitar+duet+source+separation&abstracts=hide&order=-announced_date_first&size=50)

- 1 hit. arXiv:2507.01172, “Classical Guitar Duet Separation using GuitarDuets,” submitted 1 July 2025. In window. Known paper. No contradiction found in the abstract. — [record](https://arxiv.org/abs/2507.01172)

**lead rhythm guitar separation** — quoted and unquoted queries both returned an arXiv page with search tips and no paper entries. Treated as zero hits. — [unquoted search](https://arxiv.org/search/?query=lead+rhythm+guitar+separation&searchtype=all&abstracts=hide&order=-announced_date_first&size=50)

**monotimbral source separation** — [search](https://arxiv.org/search/?searchtype=all&query=%22monotimbral+source+separation%22&abstracts=hide&order=-announced_date_first&size=50)

- 1 hit. The same arXiv:2507.01172. In window. Known. Reject as a new finding.

**same instrument music source separation** — 21 hits. — [search](https://arxiv.org/search/?query=same+instrument+music+source+separation&searchtype=all&abstracts=hide&order=-announced_date_first&size=50)

In window:

- arXiv:2610.33194, “Support-guided OOD Removal with Diffusion,” submitted 23 October 2026. Computer-vision out-of-distribution removal. Reject.
- arXiv:2608.16220, “SingDance: Compositional Zero-Shot Singing-and-Dancing Video Generation,” submitted 17 August 2026. Video generation. Reject.
- arXiv:2606.16551, “Learning Input-Channel Permutation Equivariance for Multi-Channel Source Separation,” v1 submitted 15 June 2026. Kept. See the EUSIPCO notes above. Not a guitar paper and not a single-stem method.
- arXiv:2604.20719, “ONOTE: Hypergraph-Grounded Omnimodal Reasoning for Computational Music Science,” v1 submitted 22 April 2026. Not a source separator. Reject.
- arXiv:2507.01339, “User-guided Generative Source Separation,” submitted 1 July 2025. Kept. GuideSep, above. Stage one.

Outside the window, submitted before 2024-01-01, one line each:

- arXiv:2306.10684, “Visually-Guided Sound Source Separation with Audio-Visual Predictive Coding,” submitted 18 June 2023. Reject, before the window, and it is audiovisual.
- arXiv:2302.07077, “Multi-Source Contrastive Learning from Musical Audio,” submitted 14 February 2023. Reject, before the window.
- arXiv:2301.12662, “SingSong: Generating musical accompaniments from singing,” submitted 29 January 2023. Reject, accompaniment generation, and before the window.
- arXiv:2211.07863, “Music Similarity Calculation of Individual Instrumental Sounds Using Metric Learning,” submitted 14 November 2022. Reject, similarity, not separation, and before the window.
- arXiv:2202.07523, “SpaIn-Net: Spatially-Informed Stereophonic Music Source Separation,” submitted 15 February 2022. Reject, before the window.
- arXiv:2109.11955, “Visual Scene Graphs for Audio Source Separation,” submitted 24 September 2021. Reject, before the window.
- arXiv:2108.03456, “A Unified Model for Zero-shot Music Source Separation, Transcription and Synthesis,” submitted 7 August 2021. Reject, before the window.
- arXiv:2107.05916, “Towards Automatic Instrumentation by Learning to Separate Parts in Symbolic Multitrack Music,” submitted 13 July 2021. Reject, symbolic parts, and before the window.
- arXiv:2104.08506, “Visually Guided Sound Source Separation and Localization using Self-Supervised Motion Representations,” submitted 17 April 2021. Reject, before the window.
- arXiv:2010.09453, “Fast accuracy estimation of deep learning based multi-class musical source separation,” submitted 19 October 2020. Reject, before the window.
- arXiv:2004.03873, “Conditioned Source Separation for Music Instrument Performances,” submitted 8 April 2020. Reject, before the window.
- arXiv:1910.12621, “Simultaneous Separation and Transcription of Mixtures with Multiple Polyphonic and Percussive Instruments,” submitted 22 October 2019. Reject, before the window.
- arXiv:1907.01277, “Conditioned-U-Net: Introducing a Control Mechanism in the U-Net for Multiple Source Separations,” submitted 2 July 2019. Reject, before the window.
- arXiv:1906.11139, “Learning a Joint Embedding Space of Monophonic and Mixed Music Signals for Singing Voice,” submitted 26 June 2019. Reject, singing, and before the window.
- arXiv:1904.05979, “The Sound of Motions,” submitted 11 April 2019. Reject, before the window.
- The search list also includes arXiv:2502.09422, “Human noise at the fingertip,” submitted 12 February 2025, a haptics/NIME paper. In window by date, off topic. Reject.

**electric guitar source separation** — [search](https://arxiv.org/search/?query=electric+guitar+source+separation&searchtype=all&abstracts=hide&order=-announced_date_first&size=50)

- 1 hit. arXiv:2510.07840, Ji et al., “Automatic Curation of Large-Scale, High-Quality, Multi-Category Music Source Separation Dataset,” v1 submitted 9 October 2025. In window. Kept above as stage-one electric-guitar SDR, not lead versus rhythm.

### Inferences

- Anyone searching arXiv with these five phrases after 1 January 2024 will not find a lead/rhythm electric-guitar separator. The phrase that should have found it, “lead rhythm guitar separation,” is empty.
- The two in-window papers that survive the same-instrument query are GuideSep (one instrument, user must perform the line) and Pandey et al. (five close mics on a string ensemble). Neither accepts one guitar stem and returns two guitar stems.

### Gaps

- arXiv’s public search ANDs the words. A paper that says “lead guitar” and “rhythm guitar” in different sentences but never the four-word string might be missing from the empty “lead rhythm guitar separation” query. The conference indexes were the check against that hole, and they did not show such a title.
- The “same instrument music source separation” query’s 21 hits are whatever arXiv ranked, not a guarantee that every abstract containing those words was returned. Size was set to 50 and the page said 21 of 21, so the result set itself was complete.
