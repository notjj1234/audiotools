# Verified numbers for lead versus rhythm

Opened on 8 December 2026. Every number below was copied from a page fetched in this pass. The earlier write-up was used only as the list of claims. IEEE Xplore for Yamanishi returned Error 418 and is marked not opened. No number from that blocked page is reused.

The product these numbers have to stay relevant to is a local desktop job: one guitar stem from Meta htdemucs_6s, then a local attempt to split that stem into lead and rhythm, with a refusal when two similar guitars sit together in the center, and with no paid API.

## GuitarDuets Table 3 and Table 4

### Takeaway
On the bleeding-free real GuitarDuets test, the unconditional row with the strongest first guitar is G1 SDR 5.882, SI-SDR 4.315, SIR 11.706 and G2 SDR 0.920, SI-SDR −3.133, SIR 4.104. The best G2 SDR in that table is 1.378, and every unconditional G2 SI-SDR cell on the opened HTML is negative. The authors’ own “below 1 dB” sentence says “often,” and four of the seven Table 3 G2 SDR cells are above 1 dB.

### Cited Findings
Source opened: [arXiv HTML 2507.01172](https://arxiv.org/html/2507.01172). Section 4.2: “all networks are evaluated on the bleeding-free testing set of GuitarDuets(R).” Table 3 caption: “Separation results on the testing set of GuitarDuets(R), according to the datasets utilized during training. G1 corresponds to the 1st guitar, G2 to the 2nd. Higher is better for all metrics.” Table 3 has no note-label column. Metric order in each cell pair is SDR, SI-SDR, SAR, SIR.

Confirmed. Strongest first-guitar row is the training combination GuitarDuets(R) yes, GuitarDuets(S) yes, GuitarSet no. Quoted cells:

- G1 SDR 5.882, G1 SI-SDR 4.315, G1 SIR 11.706
- G2 SDR 0.920, G2 SI-SDR −3.133, G2 SIR 4.104

The same row’s SAR cells, not requested but printed beside them, are G1 SAR 8.488 and G2 SAR 0.896.

Confirmed. Best G2 SDR in Table 3 is the GuitarSet-only row (GuitarDuets(R) no, GuitarDuets(S) no, GuitarSet yes): G2 SDR 1.378, G2 SI-SDR −1.198, G2 SIR 8.968. That row’s G1 cells are SDR 4.632, SI-SDR 3.871, SIR 7.321.

Confirmed. G2 SI-SDR is negative in every Table 3 row. The seven G2 SI-SDR cells are −2.880, −2.238, −1.566, −1.198, −4.052, −3.536, and −3.133.

Confirmed for the two Table 4 rows whose Note Labels cell is None. Those are the unconditional rows in the score table. GuitarDuets(S), None, both branches off: G2 SI-SDR −2.514. GuitarDuets(R), None, both branches off: G2 SI-SDR −3.536. The GuitarDuets(R) None row reprints the Table 3 real-only row: G1 SDR 4.952, SI-SDR 3.573, SIR 10.413; G2 SDR 1.014, SI-SDR −3.536, SIR 4.873. Table 4 caption: “Separation results on the testing sets of GuitarDuets(S), GuitarDuets(R).” Section 4.3 says the bleeding-free subset of GuitarDuets(R), and 10% of GuitarDuets(S), was the evaluation set.

Earlier claim that G2 SI-SDR is negative in every row that uses notes: page shows that is true only for the Estimated rows, not for Ground Truth. Table 4 Estimated, GuitarDuets(R), both branches on: G2 SDR 1.035, G2 SI-SDR −3.291, G2 SIR 5.089, against G1 SDR 5.313, G1 SI-SDR 4.352, G1 SIR 11.110. Table 4 Ground Truth, GuitarDuets(S), both branches on: G2 SI-SDR 0.154. Ground Truth, time branch only: G2 SI-SDR 0.072. Ground Truth, frequency branch only: G2 SI-SDR −0.410. Two of the three ground-truth G2 SI-SDR cells are positive.

Confirmed. The “below 1 dB” sentence in section 4.2 is: “In our analysis, we observed a consistent discrepancy in the Signal-to-Distortion Ratio (SDR) between the two guitars, where the first guitar exhibited a decent SDR, while the second often fell below a threshold of 1 dB.” The next sentence is: “This pattern suggests that the algorithm may be effectively separating the first guitar by identifying it as the primary source, whereas it perceives the second guitar as background noise, or merely an auditory artifact.” Then: “It is important to note that the average amplitude of both guitars is on the same scale, so this observation is not attributed to amplitude differences.”

Earlier claim that the second guitar falls below 1 dB in the table as a whole: page shows “often,” and the Table 3 G2 SDR cells are 0.835, 1.359, 1.137, 1.378, 0.200, 1.014, and 0.920. Four of those seven are above 1 dB. The strongest-first-guitar row, 0.920, is one of the three that are below 1 dB.

Confirmed. Section 4.4, Track 29 of GuitarDuets(S), mixture \(m=\alpha x_1+(1-\alpha)x_2\). The monotimbral case is “both \(x_1\) and \(x_2\) constitute guitar signals.” The multitimbral case is “\(x_2\) was synthesized from the second guitar’s notes using a piano virtual instrument plugin.” Quoted sentence: “For instance, the mixing ratio \(\alpha\) required to reach an SDR value of 5 approaches 0.8 for the multi-timbral case, while 0.6 for the mono-timbral case.”

### Inferences
A local split of one htdemucs_6s guitar stem into two guitars is being compared with a model that already saw separate classical-guitar targets. On the bleed-free real test, the weaker output in the strongest-first-guitar row is still under 1 dB SDR and about −3 dB SI-SDR. An SDR near 5 dB, on this paper’s own simulation, is what you get when the estimate is still about 0.6 target guitar and 0.4 the other guitar. That is not a clean lead stem. No weight for this head was on the code or data pages opened below, so this number is a ceiling from a paper, not a file the desktop app can run.

### Gaps
The HTML table for Table 3 was returned as one flattened row. The column order was checked against the properly gridded Table 4, whose GuitarDuets(R) None row matches the Table 3 real-only row cell for cell. SAR is quoted only where it sat in the same cell group. No listening test is in this HTML.

## GuitarDuets code and Zenodo record

### Takeaway
On 8 December 2026 the GitHub tree and the Zenodo record contain no model weights. The dataset record is CC BY 4.0. The code repository has no license. Neither the README nor the Zenodo description states 58.6 minutes of real audio and 106 minutes of synthetic audio. Those minute figures are on the arXiv HTML, not on the code or data pages.

### Cited Findings
Sources opened: [GitHub API repository](https://api.github.com/repos/mariosgly/guitarduets), [git tree `main`](https://api.github.com/repos/mariosgly/guitarduets/git/trees/main?recursive=1), [releases](https://api.github.com/repos/mariosgly/guitarduets/releases), [README](https://raw.githubusercontent.com/mariosgly/guitarduets/main/README.md), [pyproject.toml](https://raw.githubusercontent.com/mariosgly/guitarduets/main/pyproject.toml), and [Zenodo API record 12802440](https://zenodo.org/api/records/12802440).

Confirmed. Weights are not in the tree. `"truncated": false`. The file list is source, configs, and scripts. There is no `.pt`, `.ckpt`, `.pth`, `.th`, or `.onnx`. Releases returned `[]`. Repository `"size": 66`. `"pushed_at": "2026-03-16T13:37:03Z"`. The README separate command tells the user to pass a local path: `--checkpoint artifacts/checkpoints/train_guitarrecordings_time_freq/best.pt`.

Confirmed for the dataset license. Zenodo metadata `"license": {"id": "cc-by-4.0"}`. One file: `"key": "GuitarDuets.zip"`, `"size": 3534777196`, `"checksum": "md5:b4f03550a01f1dd35b9b3c258702b982"`. No weight file is in that file list.

Earlier claim of a code license: page shows none. GitHub API `"license": null`. The recursive tree has no `LICENSE` file. `pyproject.toml` has no license field. The README “THIRD-PARTY NOTICES” says Demucs code adapted into the repo is “Licensed under the MIT License.” That sentence is about Demucs, not a grant for this repository.

Earlier claim that the code or Zenodo page states 58.6 minutes real and 106 minutes synthetic: those two pages do not. README: “It contains around three hours of real and synthesized classical guitar duet recordings.” Zenodo description: “The dataset includes approximately three hours of real and synthesized classical guitar duet recordings.” The minute split is on the arXiv HTML opened above. Prose in section 2.2: “our dataset comprises 58.6 minutes of real data and 106 minutes of synthesized data, amounting to 164.6 minutes overall.” Table 2, “Total Dur. (mins)”: GuitarDuets(R) 58, GuitarDuets(S) 106. Table 1 duration cell for GuitarDuets: “2h 44min”.

### Inferences
There is still no checkpoint to drop into the local job. CC BY 4.0 is the dataset record’s license, and it does not put a trained two-guitar head on disk. The code tree cannot be treated as a licensed dependency until a license file exists.

### Gaps
The Zenodo zip was not downloaded, so the minutes were not remeasured from the wavs. The 58 versus 58.6 difference is inside the paper, between Table 2 and the prose, and was not resolved by opening the zip.

## Glytsos thesis NMF and Demucs

### Takeaway
The thesis PDF opened. On the table titled for `myTestSet`, unsupervised NMF is guitar 1 / guitar 2 SDR −2.663 / −1.890 and SIR −0.011 / 0.020. The unconditional Hybrid Transformer Demucs pair on the GuitarDuets test in that thesis is SDR 5.140 / 0.991.

### Cited Findings
Source opened: the NTUA PDF at `https://dspace.lib.ntua.gr/xmlui/bitstream/handle/123456789/60093/MusicSourceSeparationOnClassicalGuitarDuetsMariosThesisNTUA.pdf` (saved and text-extracted this pass, 20,746,461 bytes).

Confirmed. Table 6.1 caption: “NMF Algorithm Results on myTestSet”. Header: “Metric, Guitar 1, Guitar 2”.

- SDR −2.663, −1.890
- SI-SDR −41.364, −41.364
- SAR −34.257, −34.596
- SIR −0.011, 0.020
- ISR 6.801, −1.912

The earlier write-up quoted the SDR and SIR cells and did not quote SI-SDR. The SI-SDR cell is −41.364 for both guitars. The sentence after the table: “when dealing with sources that share closely matched timbres, such as classical guitars, the basis components generated by NMF may be too generic or "pure" to effectively distinguish between the subtle differences in sound characteristics that define each source.”

Confirmed as the thesis Demucs pair on the GuitarDuets test. Section 6.2.3: “all the different versions where trained and tested on the GuitarDuets Dataset.” Table 6.2, “Revised Results for Different DEMUCS Architectures”, Hybrid Transformer column: SDR “G1: 5.14” and “G2: 0.99”. Table 6.3, “Results for Model Trained on GuitarDuets”, column “Test GuitarDuets”: SDR “G1: 5.140” and “G2: 0.991”; SI-SDR “G1: 1.803” and “G2: 1.806”; SIR “G1: 10.186” and “G2: 4.935”. Table 6.13, column GD, reprints that SDR pair: “G1: 5.140” and “G2: 0.991”.

The highest G1 SDR in Table 6.13 is a different training mix. Column GD+NI: SDR “G1: 5.988” and “G2: 0.934”. The prose under that table: “The combination of ‘GuitarDuets+NI Dataset‘ for the first guitar (G1) yielded the highest SDR at 5.988.”

The leakage-free set is described earlier: “we recorded a specialized test set that is free from such leakage. This set, consisting of seven tracks, was created to ensure the absence of cross-feed between microphones. We leveraged this dataset for the model’s testing and validation phases.”

### Inferences
NMF on this classical duet test does not separate the two guitars: SIR is about 0 dB and SDR is negative. The thesis Demucs pair still leaves the second guitar near 1 dB SDR. That is the same shape as the later arXiv table, with different printed decimals, and it is still a classical, not a distorted-electric, pair. It does not give the desktop app a centered-twin separator.

### Gaps
The extracted text never writes the sentence “myTestSet is the seven leakage-free tracks.” Table 6.1 and section 6.2.4 use the name `myTestSet`. The seven-track sentence is a separate paragraph about testing and validation. Those were not tied by an explicit equating sentence in the pages read.

## Seetharaman 2DFT, DSD100 singing voice

### Takeaway
These are singing-voice scores on DSD100, not guitar scores. Table 1 Voice SDR is 2DFT (1, 35) 2.7 ± 1.6, REPET 2.2 ± 1.5, REPET-SIM 2.1 ± 1.5, and ideal binary mask 9.2 ± 2.7. The paper’s caption says the optimal 2DFT SDR is below REPET-SIM. The voice cell 2.7 ± 1.6 is above REPET-SIM’s 2.1 ± 1.5.

### Cited Findings
Source opened: [seetharaman_2dft_waspaa2017.pdf](https://pseeth.github.io/public/papers/seetharaman_2dft_waspaa2017.pdf). Title on the PDF: “MUSIC/VOICE SEPARATION USING THE 2D FOURIER TRANSFORM”. Evaluation section: “We evaluate our approach using DSD100 [20], a dataset consisting of 100 multitrack recordings of four sources - vocals, drums, bass, and other. We label the combination of the latter three sources the accompaniment. Our task is to separate the vocals from the accompaniment.” “We extract 30 second clips from each multitrack example.”

Table 1 caption: “SDR/SIR/SAR for the singing voice and the music accompaniment as extracted from the mixture.” Quoted Voice SDR cells:

- REPET-SIM: 2.1 ± 1.5
- REPET: 2.2 ± 1.5
- 2DFT (1, 15): 2.6 ± 1.5
- 2DFT (1, 35): 2.7 ± 1.6
- 2DFT (1, 100): 2.6 ± 1.5
- Ideal Binary Mask: 9.2 ± 2.7

The same table’s Music SDR cells, so the caption can be checked against both columns:

- REPET-SIM: 6.3 ± 2.7
- REPET: 5.0 ± 2.6
- 2DFT (1, 15): 5.7 ± 2.5
- 2DFT (1, 35): 5.1 ± 2.5
- 2DFT (1, 100): 4.4 ± 2.4
- Ideal Binary Mask: 14.9 ± 6.5

Confirmed for the voice cells the earlier write-up used: 2DFT neighborhood (1, 35) 2.7 ± 1.6, REPET 2.2 ± 1.5, REPET-SIM 2.1 ± 1.5, ideal binary mask 9.2 ± 2.7. The caption’s asterisk note: “The best performance for our system is indicated by an asterisk, while the best performance across all algorithms is indicated by boldface.” The text extraction shows an asterisk on 2DFT (1, 35) Voice SDR and on 2DFT (1, 15) Music SDR.

Earlier claim that the caption and the voice cell agree: the caption says “SDR for foreground and background sources for our optimal settings are higher than those of REPET, but lower than REPET-SIM.” The Voice SDR cell 2.7 ± 1.6 is higher than REPET-SIM’s 2.1 ± 1.5, not lower. The Music SDR cell at the music asterisk, 5.7 ± 2.5, is higher than REPET’s 5.0 ± 2.6 and lower than REPET-SIM’s 6.3 ± 2.7.

Earlier claim that the “± 2.7” beside 9.2 is labeled a standard deviation: the opened evaluation section and Table 1 caption do not define the ±. The only “standard deviation” sentence in the extracted text is about the peak-picking threshold: “the threshold, denoted by \(\gamma\), is set to the standard deviation of all \(|\tilde{X}(s, r)|\) values.” That sentence is not about Table 1.

### Inferences
A repetition mask added to the local guitar stem would be copying a singing-voice experiment. On DSD100 the voice column for this family sits near 2–3 against an ideal binary mask of 9.2 ± 2.7. The paper never scores guitar against guitar.

### Gaps
Boldface did not survive text extraction, so which cells are bold is not stated here. The ± symbol is printed and not defined in the passages read.

## Pati and Lerch 2017 solo detection

### Takeaway
On the GSD set of 60 songs and 355 minutes, the best reported solo detector is post-processed BSP at k = 4 s: F-measure 67.3%, precision 63.3%, recall 71.8%. Always labeling non-solo has micro-accuracy 74.7%. These are section labels, not a second waveform.

### Cited Findings
Source opened: [Pati and Lerch PDF](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf).

Test set, section 3: “A total of 60 full-length songs were chosen.” “We name this the GSD (Guitar Solo Detection) dataset.” “The dataset consists of 355 minutes of audio out of which nearly 75% constitutes the non-solo part and 25% constitutes the guitar solo.” Section 5: “The dataset was divided into 10 folds (6 songs each).” Texture windows are “length: 2 s”.

Confirmed. Table 1 caption: “Overall performance of the different feature combinations (Micro-Accuracy m, Macro-Accuracy M, Precision p, Recall r, f-measure f, and specificity S, R1 is the accuracy of the classifier if it classifies all data-points as non-solo), in BSP_PP case: k = 4s, all metrics are in %”.

BSP_PP column, the rightmost and the one the prose calls best:

- f 67.3
- p 63.3
- r 71.8
- m 82.6
- M 78.6

R1 column, always non-solo:

- m 74.7
- M 50.0
- p, r, and f printed as “-”

Abstract: “A macro-accuracy of 78.6% with a solo detection precision of 63.3% is observed for the best feature combination.” Prose: “The R1 micro-accuracy (which is the accuracy of the classifier if it classifies all the data points as non-solo) for this dataset would be 74.7%.” Pitch-only column P, precision p: 43.2. Prose: “the pitch-based features rely on predominant pitch only” and “The predominant pitch might be influenced by vocals and other instruments in many cases.”

### Inferences
A 2-second solo label on a full rock mix, even at the best F-measure in this table, does not remove the other guitar from an already-isolated stem. The always-non-solo micro-accuracy of 74.7% is the floor the paper itself uses to say that accuracy alone looks strong because most of the audio is not a solo.

### Gaps
None for the four requested figures. The PDF does not report an SDR.

## Rafii and Pardo REPET journal

### Takeaway
The journal task is music/voice separation. A guitar riff is named only as an example of a repeating background, next to a drum loop, under a vocal foreground.

### Cited Findings
Source opened: the TASLP PDF `Rafii-Pardo - REpeating Pattern Extraction Technique (REPET) A Simple Method for Music-Voice Separation - TALSP 2013.pdf` from `https://interactiveaudiolab.github.io/assets/papers/`. Header: “IEEE TRANSACTIONS ON AUDIO, SPEECH, AND LANGUAGE PROCESSING, VOL. 21, NO. 1, JANUARY 2013”. Title: “REpeating Pattern Extraction Technique (REPET): A Simple Method for Music/Voice Separation”.

Confirmed. Abstract: “Experiments on data sets of 1,000 song clips and 14 full-track real-world songs showed that this method can be successfully applied for music/voice separation.” The guitar sentence in the introduction: “The idea is to identify the periodically repeating patterns in the audio (e.g., a guitar riff or a drum loop), and then separate the repeating “background” from the non-repeating “foreground” (typically the vocal line).”

The 1,000-clip experiment is MIR-1K: “1,000 song clips” from “110 karaoke Chinese pop songs,” mixed at voice-to-music ratios, and scored as voice and music. No guitar-versus-guitar table is in the extracted text.

On the same PDF, the soft-mask sentence is: “We derived only a soft time-frequency mask as described in (4), because pilot experiments showed that the estimates sound perceptually better in that case.” The same settings paragraph applies “a high-pass filtering with a cutoff frequency of 100 Hz on the voice estimates” because “singing voice rarely happens below 100 Hz.”

### Inferences
A gated repetition mask on a guitar stem is an analogy to this voice-versus-music method. The paper’s guitar riff is the thing being removed as background, not one of two guitar outputs. The 100 Hz high-pass is a vocal-versus-bass prior.

### Gaps
The PDF text extraction dropped a few ratio numerals in the voice-to-music experimental settings, so those missing numerals are not filled in here. No guitar SDR was found to quote.

## Yamanishi, Muramatsu, Yoshida, GCCE 2025

### Takeaway
IEEE Xplore was not opened. The university abstract page did open and prints SDR −0.21 dB and 2.85 dB for two electric guitar parts with different timbres. That page does not link a PDF body, code, or weights.

### Cited Findings
IEEE page `https://doi.org/10.1109/GCCE65946.2025.11274787`, which redirected to `https://ieeexplore.ieee.org/document/11274787/`: not opened. The browser showed “Unusual Traffic Detected (Error 418)” and no abstract.

Source that did open: [Tokyo University of Science Pure record](https://tus.elsevierpure.com/en/publications/blstm-based-music-source-separation-method-for-separating-two-ele/). Quoted abstract: “In this study, we propose a source separation method based on a three-layer Bidirectional Long-Short-Term Memory to isolate two electric guitar parts with different timbres. Our method demonstrated stable separation performance regardless of the type of guitar, achieving Signal-to-Distortion Ratio scores of -0.21 dB and 2.85 dB for the respective guitar parts, outperforming conventional methods.”

The same record lists pages 1344–1346, three pages, in “GCCE 2025 - 2025 IEEE 14th Global Conference on Consumer Electronics”. “Access to Document” contains only `10.1109/GCCE65946.2025.11274787`. No code repository and no weight file are linked on that page.

Confirmed for the SDR pair on the abstract that opened: −0.21 dB and 2.85 dB, different timbres, three-layer BLSTM. The body was not opened, so this pass cannot say what test set those two numbers use.

### Inferences
Even the abstract’s pair is two electric guitars of different timbres, and the weaker score is negative. The desktop app cannot run this model: no weights were linked on the page that opened, and the body that might have pointed to weights was not opened.

### Gaps
Paper body: not opened. Test set, code, and weights inside the PDF: not opened. A web search did not return an author code repository that was then opened; unrelated guitar-amp and violin/piano repositories were not used.

## JASP 2014 listening test

### Takeaway
The Springer page opened in full. It is not paywalled. In the 12-musician test, leftover interference scored highest and closest to the intact mix, and the artifact version was the most disturbing solo for practice. A second test, with 10 musicians and clean original tracks, is a different comparison: they preferred real separated tracks over the original mix.

### Cited Findings
Source opened: [Springer article 10.1186/1687-6180-2014-23](https://link.springer.com/article/10.1186/1687-6180-2014-23). The fetch returned the article through section 6, not an abstract stub.

Confirmed. Section 5.1: “A total of 12 subjects conducted the listening test which took place in the music practice room at Fraunhofer IDMT. The subjects were all intermediate to advanced musicians from 15 to 34 years old: 4 guitar players, 3 bass players, 3 piano players, 1 trumpet player, and 1 saxophonist.” They rated “how comfortable they felt practicing the musical piece” on a 0 to 100 scale while playing.

Section 5.2: “For both the solo and accompaniment tracks, the highest mean scores were obtained by the interference signal, being the mean values in both cases, very close to the ones obtained by the mix. This evidences the importance of preserving the signal’s quality with a minimum of introduced artifacts, regardless of the fact that traces of the other source are still present. Mean values for the solo show that users find the artifacts signal most disturbing during practice time. Subjects’ comments after the listening test emphasized the fact that artifacts are distracting and make it more difficult to keep the rhythm.”

The interference version is defined as “the sum of the original source signal and an interference signal. The interference signal in this case is the backing track, whose loudness was adjusted to that of the target.” The artifacts version is a sparse 1% time-frequency resynthesis added to the clean target so that it “sounds like clicks, breaks, and musical noise.”

The numeric means for interference, artifacts, target, and the authors’ own separation are not printed in the text. They are described as Figure 9a. Those means are not invented here.

A second test on the same page is not the interference-versus-artifacts result. “A total of 10 subjects conducted this test.” “Results clearly show that subjects prefer having the possibility of playing with separated tracks than with the original mix.” Those tracks are “the original solo and accompaniment tracks (obtained from the multi-track recordings).” Quoted means: “The separated tracks obtained a mean value of 95.22 and a confidence interval of only 3.3. The mixture obtained a mean value of 62.88 with a slightly large confidence interval of 14.87.”

### Inferences
The 12-musician result is the one that matches a refusal: when the split would add artifacts, musicians practicing along preferred a signal that still contained the other part. The 95.22 versus 62.88 result is a preference for clean original multitracks over the mix. It is not evidence that a damaged two-guitar split is better than leaving the stem alone.

### Gaps
Figure 9a’s numeric means for interference and artifacts were not in the text extraction. The page was not paywalled, so this is a missing figure readout, not a blocked abstract.
