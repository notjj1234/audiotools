# Solo versus rhythm time boundaries

Notes for a later coding agent. Date of reading: 8 December 2026. No new model is recommended. A window in which both guitars play in the center stays one track.

PDFs opened on 8 December 2026:

- Pati and Lerch, AES Semantic Audio 2017: [PDF](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Foulon, Roy, and Pachet, CMMR 2013: [PDF](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- Mauch, Fujihara, Yoshii, and Goto, ISMIR 2011: [PDF](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- Fuhrmann, Herrera, and Serra, Journal of New Music Research 2009: [DOI page, full text](https://doi.org/10.1080/09298210903406632)
- Ullrich, Schlüter, and Grill, ISMIR 2014, opened only to separate structure-boundary tolerances from solo detection: [PDF](https://archives.ismir.net/ismir2014/paper/000271.pdf)

## What post-processing did Pati and Lerch use, and does a shorter window flicker?

### Takeaway

Pati and Lerch label 2-second texture windows, then post-process with a length-3 dilation followed by a length-3 erosion, and then keep only contiguous solo segments longer than k = 4 seconds. They do not median-filter the label sequence. On full songs that post-processing is the published best case: solo F-measure 67.3%, precision 63.3%, recall 71.8%. Neither they nor Foulon use the word flicker. Foulon does show that 50 ms frames without aggregation are less accurate (average F-measure 0.87) than the same classifier aggregated over 1.5-second chunks (mean F-measure 0.96 on the guitar it was trained toward).

### Cited Findings

- The classifier input is a texture window of length 2 s with 50% overlap. Inside each window they aggregate short-time features by the median and the standard deviation. The short-time blocks are 46 ms with 50% overlap. That median is a feature statistic, not a filter on the solo/non-solo labels. — [Pati and Lerch 2017, §4 and Fig. 3](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Post-processing, in their words: the SVM output is passed through dilation then erosion “to break disjoint segments and connect adjacent segments.” Dilation convolves an all-ones mask of length 3. Erosion then convolves an all-ones mask of length 3 divided by 3. A sample is solo if that result is greater than 1. A grouping step then keeps only contiguous segments longer than k seconds. — [Pati and Lerch 2017, §4.4](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- The reported system uses k = 4 s. Table 1 caption: “in BSP_PP case: k = 4s”. They say k “can be tuned to the task requirements.” — [Pati and Lerch 2017, §4.4 and Table 1](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Full-song metrics, macro-averaged per song, 10-fold by song, 60 full-length rock songs (355 minutes; about 25% solo). Without post-processing (BSP): precision 57.5%, recall 69.9%, F-measure 63.1%, macro-accuracy 76.7%. With post-processing (BSP_PP, k = 4 s): precision 63.3%, recall 71.8%, F-measure 67.3%, macro-accuracy 78.6%, micro-accuracy 82.6%, specificity 85.4%. They describe the precision gain as “almost 5%” and attribute it to fewer false positives. — [Pati and Lerch 2017, Table 1 and §6](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Confusion counts for BSP_PP, k = 4 s: true non-solo 13216, false solo 2228, missed solo 1410, true solo 4001. — [Pati and Lerch 2017, Table 2](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Their annotation rule already excludes short licks. A solo must have the guitar in the foreground, improvised phrases that do not generally repeat, and length greater than 2 measures. A lick is “usually less than 1–2 measures.” In the dataset the median solo is about 35 s, the shortest annotated solo is 6 s, and the longest is 2 minutes. — [Pati and Lerch 2017, §3](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- They do not compare shorter and longer texture windows, and they do not say that a shorter window flickers. — [Pati and Lerch 2017](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Foulon classifies 50 ms frames (75% overlap) and then aggregates them. Without aggregation, average F-measure on the selected steady-state frames is 0.87. They call that “not sufficient” and add aggregation because the frame classifier “is not accurate enough.” With a 1.5 s chunk (one 4/4 bar at 160 bpm), mean F-measure on the held-out songs of the same guitar is 0.96. Figure 4: F-measure rises as the chunk grows through 1, 1.5, 2, 3, and 4 s and “reach[es] a plateau at about .98.” The paper does not use the word flicker and does not give the F-measure at each of those lengths. — [Foulon, Roy, and Pachet 2013, §3.3–3.4 and §4.4](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- Fuhrmann, on classical solo-versus-ensemble rather than rock guitar, say the difference features “are very noisy” and apply a moving-average of five seconds “to get rid of the feature fluctuations.” Five seconds for both the smoother and the threshold length is “a good trade-off between acceptable temporal resolution for peak picking and a good reduction of the fluctuations.” A median filter is used only to form the dynamic threshold; they do not state its length. — [Fuhrmann, Herrera, and Serra 2009, boundary estimation and parameter estimation](https://doi.org/10.1080/09298210903406632)

### Inferences

- The app’s 2-second labels sit where Pati and Lerch’s SVM sits, before their post-process. The published gain from that post-process is real and modest: F-measure 63.1% to 67.3%, precision 57.5% to 63.3%. It is not a sample-accurate boundary fix. Their label grid is a 2 s window hopped by 1 s.
- Reading their masks as a sum of three labels, then a three-point average, then a threshold of greater than 1: an isolated Lead label is removed, and a single non-Lead label between Lead labels is filled. That is an inference from the mask definition, not a result they tabulate. A coding agent should implement the masks as specified and check this on a short label string before trusting it.
- k = 4 s is safe on their dataset because every annotated solo is at least 6 s. The same gate deletes a Lead run shorter than 4 s. That is the published way to stop a short lick being called a solo, and it is also how a short fill gets eaten.
- “Shorter windows flicker” is not a published measurement. The supported claim is narrower: Foulon’s unaggregated 50 ms decisions are less accurate, and Fuhrmann’s unsmoothed difference curve fluctuates until a 5 s average is applied.

### Gaps

- No ablation in Pati and Lerch separates the length-3 morphology from the 4 s minimum. The Table 1 jump is the whole post-process.
- They never publish a flicker rate, a run-length histogram, or a shorter-window comparison.
- Foulon’s Figure 4 plateau of about 0.98 is not broken down by window length in the text.

## What boundary error, in seconds, do solo-detection papers report, and which smoother cuts false onsets without eating a short fill?

### Takeaway

No solo-detection paper opened here reports a mean boundary error in seconds. The only solo paper that states a time tolerance is Fuhrmann, Herrera, and Serra 2009: a boundary counts as correct if it falls less than 2 seconds from the annotation. Their joint system then has boundary precision 0.37 and recall 0.59. None of the opened solo papers publish an odd median length, a hysteresis pair, or a hangover time. The operation that removes an isolated false Lead window is Pati and Lerch’s length-3 mask. The operations that eat a short fill are their k = 4 s rule and Fuhrmann’s 5-second grouping, which the authors say fails on sections of 1 to 5 seconds.

### Cited Findings

- Fuhrmann, Herrera, and Serra: “we consider a boundary as correctly detected if the absolute time difference between the estimate and the true boundary is smaller than two seconds.” They call 2 s “less than one bar” in 4/4 at 90 bpm, “set ad hoc.” This is a hit window, not a reported average error. — [Fuhrmann, Herrera, and Serra 2009, evaluation metrics](https://doi.org/10.1080/09298210903406632)
- At that 2 s tolerance, boundary candidates alone: precision 0.21, recall 0.74. After label assignment and merging neighbours of the same class: precision 0.37, recall 0.59. Frame scores for the joint system: solo frames correct 74%, non-solo frames correct 85%, correct decisions 77%. — [Fuhrmann, Herrera, and Serra 2009, Table 4](https://doi.org/10.1080/09298210903406632)
- They name the failure on short events: “A typical error is that the system does not segment very short sections ranging from one to five seconds.” The cause they give is the 5-second segment-frame: it “can blur sections which are entirely covered by one grouping window,” including when “the solo instrument is not playing continuously.” — [Fuhrmann, Herrera, and Serra 2009, overall performance](https://doi.org/10.1080/09298210903406632)
- Oversegmentation is the larger error. OS(p) is 65% for the classifier and 52% for the joint system; US(p) is 15% and 22%. They say oversegmentation “occurs more than two times more often than undersegmentation,” so a true segment is more often split into short spurious pieces of the opposite class. Merging same-class neighbours is what reduces that split. The penalty factor p = 0.8 is ad hoc. — [Fuhrmann, Herrera, and Serra 2009, Table 4 and discussion](https://doi.org/10.1080/09298210903406632)
- Label smoothing in that paper is morphological filtering “to remove segments, which are too short, and to promote longer ones,” citing Lu, Wang, and Zhang 2004 and Castleman 1996. No kernel length is given. Not opened: those two citations.
- Pati and Lerch never report a boundary time error. Metrics are per texture window. — [Pati and Lerch 2017, §5–6](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Mauch and colleagues report frame precision, recall, accuracy, and specificity for solos, plus a segmentation accuracy for vocals only. Segmentation accuracy is one minus the minimum of the directional Hamming divergences (Harte), not an error in seconds. Best vocal segmentation accuracy in the paper is 72.4%. No solo boundary error in seconds is given. Their temporal model is an SVM-HMM of order 1 (the next state depends only on the previous state). They do not publish transition penalties, hysteresis, or hangover. — [Mauch et al. 2011, §4–5 and Table 2](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- The only sub-second short-segment rule in Mauch is on the reference, not the detector: background segments shorter than 0.5 s are merged into the preceding region. — [Mauch et al. 2011, §4](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- Ullrich, Schlüter, and Grill 2014 is music-structure boundary detection (chorus, verse), not solo detection. Opened so it is not confused with the solo result. On a SALAMI subset their CNN reaches boundary F-measure 0.46 at ±0.5 s (prior 0.33) and 0.62 at ±3 s (prior 0.52). — [Ullrich, Schlüter, and Grill 2014](https://archives.ismir.net/ismir2014/paper/000271.pdf)

### Inferences

- A 2 s hit tolerance means a boundary 1.9 s early still scores as correct. It does not mean their typical error is 2 s, and it does not mean a 2 s window labeler is already that accurate. Pati and Lerch’s 1 s hop cannot place a boundary more finely than that grid, and they never measured the offset.
- False solo onsets in these papers show up as extra short segments (Fuhrmann oversegmentation; Pati and Lerch’s false-positive drop after post-processing). The published small operator is the length-3 dilate-then-erode. It is the one that can delete a one-window false Lead and close a one-window hole.
- A short fill of 1–5 s is exactly the event Fuhrmann say their 5 s window blurs, and exactly the event Pati and Lerch’s k = 4 s deletes. Duration cannot tell a false lick from a real fill of the same length. Keeping the 2 s window, applying only the length-3 mask, and not applying k = 4 s is the combination that cuts an isolated false onset and still leaves a Lead run that survives that mask. A fill that occupies only one 2 s label is removed by that same mask. No opened paper offers a third rule that saves the one-window fill and rejects the one-window false solo.
- Do not invent hysteresis or hangover times. They are absent from the opened solo papers.

### Gaps

- Mean, median, or percentile boundary error in seconds: not reported by Pati and Lerch, Mauch et al., Foulon et al., or Fuhrmann et al.
- Odd median length on solo/non-solo labels: not reported. Fuhrmann’s median filter has no published length, and it smooths a threshold, not the labels.
- Hysteresis thresholds and hangover times for solo labels: not found in the opened papers.
- Lu, Wang, and Zhang 2004 was not opened, so the morphological kernel Fuhrmann borrowed is unknown.
- Ullrich’s ±0.5 s and ±3 s figures must not be quoted as solo-detection error.

## Does vocal-stem silence have a published precision, or is it only a heuristic? Mauch’s 61.1%.

### Takeaway

Vocal-stem silence as a solo cue has no published precision in the papers opened here. It is a heuristic. Mauch and colleagues’ 61.1% is the frame precision of a four-feature SVM-HMM for instrumental solos on full mixes, not the precision of “the vocal is absent, therefore this is a solo.”

### Cited Findings

- Best instrumental-solo result, extended model, all four features (FMRH): accuracy 89.8%, precision 61.1%, recall 51.9%, specificity 95.2%. Solos are 12.6% of frames. A random classifier that marks 12.6% of frames as solo has precision 12.6%. — [Mauch et al. 2011, §5.2, Table 2, and the abstract](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- The four features are ordinary MFCCs (M), pitch fluctuation of the predominant F0 (F), MFCCs of a resynthesized predominant melody (R), and normalized harmonic amplitudes (H). The melody comes from PreFEst on the full mix. There is no separated vocal stem. Features are computed at 100 Hz and then low-pass filtered and downsampled to 10 Hz. — [Mauch et al. 2011, §2 and §4](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- Pitch fluctuation alone is a poor solo detector: precision 22.4%, recall 4.5%, accuracy 86.0%, specificity 97.7%. The authors’ reason: “pitch fluctuation is high for vocals as well as instrumental solos.” — [Mauch et al. 2011, Table 2 and §5.2](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- Single-feature solo precision from the same table: H 29.8%, R 46.5% (recall 40.6%), M 52.5% (recall 29.0%), F 22.4%. Combinations: FM 53.8%, FMR 57.7%, FMRH 61.1%. The prose says R alone is “substantially better” than M. On this table that is true for recall (40.6% versus 29.0%) and not for precision (46.5% versus 52.5%) or accuracy (86.6% versus 87.7%). — [Mauch et al. 2011, Table 2 and §5.2](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- When several expressive sources are active, the annotators “chose to annotate the predominant voice (with precedence for vocals).” A guitar line under a vocal is not labeled as the solo. — [Mauch et al. 2011, §3](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- Pati and Lerch, citing this paper, write “a best case accuracy of 89.8% with a precision and recall of 61.1% & 51.9%” on “112 full length pop songs.” Mauch’s own count is 112 annotated songs and 102 songs used in the experiments. The percentages match Table 2. — [Pati and Lerch 2017, §2](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf); [Mauch et al. 2011, §3–4](https://ismir2011.ismir.net/papers/PS2-11.pdf)
- Pati and Lerch’s own pitch features have the same hole: they “contain no information about which instrument is actually contributing to the predominant pitch. The predominant pitch might be influenced by vocals and other instruments in many cases.” Pitch features alone are worse than their baseline spectral features (precision 43.2% versus 54.1%). — [Pati and Lerch 2017, §6 and Table 1](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Best vocal-activity accuracy in Mauch is 87.2% (simple FMRH), with precision 88.7% and recall 92.1%. That number is singing-versus-not-singing, not solo detection, and not a stem-energy threshold. — [Mauch et al. 2011, Table 1](https://ismir2011.ismir.net/papers/PS2-11.pdf)

### Inferences

- A silent vocal stem can support a Lead decision the way Mauch’s annotation gives vocals precedence: if the vocal is present, do not let pitch movement mark Lead. The converse, “vocal stem is silent, therefore Lead,” is not measured. Instrumental verses, intros, and rhythm-guitar breaks are also vocal-silent.
- Quoting 61.1% as the precision of the app’s vocal-stem rule would mis-cite the paper. That figure needs predominant-melody timbre features and an SVM-HMM. Those are a different system. This note does not recommend adding them.
- The published number for “vocals stealing the pitch” is the 22.4% solo precision of pitch fluctuation alone.

### Gaps

- No opened paper reports precision or recall for “vocal stem energy below a threshold ⇒ guitar solo.”
- Smit and Ellis 2007 was not opened. Pati and Lerch summarize it as solo-voice precision and recall “of around 70%” by cancelling one periodicity. That is not a vocal-stem rule. — summary only, via [Pati and Lerch 2017, §2](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- Mauch do not say what fraction of their false solos are vocals. The 22.4% is the clue they publish; a confusion between vocal frames and solo frames is not tabulated.

## Five concrete changes for a 2-second window labeler

### Takeaway

Use five rules on the labels and features the app already computes. Each one below names the paper result and the failure it targets. Do not add a classifier, a melody extractor, or a new separation model. Do not copy a whole window into Lead when both guitars are in the center.

### Cited Findings

1. Close one-window holes, and do not follow that with a 4 s delete if a short fill must remain. Apply Pati and Lerch’s dilation (all-ones length 3) then erosion (all-ones length 3, divided by 3), and keep Lead only where the result is greater than 1. Stop there. Failure mode: a real solo split in half by one non-Lead window. The same threshold removes an isolated Lead window. Adding their k = 4 s is a different decision: it is what took solo precision from 57.5% to 63.3% and F-measure from 63.1% to 67.3%, and it deletes every contiguous Lead shorter than 4 s. Their shortest annotated solo is 6 s, so that delete did not remove true solos in their set. It does remove a short fill. — [Pati and Lerch 2017, §3, §4.4, Table 1](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)

2. Leave the decision window at 2 s. Do not replace it with a 5 s segment. Fuhrmann, Herrera, and Serra state that 5 s grouping “does not segment very short sections ranging from one to five seconds” and blurs a solo that is not continuous. Failure mode: a short lick or a short fill absorbed into the surrounding section, or a solo with a short rest merged across the rest. Their joint boundary recall at the 2 s tolerance is 0.59 after that merging, down from 0.74 for the raw candidates. — [Fuhrmann, Herrera, and Serra 2009, overall performance and Table 4](https://doi.org/10.1080/09298210903406632)

3. If the vocal stem is active in the window, ignore pYIN voiced probability and pitch movement as Lead evidence. Failure mode: vocals stealing the pitch. Mauch et al. report solo precision of 22.4% and recall of 4.5% for pitch fluctuation alone, because vocals fluctuate too, and their annotators give vocals precedence when sources compete. Pati and Lerch report the same hole for predominant pitch and a pitch-only precision of 43.2%. This is a veto on a feature the app already has. It is not a license to mark Lead from vocal silence alone; that precision is not published (see the previous section). — [Mauch et al. 2011, §3, §5.2, Table 2](https://ismir2011.ismir.net/papers/PS2-11.pdf); [Pati and Lerch 2017, §6 and Table 1](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)

4. If the window contains both a chord-like texture and a single-note line, leave it as one guitar track. Do not call the whole window Lead, and do not copy it into a second Lead waveform. Failure mode: both guitars playing, including both in the center, forced into Lead. Foulon, Roy, and Pachet detect a mixed bass-and-chord chunk only when the two class weights are each above 20% and below 80%, and they say this works for the non-overlapping pattern. “In the (frequent) case when they overlap, the classifier performance drops sharply.” They give no numeric drop. The 20% and 80% figures are their example (“say, 20%”), not a tuned optimum. Fuhrmann independently: a “duet” in which a second instrument has similar loudness is indicated as ensemble, “as there is no predominating instrument.” — [Foulon, Roy, and Pachet 2013, §6.2](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf); [Fuhrmann, Herrera, and Serra 2009, overall performance](https://doi.org/10.1080/09298210903406632)

5. Do not let register alone mark Lead when the pitch is in C3–E3. Keep the window rhythm unless chroma concentration and pitch movement agree. Failure mode: a rhythm note, or a low lick, labeled Lead because of pitch height. Foulon, Roy, and Pachet: the classifier “uses the YIN pitch as a strong hint to distinguish the melody from the bass,” melody can be low, bass can be high, and “notes with intermediary pitches (e.g. in the range C3–E3)” are where that hint fails. There is no high-level phrase model in their window. — [Foulon, Roy, and Pachet 2013, §6.3](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)

### Inferences

- Change 1 is the time smoother. Change 2 is the refusal to “fix” flicker by lengthening the window to 5 s. Together they match the evidence: short spurious labels are the common error, and a multi-second minimum is what deletes a fill.
- Change 4 is the centered two-guitar case. Overlap makes the frame scores untrustworthy, so the safe published behavior is one track, not a pan split and not a whole-window copy into Lead.
- Change 3 and change 5 both stop a single cue (pitch movement, register) from outvoting the rest. That matches how the weak single features behaved: pitch fluctuation alone and pitch-only features are the low-precision solo detectors in the two rock/pop papers.

### Gaps

- No paper tests these five rules as a stack on separated guitar stems. Foulon’s F-measures near 0.95 are one guitar at a time, in bass, chord, or melody takes. Pati and Lerch already warn that this “performance of the algorithm on actual songs involving other instruments is unknown.” — [Pati and Lerch 2017, §2](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)
- The 20/80 band was not optimized. Using it as a hard threshold is an implementation of their example, not a reported operating point.

## Foulon 2013: bass and chords “drop sharply” when they overlap. What does that mean for a window with both a chord and a single-note line?

### Takeaway

The sentence is in the paper, and it is about simultaneous notes, not about a fast alternation. Their mixed-mode rule works for a Bossa nova pattern in which bass and chords do not overlap. When bass and chords sound together, “the classifier performance drops sharply.” A 2-second window that contains a chord and a single-note line at the same time is that failure case: the monophonic pitch features are not a reliable vote, and the window must not be copied wholesale into Lead.

### Cited Findings

- Verbatim context: the hybrid rule “represents only a particular case of the Bossa nova playing mode, in which bass and chords do not overlap. In the (frequent) case when they overlap, the classifier performance drops sharply.” — [Foulon, Roy, and Pachet 2013, §6.2](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- The non-overlap rule, same section: before winner-take-all, compute each class’s share of frames, ignoring probabilities. If bass and chords are each greater than, “say, 20%” and lower than 80%, call the chunk the mixed class. They show this on a pattern where the two modes alternate. — [Foulon, Roy, and Pachet 2013, §6.2](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- Frame features are monophonic in design: YIN pitch (absolute aperiodicity threshold 0.2), YIN inharmonicity, harmonic-to-noise ratio with a stated fundamental of 185 Hz, and spectral spread. Frames are 50 ms so that a frame holds “no more than one musical event.” They discard silence with a noise gate at −13 dB and discard transients when the RMS of the first 10 ms and the last 10 ms differ by 6 dB or more, because their classifiers “fail to classify correctly the frames that contain transients.” — [Foulon, Roy, and Pachet 2013, §3.1–3.2](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- A related single-note failure, same discussion: “long chord decays (say, more than 5 s), when only one note keeps sounding,” fall outside the method. They did not implement the onset-based fix they suggest. A chord tail can look like a melody. — [Foulon, Roy, and Pachet 2013, §6.1](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- Winner-take-all ignores order. Low melody notes and high bass notes are confused because pitch is a strong cue. The cited trouble range is C3–E3. — [Foulon, Roy, and Pachet 2013, §6.3](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- Numbers they do publish are for unmixed takes. One-song training, 1.5 s chunks, mean F-measure 0.96, 0.941, 0.854, and 0.839 across four guitars. Mixed-guitar training, minimum F-measure across songs and guitars 0.941 in the best cell of Table 3, and they summarize the floor as 0.968 per guitar. MIDI comparison on one guitar, larger training: audio F-measures 0.965 bass, 0.969 chords, 0.969 melody. These are not overlap numbers. — [Foulon, Roy, and Pachet 2013, Tables 1, 3, and 6](https://www.francoispachet.fr/wp-content/uploads/2021/01/foulon2013classification.pdf)
- Pati and Lerch’s gloss: average F-measure “around 95%,” single guitar only, behavior on real multi-instrument songs unknown. — [Pati and Lerch 2017, §2](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Pati_Lerch_2017_A-Dataset-and-Method-for-Electric-Guitar-Solo-Detection-in-Rock-Music.pdf)

### Inferences

- Alternation inside the window (a chord, then a single-note line, not together) is the case their 20–80% rule was written for. The right label is “mixed,” not Lead. Copying the whole 2 s window into Lead erases the chord half.
- Simultaneous chord plus single-note line is the case they say drops sharply. YIN returns one pitch. Inharmonicity and harmonic-to-noise ratio were chosen to tell polyphony from a single line, and that distinction fails when both are present. A high pYIN voiced probability in that window is not evidence of a solo.
- A chord decay longer than about 5 s that leaves one ringing note is a separate false Lead: the window can look like a single-note line because the other chord tones have died. Their paper flags it and does not measure it. A practical guard that stays inside their warning: if the window continues a chord onset and the chroma is still chord-like at the start, do not flip the tail to Lead just because one note remains. That guard is an inference from §6.1, not a tested algorithm.
- Two centered guitars are the same shape as their overlap case plus Fuhrmann’s equal-loudness duet. One track. No second Lead waveform unless a pan or width split already worked, which is the app’s existing rule and is outside these papers.

### Gaps

- No precision, recall, or F-measure is given for the overlapping case. “Drops sharply” is qualitative.
- The paper’s audio is one guitar playing one mode at a time, plus a discussion of Bossa nova. It is not a rock mix and not two guitar stems.
- They do not measure how often a chord decay of more than 5 s is labeled melody.
