# What to do for an honest lead-versus-rhythm split

Scope of these notes: published listening evidence and published numbers for one laptop app that already isolates a guitar stem and then tries to split it. The app was not re-measured from its repository. It isolates one guitar from a full mix (default Meta `htdemucs_6s`; optional guitar finetune, BS-RoFormer, SCNet, bass-bleed high-pass), then may split that stem using pan, width, a high-versus-low cut near 400 Hz as a last resort, or a "this section is a solo" timeline. A weak cue keeps one Guitar track. Labels can be swapped. It runs one song at a time on 8–16 GB of RAM. It cannot call Moises, MVSEP, or any other separation API. A new model can ship only as a weight file with a public URL, a hash, and a license that allows a desktop product.

## What did practicing musicians prefer, interference or artifacts, and has a later test asked guitarists about this?

### Takeaway

In the only practice test that compared the two, musicians rated a solo track that still contained the other part as more comfortable to play with than a track full of clicks, breaks, and musical noise. A clean split of the original multitracks was strongly preferred to the mix, and that second result does not apply to an imperfect split. No listening test from 2018–2026 was found that asks guitarists about solo-versus-accompaniment quality or about separating two guitars from each other.

### Cited Findings

- The 2014 test used 12 intermediate-to-advanced musicians, ages 15–34: 4 guitarists, 3 bassists, 3 pianists, 1 trumpet, 1 saxophone. They practiced in a room at Fraunhofer IDMT on AKG K701 headphones and rated comfort from 0 to 100 (Bad 0–20, Poor 20–40, Fair 40–60, Good 60–80, Excellent 80–100). Material was commercial multitracks that cannot be released. The algorithm under test was monaural and monophonic: "Only the single-channel or monaural separation problem is addressed where no spatial or panning information can be used," and "the solo instrument is assumed to play only one note at a time." — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- Three artificial distortions were built so each one carried a single fault. Artifacts: keep a random 1% of the target's time-frequency coefficients and add that back to the clean target; the paper says this "sounds like clicks, breaks, and musical noise." Interference: add the backing track after matching its loudness to the target, so the target itself stays intact. Target distortion: low-pass the source at 3.5 kHz and set 20% of the time-frequency coefficients to zero. A fourth version was the authors' own separator. The original mix was always available. — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- "For both the solo and accompaniment tracks, the highest mean scores were obtained by the interference signal, being the mean values in both cases, very close to the ones obtained by the mix." For the solo, "users find the artifacts signal most disturbing during practice time." Comments "emphasized the fact that artifacts are distracting and make it more difficult to keep the rhythm." For backing tracks, "target distortions are most disturbing," because the low-passed versions made "onsets and bass notes" less clear and players wanted "a clear bass to follow." The authors' own solo tracks "received the lowest mean values." Figure 9a shows the means and 95% confidence intervals; the prose does not print those means. — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- Section 6 states the design consequence in the authors' words: quality requirements for solo and backing "are different," "higher APS and TPS scores for the solo" are what a practice tool should chase, and "minimizing interference from other sources in the solo signal does not play a major role." — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- A second test, with 10 musicians (3 guitarists) and the original multitrack solo and backing, let players mix the two freely. Separated original tracks scored a mean of 95.22 (confidence interval 3.3) and the mix scored 62.88 (confidence interval 14.87). The paper calls this "a hypothetical scenario" that assumes "very high-quality separation can be achieved." Players liked the split because they could mute the solo, leave a little solo in for reference, or rebuild the mix. — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- The same ranking is repeated in Cano's thesis: in the solo evaluation the interference signal scored highest, closely followed by the mix, and artifacts were "the most disturbing type of distortion"; in the backing evaluation the target signal was the lowest. — [Cano thesis, EURASIP](https://theses.eurasip.org/wp-content/uploads/cano-ceron-estefania-pitch-informed-solo-and-accompaniment-separation.pdf)
- GuitarDuets (ISMIR 2024) is the same-instrument guitar study. Its last sentence is: "Finally, we aim to conduct extensive listening tests, which will help in further shedding light into both the performance of the various approaches we compare, and the significance of objective metrics within the context of monotimbral audio source separation." Those tests are planned, not reported. — [Glytsos, Garoufis, Zlatintsi, and Maragos, arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- A 2025 listener study that was opened compares SDR-style metrics with human ratings on MUSDB18. Stems are vocals, bass, drums, and other. Guitar is named as an example of a source and as something inside "other," and the text notes that bass onsets often coincide with rhythm-guitar transients. It is not a guitarist test of solo versus accompaniment, and it is not a two-guitar test. — [Musical Source Separation Bake-Off, arXiv:2507.06917](https://ar5iv.labs.arxiv.org/html/2507.06917)
- Moises sells Lead Guitars and Rhythm Guitars as a Premium/Pro server feature and describes "the first-ever model that accurately separates lead and rhythm guitars." The announcement and the help page that were opened give no SDR, SIR, SAR, or listening-test number. The help page says a user may pick combined Guitars, or Acoustic and Electric, or Lead and Rhythm, and may not combine those choices in one pass. — [Moises announcement, 24 April 2024](https://moises.ai/newsroom/product-announcements/new-guitar-separation-models/); [Moises help, updated 1 September 2026](https://help.moises.ai/hc/en-us/articles/29530520103324-Which-instruments-can-be-separated-on-the-Premium-plan)

Searches that returned no guitarist listening test of solo-versus-accompaniment, or of two guitars, in 2018–2026:

- `guitarist listening test solo accompaniment separation 2018` — hits were the 2014 Cano paper, a 2018 perceptual-dimensions study (snippet only: 10 listeners, not opened), and SiSEC 2018 (snippet only: 34 listeners choosing a singing-voice algorithm on 13 songs, not opened).
- `monotimbral guitar separation subjective listening test` — hits were GuitarDuets (listening tests still planned), a 2011 SiSEC protocol paper, the 2025 bake-off above, a 2022 MUSHRA-efficiency paper (snippet only: 10-second harmonic excerpts, not opened), and Cano 2014 again.

### Inferences

- For the track a player is trying to learn, leftover bleed is the distortion they tolerated. Clicks, holes, and musical noise are the distortion they rejected, because those break timekeeping. A centered split that punches holes in a guitar is the condition this test ranked as worse than leaving both guitars in one track.
- The 95.22 versus 62.88 result is evidence that a real split is worth showing. It is evidence about original multitracks. Using it to justify an imperfect lead-versus-rhythm label reverses the paper.
- Cano's players were learning a monophonic melody against a different accompaniment, on purpose without pan. The result still binds the centered-twin case, because that case is also "two parts, no spatial cue." It does not by itself prove that a hard left-versus-right split sounds good.

### Gaps

- Figure 9a’s exact mean comfort scores for interference, artifacts, target, and the authors' algorithm are not printed in the HTML. Only the ranking and the second test’s two means are in the prose.
- Full texts of the 2018 perceptual-dimensions paper, the SiSEC 2018 subjective paper, and the 2022 MUSHRA paper were not opened. They are not cited as evidence. Nothing in the snippets indicates they asked guitarists to compare two guitar parts.
- Songsterr was not opened in this pass. No claim about its guitar audio is made here.
- No opened paper reports a listening test in which guitarists compared a same-instrument split with the unsplit stem while playing.

## Which published numbers describe a cleaner guitar stem, and which describe two guitars from one stem?

### Takeaway

The numbers that look like "about 5–9 dB of guitar SDR" are guitar-versus-the-rest-of-the-mix. The only opened numbers for two guitars from one stem are the GuitarDuets tables, where the second guitar's SI-SDR on real classical duets is negative. Those columns must not be compared with each other, and neither column is a lead-versus-rhythm listening result.

### Cited Findings

Stage-one column: one guitar stem versus the rest of the mix.

- On a 24-track held-out split of MoisesDB v0.1, full-track BSS metrics, `shifts=0`, the model card reports stock `htdemucs_6s` at guitar SDR 8.42 dB, SIR 20.41 dB, SAR 6.28 dB, and `htdemucs-6s-guitar-ft` at SDR 8.73 dB, SIR 21.30 dB, SAR 6.65 dB. Deltas: SDR +0.31 dB, SIR +0.89 dB, SAR +0.37 dB. The card calls the SIR gain "guitar clarity and bleed rejection." The same page labels the metrics "self-reported." — [adityalakhani/htdemucs-6s-guitar-ft](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- The card's limitation, in its words: "Heavy multi-guitar polyphony: When a mix contains 3+ overlapping guitars (lead + rhythm + acoustic), the model extracts all of them into a single stem — it does not separate individual guitar layers from each other. This is by design." It also says high-gain metal with cymbal wash is only reduced, not removed, and that synth pads can bleed into the guitar stem. — [adityalakhani/htdemucs-6s-guitar-ft](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- The card says the checkpoint is Apache 2.0, the base `htdemucs_6s` weights are MIT, and "MoisesDB data is used in compliance with Moises.ai's research licensing terms; raw audio data is not redistributed." The download named on the card is `guitar_htdemucs_6s.pt`. — [adityalakhani/htdemucs-6s-guitar-ft](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- The MVSEP guitar leaderboard, as returned for this session on 8 December 2026, is also guitar versus other. Top row: disband.io, guitar SDR 9.1555, other SDR 16.1262. BS Roformer SW (UVR5.6), id 9245: guitar 9.0120, other 15.9828. Demucs 6s, id 6733: guitar 5.2489, other 11.9397. Moises Guitar (2025), id 9243: guitar 6.9382, other 13.8228. A separate MVSEP algorithm page lists Demucs4HT (6 stems) at guitar 5.22 / other 12.19 and "BS Roformer SW" at guitar 9.05 / other 16.02. — [MVSEP guitar leaderboard](https://mvsep.com/quality_checker/leaderboard/guitar); [leaderboard page 2](https://www.mvsep.com/quality_checker/leaderboard/guitar?page=2); [leaderboard sorted by other, Moises row](https://www.mvsep.com/quality_checker/leaderboard/guitar/?sort=other); [MVSEP guitar algorithm page](https://mvsep.com/algorithms/17)

Stage-two column: two guitars from one mixture.

- GuitarDuets Table 3, train on the real and synthesized subsets and not on GuitarSet, evaluated on the bleeding-free real test set: guitar 1 SDR 5.882 dB, SI-SDR 4.315 dB, SAR 8.488 dB, SIR 11.706 dB; guitar 2 SDR 0.920 dB, SI-SDR −3.133 dB, SAR 0.896 dB, SIR 4.104 dB. — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- Across that table, guitar 2's SI-SDR stays negative. The least-bad guitar-2 SI-SDR in the unconditional table is −1.198 dB (train on GuitarSet only). Training on real GuitarDuets only gives guitar-2 SI-SDR −3.536 dB. Training on synthesized only gives −4.052 dB. — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- With ground-truth note labels on the synthesized set and both Demucs branches conditioned, guitar 2's SI-SDR reaches 0.154 dB. With estimated notes on the real set, guitar 2's SI-SDR is −3.291 dB. The abstract says predicted notes "result only in marginal improvement." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- The authors' own reading of the gap: "the first guitar exhibited a decent SDR, while the second often fell below a threshold of 1 dB. This pattern suggests that the algorithm may be effectively separating the first guitar by identifying it as the primary source, whereas it perceives the second guitar as background noise, or merely an auditory artifact." Amplitudes of the two guitars were "on the same scale." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- On metric meaning, they mixed a reference guitar with a second signal at ratio α. Reaching SDR 5 took α near 0.8 when the second signal was a piano rendering of the same notes, and α near 0.6 when the second signal was the other guitar. "The timbral similarity between the two guitars introduces a challenge for the metrics to accurately assess the quality of separation." They warn that "direct comparison of our results with SDR values achieved across different datasets may not be appropriate." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)

### Inferences

- A leaderboard guitar SDR near 9 dB, and the finetune's 8.73 dB, describe a cleaner single guitar stem. They do not describe a lead stem and a rhythm stem. The finetune card says the opposite of a split: overlapping guitars come out as one stem.
- Moises Guitar at 6.94 dB on MVSEP is a guitar-versus-other entry on that site. It is not a published error for Moises Lead versus Rhythm. The product pages still show no error number for that feature.
- Stock `htdemucs_6s` at 8.42 dB on the card and Demucs 6s at 5.25 dB on MVSEP are different test sets. Subtracting them is not a finding.
- Guitar 2's SAR of 0.896 dB on the best-SDR training mix sits next to the authors' phrase "auditory artifact." That is the distortion Cano's players ranked as the worst thing to practice with. The inference is the link between those two sources. Neither source tested this app's mask.

### Gaps

- Licenses, public URLs, and hashes for disband.io, Satolep, MLSLABS, and the UVR BS-RoFormer checkpoints were not opened. This pass cannot clear any of them for a desktop product.
- The card states Apache 2.0 for the finetune file and a research license for MoisesDB audio. It does not say whether shipping the checkpoint inside a desktop installer satisfies the dataset terms. That question is open.
- No opened paper reports SDR, SIR, or SAR for "lead guitar versus rhythm guitar" on rock or pop mixes.

## What listening test would tell this app whether to keep a gated repetition mask?

### Takeaway

Keep the mask only if guitarists, playing along, find the peeled tracks more comfortable than the unsplit guitar stem on clips that really do contain a loop under a changing line, and only if the mask stays silent on clips that do not. The published scores are singing-voice scores. They are not a pass line for guitar.

### Cited Findings

- Seetharaman, Pishdadian, and Pardo (WASPAA 2017), Table 1, on 30-second DSD100 clips mixed to mono (vocals against drums + bass + other): REPET voice SDR is printed as 2.2 ± 1.5 dB. The same table's first column is REPET-SIM 2.1 ± 1.5 dB and RPCA 2.3 ± 1.5 dB. The ideal binary mask's voice SDR is 9.2 ± 2.7 dB. The prose says these systems separate "a periodic repeating background (accompaniment) from a non-periodic foreground (vocals)." — [Seetharaman, Pishdadian, and Pardo, WASPAA 2017](https://pseeth.github.io/public/papers/seetharaman_2dft_waspaa2017.pdf)
- Rafii and Pardo (2013) define REPET as a repeating-period estimate, a median repeating-segment model, and a soft time-frequency mask. They write that the median needs "at least three segments," and that pilot tests found the soft mask "perceptually better" than a binary mask. On their longer songs, the extended method had "a minimum median of 5.1 repetitions" inside a window. They also write that GNSDR on MIR-1K can look strong for a 100 Hz high-pass that "obviously yields very bad" scores for the accompaniment, and that this made them doubt GNSDR as a single dataset score. The bar values in their Figure 2 did not survive text extraction. — [Rafii and Pardo, IEEE TASLP 2013](https://zafarrafii.com/Documents/Journals/Rafii-Pardo%20-%20REpeating%20Pattern%20Extraction%20Technique%20(REPET)%20A%20Simple%20Method%20for%20Music-Voice%20Separation%20-%202013.pdf)
- Seetharaman et al. add that if REPET's period "is off by even one frame, the performance of the separation will be sub-optimal." — [Seetharaman, Pishdadian, and Pardo, WASPAA 2017](https://pseeth.github.io/public/papers/seetharaman_2dft_waspaa2017.pdf)
- Cano's players rejected clicks, breaks, and musical noise because those made the rhythm harder to keep, and they accepted interference that left the target intact. Comfort anchors were 0–100 with the five verbal bands above. — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)

### Inferences

The test below is a design for this app. It is not a published result, and it assigns no guitar SDR.

Clips. Eight excerpts, each about 10–15 seconds, taken from the guitar stem the app already made, so the question is the peel and not the first-stage mix:

1. A looping rhythm figure under a lead line that keeps changing. This is the case the mask is for.
2. A second song of the same kind, different tempo, so one lucky song cannot pass the mask.
3. A looping lead riff over a rhythm part that changes. The mask will tend to call the loop the background. The listener may swap labels. The part they were asked to learn has to be the one that becomes easier.
4. Two guitar lines that both keep changing. No stable period.
5. One guitar only.
6. A figure that repeats fewer than three times in the window.
7. Two centered guitars that share a chord rhythm and play different voicings at the same time. This is the false friend.
8. Clip 1 again with the period estimate deliberately shifted by one analysis frame.

Raters. Four to six guitarists, the guitar count in Cano's first test was four. They play the named part on headphones. They may mute and solo. One question: how comfortable is it to learn the part I named? Scale 0–100 with Cano's anchors (Bad through Excellent). Ask them to say whether anything clicks, drops out, or makes the pulse harder to hold.

Pass. On clips 1–3, the median comfort of the two-track mask is higher than the unsplit stem, and nobody describes clicks, breaks, or musical noise as making the rhythm harder. On clips 4–6 the app shows one Guitar track. Clip 8 failing the comfort comparison is expected and does not count as a pass.

Fail. Median comfort of the split is not higher than the unsplit stem, or a guitarist describes rhythm-breaking artifacts, or clips 4–6 come out as two tracks.

The mask must refuse, and the screen must keep a single Guitar track, when any of these is true: the estimated period is unstable or is shifted enough that the two outputs turn into holes; the window holds fewer than three repetitions (Rafii and Pardo's minimum for a median model); either output is mostly clicks, breaks, or musical noise; the two outputs are nearly the same waveform; the excerpt is one guitar; both lines change. Clip 7 refuses with the centered-twin rule even if a period is detected, unless this same comfort test has already shown guitarists prefer the peel to the unsplit stem without rhythm-breaking artifacts. A pass on clips 1–3 does not license clip 7.

Do not set the pass line at 2 dB, 2.2 dB, or any other SDR. The 2.2 ± 1.5 dB figure is vocals against a band on DSD100.

### Gaps

- Rafii and Pardo's 2013 GNSDR bar heights are in a figure. This pass could not read a numeric GNSDR off the PDF text. The "around 2–3 dB" description matches the 2017 table's voice SDR for REPET (2.2 ± 1.5 dB), which is a later paper and a different dataset (DSD100, not MIR-1K).
- Later columns of that 2017 table (SIR and SAR) were scrambled by PDF extraction. They are not cited.
- No singing-voice paper opened here tested a repetition mask on two guitars. No guitar SDR is stated or implied.

## Is training on GuitarDuets worth a laptop user's wait?

### Takeaway

No. On the paper's own bleeding-free real duets, the second guitar remains around −3 dB SI-SDR, the authors say the network treats that guitar as an artifact, they have not run a listening test, and they have not released weights. A laptop user waiting on an 8–16 GB machine, one song at a time, cannot turn that dataset into a shippable desktop model.

### Cited Findings

- Real data: 27 duets, 58.6 minutes, mostly Modern Classical, Nuevo Tango, and Romantic, four classical guitars, one quiet room, one microphone per guitar. "This approach, while essential for the integrity and realism of the dataset, introduced a challenge with cross-microphone sound bleeding. This crossover of sound presented a significant concern, as it compromises the isolation of the individual guitar tracks, impacting the quality of the dataset." The bleed-free test set is 7 tracks, duration 39 ± 13 seconds. Synthesized data adds 106 minutes from a nylon-string sample library and MuseScore MIDI. Total 164.6 minutes. "Despite the inherent realism of the real recordings, their small duration could prove problematic for network training, whereas the single recording setup utilized could import biases." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- Guitar 2 SI-SDR is −3.133 dB for the training mix the abstract presents as the improvement (real plus synthesized, no GuitarSet), with guitar 2 SAR 0.896 dB and SDR 0.920 dB. The authors write that the second guitar "often fell below a threshold of 1 dB" and that the model "perceives the second guitar as background noise, or merely an auditory artifact." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- They also write that SDR and SI-SDR run higher for guitar-versus-guitar mixtures than for guitar-versus-piano at the same mix ratio, so "direct comparison of our results with SDR values achieved across different datasets may not be appropriate." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- On GuitarSet they write: "GuitarSet’s structure, with distinct solo and accompaniment parts, oversimplifies the separation task due to the distinct role of each guitar. Also, the lack of timbral differences between the two guitars prevents the networks from focusing on timbral cues." — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- "Finally, we aim to conduct extensive listening tests…" — those tests are not in the paper. — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- The model is a Hybrid Transformer Demucs modified to emit two stereo guitars. The opened GitHub repository page (`mariosgly/guitarduets`) shows no release and no weight file. A search snippet says the code can train and can "run separation with a saved checkpoint." The paper does not say that a checkpoint was released. — [GitHub mariosgly/guitarduets](https://github.com/mariosgly/guitarduets); [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- Even the helpful condition, ground-truth note labels, is reported on the synthesized nylon set (guitar 2 SI-SDR 0.154 dB). Estimated notes on real duets leave guitar 2 at SI-SDR −3.291 dB. — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)

### Inferences

- Training this architecture on this dataset is a training project. It is not something an 8–16 GB laptop can do while the user waits for one song. After that project, the paper's own second guitar is still the part the network treats as an artifact, on classical nylon duets, with no listening test and no weight file that meets the public-URL-plus-hash-plus-desktop-license rule.
- A rock lead and a rock rhythm guitar are a worse match for this dataset than the paper's own test. The authors already say GuitarSet's solo-versus-comping layout oversimplifies the task. Distorted, panned, studio-mixed twin guitars are further away, not closer.
- The metric warning cuts against optimism. Same-timbre SDR looks better than it is. A reported −3 dB SI-SDR is the optimistic direction of a number the authors do not trust for cross-dataset comparison.

### Gaps

- The GitHub HTML fetch did not include the README body, so "no weights" rests on the paper's silence, the repository page showing no release, and the absence of a public weight URL. A checkpoint hidden in Git LFS would not have been visible.
- No opened source gives the GPU hours or the RAM required to train their Demucs. The "laptop user's wait" conclusion uses the app constraint (8–16 GB, one song at a time) together with the paper's results. It does not use a measured training time.

## What should the product say when both guitars are centered and playing at the same time?

### Takeaway

Say that the split did not happen, and leave one Guitar track on screen. The listening evidence says a damaged split is a worse practice track than both parts still together. The evidence also says a genuinely clean split is worth having, so the sentence should describe this case, not separation in general.

### Cited Findings

- Interference (the other part still in the track, the target otherwise intact) received the highest mean comfort for both solo and backing practice. Artifacts (clicks, breaks, musical noise) were the most disturbing solo condition and made the rhythm harder to keep. The authors' imperfect solo separator scored lowest. — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- Players preferred original separated tracks (mean 95.22) to the mix (mean 62.88) only in the test the authors call hypothetical, where "very high-quality separation" is given. — [Cano, Dittmar, and Schuller, JASP 2014](https://link.springer.com/article/10.1186/1687-6180-2014-23)
- The same-instrument network "perceives the second guitar as background noise, or merely an auditory artifact," with guitar-2 SI-SDR −3.133 dB on the real bleeding-free test, and the authors have not yet listened. — [Glytsos et al., arXiv:2507.01172](https://arxiv.org/html/2507.01172)
- The stage-one finetune "does not separate individual guitar layers from each other." — [adityalakhani/htdemucs-6s-guitar-ft](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft)
- Moises offers the two labels as a server product and publishes no error number on the pages opened here. — [Moises announcement](https://moises.ai/newsroom/product-announcements/new-guitar-separation-models/)

### Inferences

Wording that stays inside the evidence:

"Both guitars are in the center and playing at the same time. Splitting them would add clicks, dropouts, and musical noise, and practicing musicians rated that kind of damage as worse than still hearing the other part. This stays one Guitar track."

Show one fader. Do not show Lead and Rhythm. Do not offer a label swap on a single track. Do not describe a cut near 400 Hz as the split: Cano's worst backing condition was a smoothed, low-passed target whose onsets and low notes had been damaged, and a high-versus-low cut is that kind of damage. The 400 Hz number itself was not tested in any opened paper.

Avoid two nearby claims. "Separation never helps" fights the 95.22 result, which was about clean original tracks. "We separated lead and rhythm" fights the first test, the GuitarDuets second-guitar result, and the finetune card.

### Gaps

- No opened listening test used the words "lead" and "rhythm," a 400 Hz crossover, or centered electric guitars. The sentence above generalizes from solo-versus-accompaniment practice and from a classical-duet separator. That generalization is labeled as an inference.
- The right length of the sentence, and whether guitarists dismiss it, was not tested.

## Which actions are worth taking, in order?

### Takeaway

Five actions. The first is to keep refusing centered twins and to say so. The next three are small listening tests that can kill a weak split without a new model. Training on GuitarDuets is the action to decline.

### Cited Findings

The ranking uses only the findings already cited above: Cano's interference-over-artifacts result and the hypothetical clean-split result; GuitarDuets' guitar-2 SI-SDR of −3.133 dB, the artifact sentence, the metric warning, the unrun listening tests, and the missing weights; the finetune card's +0.31 dB SDR and +0.89 dB SIR on 24 songs, its self-reported label, and its statement that overlapping guitars stay one stem; REPET's voice SDR of 2.2 ± 1.5 dB on DSD100 and the three-segment minimum for a median model; Moises' lack of an error number; MVSEP's guitar-versus-other table, which is a different task and, for the top rows, an unknown desktop license.

### Inferences

1. Do nothing and keep refusing centered twins, and show the sentence in the previous section.

- Who it helps: centered twins.
- Evidence: interference beat artifacts and beat the authors' own separator for practice comfort; the only strong preference for two tracks used original multitracks; GuitarDuets leaves the second guitar at −3.133 dB SI-SDR and calls that behavior an artifact; the stage-one finetune refuses this split by design; Moises sells the labels and publishes no error number.
- Cost: no new weights.
- A bad idea if: the same refusal also hides a hard pan or a section where one guitar is actually alone, or the sentence says separation is useless. Those other cases are actions 2 and 3. This action is only the centered, simultaneous case.

2. Run the repetition-mask listening test, and let it refuse.

- Who it helps: looping riff.
- Evidence: the only opened scores are singing-voice scores (REPET voice SDR 2.2 ± 1.5 dB on DSD100 vocals-versus-band). Rafii and Pardo require at least three repeats for the median and found a soft mask less damaging than a hard one in pilots. Cano's pass/fail, for a player, is comfort versus rhythm-breaking artifacts, not SDR.
- Cost: a listen test. No new weights.
- A bad idea if: the mask is kept because a voice SDR was near 2 dB, or a pass on a true loop is used to split centered twins, or clip 7 is allowed to override action 1 without its own comfort win.

3. Run the same comfort test on the cues that can be honest, and take the near-400 Hz cut out of anything labeled lead versus rhythm.

- Who it helps: panned guitars; solo-then-rhythm.
- Evidence: Cano deliberately ignored pan ("no spatial or panning information can be used") and assumed one monophonic melody, so those cues are outside the failed condition. Their clean-multitrack test says a real split is worth the faders. Their backing result says a smoothed, low-passed target was the worst accompaniment. A high-versus-low cut near 400 Hz is that kind of damage, presented as two parts.
- Cost: a listen test. No new weights. Clips: two hard left-versus-right stems, two user-marked solo sections with rhythm before and after, and one centered section that today falls through to the 400 Hz cut. Same guitarists, same 0–100 comfort question, unsplit stem as the reference. Pass for pan or for the solo timeline: higher median comfort than the unsplit stem, without rhythm-breaking artifacts. The 400 Hz cut fails closed: if it does not win that comparison, it is not shown as Lead and Rhythm. It may remain an unnamed experiment, or it may be dropped. This test does not license centered twins.
- A bad idea if: one obviously panned chorus is treated as proof for every song, or the 400 Hz cut stays and only the label changes.

4. Listen to stock `htdemucs_6s` against the guitar finetune on the single stem.

- Who it helps: centered twins, because they will live with one track; panned guitars and solo-then-rhythm, because those splits run on whatever stem stage one produced. It does not create a lead-versus-rhythm split.
- Evidence: the card's own deltas are SDR +0.31 dB, SIR +0.89 dB, SAR +0.37 dB on 24 MoisesDB tracks, self-reported, `shifts=0`. SAR moving up means the card does not claim an interference-for-artifacts trade. The same card says multi-guitar mixes stay one stem, and that metal-plus-cymbals and synth pads remain hard. MVSEP's higher guitar SDRs are guitar-versus-other on another set. They are not a license to treat 9 dB as this app's number, and the top checkpoints were not cleared for a desktop license in this pass.
- Cost: a listen test. No new weights if the published `guitar_htdemucs_6s.pt` is the file under test. The card already gives a public URL and an Apache 2.0 claim; the hash still has to be recorded, and the MoisesDB research-license sentence is unresolved for a shipped installer.
- A bad idea if: +0.31 dB is announced as a cleaner lead, the finetune becomes the default before guitarists prefer it on songs that include high-gain cymbals or synth pads, or an uncleared MVSEP checkpoint is downloaded because its leaderboard row is higher.

5. Decline a GuitarDuets training project.

- Who it would have been aimed at: centered twins.
- Evidence: the limitation sentences quoted in the training section, guitar-2 SI-SDR −3.133 dB, SAR 0.896 dB, no listening test, no released weight, classical nylon rather than a studio rock mix, and a metric the authors say is flattering for two guitars.
- Cost of doing it: a training project, then still no file that meets the public-URL, hash, and desktop-license rule. Cost of declining: no new weights.
- A bad idea to decline only if a later checkpoint, with a desktop-compatible license, wins the same play-along comfort test against the unsplit stem. That checkpoint is not in the paper, and it was not on the repository page that was opened.

### Gaps

- No opened study ranks these five actions. The order is an inference: stop the false claim first, then test the one unsupervised peel that might match a real loop, then test the cues the app can already justify, then check a small stage-one delta by ear, and do not spend a training project on a second guitar the authors already describe as an artifact.
- Whether guitarists would accept a slightly artifacted split in exchange for being able to mute one part, the thing they liked in Cano's clean test, is exactly what actions 2 and 3 measure. It is not answered by the papers.
