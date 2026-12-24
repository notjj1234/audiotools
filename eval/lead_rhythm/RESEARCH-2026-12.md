# Lead / rhythm guitar split — research note (2026-12-21)

Research only. No code, threshold, or UI change. This note updates the 2026-08-24 verdict in [RESEARCH.md](RESEARCH.md) against primary sources opened on 2026-12-21.

Current engine, from `PROJECT_TREE.md` and `src/audio_to_tab/lead_rhythm.py`: opt-in split of an already isolated guitar stem. Order is temporal, then spatial or mid/side. A high-versus-low register cut is withheld. Melody fallback is gated. When the split is not confident, one Guitar stays. Desktop and website share this engine.

Blooming failure used below: Yorushika *Blooming in That Summer*. Mid/side emitted. Lead is thin and drops out in wide vocal sections (0:50–1:00 lead share ~0.1%; 1:20–1:30 ~0.3%). Highs above 3 kHz mostly stay on Rhythm. The mixer message lists temporal times even though temporal failed and the emit was mid/side. MelBand guitar refine did not restore that missing lead (170 s clip: lead share 9.0% → 9.2%). Full Speed Boy stays one Guitar. Yorushika *言って。* mid/side worked (lead centered, rhythm wide).

## 1. What changed since 2026-08-24

The August sentence “there is **no public drop-in checkpoint** that outputs lead vs rhythm guitar” is **replaced for downloadability, and confirmed for a shippable drop-in**.

Downloadable community weights that name Lead and Rhythm already existed before 2026-08-24. The August note missed them.

- `listra92/MyModels` hosts `misc/model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` (337,073,664 bytes; LFS SHA-256 `b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef`) and `misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml`. The config lists instruments `Lead` and `Rhythm`, sets `target_instrument: Lead`, and sets `num_stems: 1`. Repo created 2024-10-09; last modified 2026-08-13. The model card license tag is `openrail++`. The same repo also stores unrelated image-generation files. Whether that card license covers these guitar weights, and who trained them, is [uncertain]. Sources: [Hugging Face API](https://huggingface.co/api/models/listra92/MyModels), [file tree](https://huggingface.co/api/models/listra92/MyModels/tree/main/misc), [config](https://huggingface.co/listra92/MyModels/resolve/main/misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml).
- `noblebarkrr/mvsepless_resources` rehosts the same Mel-Band file as `mel_band_roformer/mbr_lead_rhythm_guitar_listra92.ckpt`, plus a second checkpoint `htdemucs/demucs4_lead_rhythm_guitar_drypaint.ckpt` (109,822,623 bytes). The Demucs config lists instruments `lead` and `rhythm`. The Hugging Face API for this repo has no license tag and no model card. Last modified 2026-12-05. Sources: [API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources), [MelBand config](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml), [Demucs config](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint_config.yaml), [htdemucs tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/htdemucs).
- `Acapellas/mvsepless_resources` is a later mirror, created 2026-12-12. Its file list includes the same two lead/rhythm checkpoints. The Hugging Face page has no model card, and the API has no license tag. Source: [API](https://huggingface.co/api/models/Acapellas/mvsepless_resources), [model page](https://huggingface.co/Acapellas/mvsepless_resources).
- Hugging Face model search for the query `lead rhythm guitar` returned `[]` on 2026-12-21. The files above are not discoverable by that search string. Source: [search API](https://huggingface.co/api/models?search=lead%20rhythm%20guitar&limit=20).

What did **not** appear: a paper, official model card, or license that shows either community checkpoint is a verified lead/rhythm separator on a public test set. The filename fragment `sdr_3.2232` is a filename, not an independently reported evaluation.

Verified items published or updated after 2026-08-24:

- MVSep still lists hosted **MVSep Lead/Rhythm Guitar** (`sep_type` 101): two-stage SDR 9.21, one-stage SDR 9.02. March 2026 news called it a demo. The API page does not publish weights. Source: [MVSep API](https://mvsep.com/full_api), [March 2026 news](https://www.mvsep.com/news/67).
- `dshdaaf/separation-models` (created 2026-10-06, last modified 2026-11-11) is a preservation copy. It credits the Mel-Band lead/rhythm files to “Dry Paint Dealer Undr”, says they were copied from `listra92/MyModels`, and states that where the author stated no license, none is claimed. Card license: `other`. Source: [model card](https://huggingface.co/dshdaaf/separation-models).
- Sound Razor (repo created 2026-10-05) runs the listra92 Mel-Band checkpoint on an already isolated guitar stem, predicts lead, and writes rhythm as input minus lead. The README says bleed between the two guitar outputs remains, and that weight provenance and redistribution terms are unverified. Source: [README](https://raw.githubusercontent.com/pedromtcosta/sound-razor/master/README.md).
- Who Plays What (arXiv 2026-11-22) separates same-instrument players from video. Audio-only MVSep Mega stayed at or below 0.30 dB median SDR on the URMP same-instrument test. The 58-player test set is violins, violas, flutes, trumpets, and saxophones. No guitar. Paper license CC BY-NC-SA 4.0. Dataset card CC BY-NC 4.0. Code repo MIT. Sources: [arXiv](https://arxiv.org/abs/2611.29411), [dataset card](https://huggingface.co/datasets/amaai-lab/who_plays_what), [GitHub API](https://api.github.com/repos/AMAAI-Lab/who_plays_what).
- DeFormer (arXiv 2026-12-16; weights on Hugging Face, last modified 2026-12-18) emits 12 instrument-family stems, including one `e_guitar` and one `ac_guitar`. It does not emit lead versus rhythm. Weights are CC-BY-NC 4.0 and gated behind an access form. Training used an internal ~15k-song corpus that is not released. Sources: [arXiv](https://arxiv.org/abs/2612.27220), [model card](https://huggingface.co/facebook/DeFormer), [LICENSE](https://raw.githubusercontent.com/facebookresearch/DeFormer/main/LICENSE).
- ISMIR 2026 accepted-paper list has guitar transcription papers (TART; playability-aware audio-to-tablature) and general separation papers (diffusion/consistency refinement; live-separation datasets; binaural metrics). No accepted title is a lead/rhythm or two-guitar waveform split. Source: [accepted papers](https://ismir2026.ismir.net/accepted-papers).
- ISPACS 2026 (27–30 Oct 2026) has a six-stem TFC-TDF-UNet paper that adds guitar and piano stems on MoisesDB. The abstract separates guitar as one source, not lead versus rhythm. No checkpoint or license was found on the IEEE abstract page. Source: [DOI](https://doi.org/10.1109/ispacs70819.2026.11813249).
- Stem Fission (arXiv 2026-12-17) reports four-stem MUSDB18-HQ results. The abstract does not claim lead/rhythm guitar. Source: [arXiv](https://arxiv.org/abs/2612.27694).

GuitarDuets is unchanged as a trained method and still has no public checkpoint. The GitHub repo license field is null. The README says to train, then separate with a local `best.pt`. Last push 2026-03-16. Zenodo holds the dataset zip only (CC BY 4.0), not weights. On the bleeding-free GuitarDuets(R) test set, the best real-guitar SDR row in Table 3, trained on GuitarDuets(R)+GuitarDuets(S), is G1 SDR 5.882 / SI-SDR 4.315 and G2 SDR 0.920 / SI-SDR −3.133. The paper says the second guitar often fell below 1 dB SDR and may be treated as background, even though the two guitars have similar average amplitude. Sources: [arXiv HTML](https://arxiv.org/html/2507.01172), [GitHub API](https://api.github.com/repos/mariosgly/guitarduets), [README](https://raw.githubusercontent.com/mariosgly/guitarduets/main/README.md), [Zenodo](https://zenodo.org/records/12802440).

GuitarSet is the closest public role-labeled guitar set, and it is still not a two-guitar mix. The site says each of 6 players recorded the same 30 lead sheets twice: comping first, then soloing over that player’s own comping. Zenodo lists the dataset as CC BY 4.0. The GuitarDuets paper says this solo/comping structure oversimplifies separation because the roles are distinct and both parts are the same guitar. Sources: [GuitarSet site](https://guitarset.weebly.com/), [Zenodo](https://zenodo.org/records/3371780), [GuitarDuets HTML](https://arxiv.org/html/2507.01172).

## 2. Method table

| Method | Source URL | What it separates | License | Desktop fit (8–16 GB) | Relevance to the Blooming dropout |
| --- | --- | --- | --- | --- | --- |
| Current DSP: temporal, then spatial or mid/side | `src/audio_to_tab/lead_rhythm.py`; `PROJECT_TREE.md` | Two guitar roles from one guitar stem, when gates pass. Mid/side assumes a centered part versus a wide part. | Repo code. No new weights. | Already the shipped path. | This is the path that emitted Blooming. Mid/side keeps centered energy as the lead candidate and sends wide energy, including highs above 3 kHz, to Rhythm. That matches the observed dropout if the missing lead is wide, doubled, or reverbed. The mixer listing temporal times after a mid/side emit is an engine/UI reporting bug, not a research result. |
| Mel-Band RoFormer lead/rhythm, listra92 filename | [listra92 config](https://huggingface.co/listra92/MyModels/resolve/main/misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml); [ckpt tree](https://huggingface.co/api/models/listra92/MyModels/tree/main/misc); [noblebarkrr config](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml) | Configured to predict a `Lead` target from stereo 44.1 kHz audio. Sound Razor applies it to an isolated guitar stem and forms Rhythm as the residual. | listra92 card: `openrail++`. noblebarkrr: no license tag. Sound Razor: weight terms unverified. Whether `openrail++` is a grant for these weights is [uncertain]. | File is 337 MB. Sound Razor measured ~1.4 GiB peak on a 43 s guitar stem, CPU, Apple M2 Max. Full-song RAM on an 8 GB machine is [uncertain]. Repo already runs MelBand guitar refine; this checkpoint was not run here. | Only downloadable candidate that names Lead. It does not key on pan, so it is the one method that could keep a wide or doubled lead. No public listen or SDR on Blooming. Filename SDR 3.2232 is not an evaluation. A one-stem Lead predictor can also carve a fake Lead out of a single guitar. |
| HTDemucs lead/rhythm, drypaint filename | [config](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint_config.yaml); [tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/htdemucs) | Config lists `lead` and `rhythm` as the two instruments. | No license on the hosting repo. Author and training data [uncertain]. | File is 110 MB. Inference RAM [uncertain]. | Same role as the Mel-Band file: a possible pan-independent split. No paper, no model card, no measured Blooming result. |
| MVSep Lead/Rhythm Guitar, hosted | [API](https://mvsep.com/full_api); [news](https://www.mvsep.com/news/67) | Hosted split into lead-guitar and rhythm-guitar. Two-stage SDR 9.21; one-stage SDR 9.02, as printed by MVSep. Input is described as a track; whether the one-stage model expects an already isolated guitar stem is [uncertain]. A community note attributes to ZFTurbo that two-stage first extracts guitars. That note is not the MVSep API. | Service terms. Weights not published on the API page. | Not a local desktop checkpoint. | Useful only as a later offline listen, if terms allow. Cannot ship. SDR numbers are MVSep’s own and were not reproduced here. Whether it keeps a wide, reverbed lead is [uncertain]. |
| GuitarDuets HTDemucs, two classical guitars | [arXiv HTML](https://arxiv.org/html/2507.01172); [repo](https://github.com/mariosgly/guitarduets); [Zenodo](https://zenodo.org/records/12802440) | Two classical-guitar streams from a duet mixture. Roles are guitar1 / guitar2, not lead / rhythm. | Dataset CC BY 4.0. Code repo license null. No public checkpoint. | Training code exists. Nothing to download and run. Classical nylon duets are a different domain from electric rock leads. | Closest published failure mode for a quiet second guitar: Table 3 best R+S row is G2 SDR 0.920 dB. That is a classical-duet number, not a Blooming measurement. The paper also says SDR/SI-SDR can overstate monotimbral separation. |
| GuitarSet solo / comping | [site](https://guitarset.weebly.com/); [Zenodo](https://zenodo.org/records/3371780) | One acoustic guitarist: a comping take, then a solo take over that player’s own comping. Not two simultaneous guitars in a band mix. | CC BY 4.0. | Dataset only. No separator. | Role labels exist, but the GuitarDuets paper says this layout oversimplifies separation. It does not test Blooming’s wide, doubled, or reverbed lead. |
| GCCE 2025 BLSTM, two electric guitar parts | [DOI abstract](https://doi.org/10.1109/gcce65946.2025.11274787) | Two electric guitar parts with different timbres. Abstract names lead and rhythm as the motivating case. SDR −0.21 dB and 2.85 dB. | No weights, code, or license found. Full PDF not opened; method details beyond the abstract are [uncertain]. | No checkpoint. | Timbre-different electric parts are closer to rock than GuitarDuets. Published SDR is too weak to treat as a Blooming fix. |
| SpaIn-Net (ICASSP 2022) | [arXiv](https://arxiv.org/abs/2202.07523) | Stereo sources, including two guitar tracks, conditioned on a user-supplied panning angle. | Paper license not restated here. Code/weights for this repo [uncertain]. | Needs a pan angle. Not a drop-in. | Helps only when the two guitars occupy different pans. Blooming’s failure is the wide-lead case that mid/side already mishandles. |
| Banquet / hyperellipsoidal queries / QSCNet | [Banquet via QSCNet related work](https://arxiv.org/abs/2512.15532); [hyperellipsoid paper](https://arxiv.org/abs/2501.16171); [QSCNet](https://arxiv.org/abs/2512.15532) | Query-conditioned extraction of MoisesDB instrument classes, including distorted and clean electric guitar. Not lead versus rhythm roles. | Banquet weights and license were already flagged uncertain in August. Hyperellipsoid paper license CC BY-NC-SA 4.0. | Query models need a reference clip or embedding. Extra stack. | A “lead guitar” query is still a timbre/class query unless the training labels are roles. August already marked untrained role queries [uncertain]. No newer source shows a lead-role query that keeps a quiet wide lead. |
| DeFormer, 12 stems | [arXiv](https://arxiv.org/abs/2612.27220); [HF card](https://huggingface.co/facebook/DeFormer) | Full mix → drums, bass, vocals, piano, acoustic guitar, electric guitar, wind, pitched percussion, keys, sitar, sfx, strings. One electric-guitar stem. | CC-BY-NC 4.0. Access form on the model card. | Paper checkpoint 623 MB; DeFormer-S 184 MB. Card usage example uses CUDA. 8–16 GB CPU fit [uncertain]. Official eval hardware in the repo README is an H100. | Stage-1 guitar quality only. Cannot split Blooming’s guitar stem into Lead and Rhythm. NC license blocks a commercial desktop ship. |
| Who Plays What | [arXiv](https://arxiv.org/abs/2611.29411) | Clicked player’s sound, using video motion, when another player has the same instrument. | Paper CC BY-NC-SA 4.0. Dataset CC BY-NC 4.0. Code MIT. | Needs video, SAM 2.1, V-JEPA 2, RTMW, and an MVSep Mega backbone. Not an audio-only desktop path. | No guitar in the URMP same-instrument test. Audio-only Mega did not split same-instrument players. Reject for this product. |
| MoisesDB guitar taxonomy | [arXiv](https://arxiv.org/abs/2307.15913); [LICENSE](https://raw.githubusercontent.com/moises-ai/moises-db/main/LICENSE) | Guitar stem tracks are acoustic, clean electric, and distorted electric. Not lead versus rhythm. | Dataset library license CC BY-NC-SA 4.0. Paper says free for non-commercial research. | Usable as research audio only under NC terms. Not a separator. | Confirms the August point: MoisesDB classes are tone, not role. Training a lead/rhythm model on those labels would learn tone. |
| ISPACS 2026 six-stem TTNet | [DOI](https://doi.org/10.1109/ispacs70819.2026.11813249) | Four stems plus guitar and piano on MoisesDB. | No checkpoint or license on the abstract page. | Unknown. | Stage-1 guitar, not lead/rhythm. |
| ISMIR 2026 diffusion/consistency refinement | [poster](https://ismir2026program.ismir.net/poster_146.html) | Last-stage refinement of a deterministic separator on Slakh2100 and MUSDB18. | Paper page does not state a weight license. Checkpoint [uncertain]. | Iterative refinement cost. Desktop fit [uncertain]. | MUSDB/Slakh stems, not two guitars. Does not address Blooming’s missing lead. |
| Stem Fission | [arXiv](https://arxiv.org/abs/2612.27694) | Four stems on MUSDB18-HQ. | Checkpoint and license not verified from the abstract page. | Unknown. | No lead/rhythm claim. |
| Abstention papers found in this sweep | [Knowing When Not to Answer](https://arxiv.org/abs/2609.04362); [TCP_α](https://arxiv.org/html/2608.20326v1); [MAPSS](https://ar5iv.labs.arxiv.org/html/2509.09212v3) | Music audio-language QA abstention; raga/ornament confidence; perceptual separation metrics. None is a guitar-split abstainer. | Paper licenses vary. | Not applicable as a separator. | No verified 2026 method that keeps one Guitar when the second output is bleed. The current engine already withholds a split when gates fail. |
| Sound Razor residual split | [README](https://raw.githubusercontent.com/pedromtcosta/sound-razor/master/README.md) | Isolated guitar → predicted Lead, Rhythm = input − Lead. | App MIT. Weights’ redistribution terms unverified, per the README. | README: 8 GiB starting estimate; measured 1.4 GiB peak on one 43 s clip. Full Blooming-length RAM [uncertain]. | Documents the residual construction and admits bleed. Not an evaluation on Blooming. |

## 3. Ranked next bets

Each bet names the Blooming failure it would address. None of these is an implementation instruction.

1. **Keep** the current rule: emit Lead and Rhythm only when two parts are actually present; otherwise keep one Guitar. Blooming failure addressed: a thin mid/side Lead that drops to ~0.1–0.3% in wide vocal sections is a fake or collapsed second part. Keeping one Guitar is the honest outcome until a listen shows a real second part. Full Speed Boy stays on this rule.

2. **Keep** mid/side only for the layout it was built for: centered lead, wide rhythm. Blooming failure addressed: highs above 3 kHz staying on Rhythm, and Lead dropping out in wide sections. Mid/side cannot keep a wide, doubled, or reverbed lead. Yorushika *言って。* remains the positive case.

3. **Try later**, local listen only, the listra92 Mel-Band Lead checkpoint on the isolated Blooming guitar stem, with Rhythm as the residual, and with a one-guitar clip that must stay one Guitar. Blooming failure addressed: Lead dropout and highs stuck on Rhythm, if the model follows role rather than pan. Do not ship: license and provenance are unverified, the filename SDR is not an evaluation, and a Lead predictor can invent a second part. This listen is blocked on a later implementation prompt; this note does not download or run the weights.

4. **Try later**, same listen protocol, the drypaint HTDemucs lead/rhythm checkpoint. Blooming failure addressed: same wide-lead dropout. Weaker bet than the Mel-Band file because the hosting repo gives no author card and no license.

5. **Try later**, offline only, MVSep Lead/Rhythm as a reference listen if the service terms allow. Blooming failure addressed: whether any current lead/rhythm system keeps the missing line. Hosted SDR 9.21 / 9.02 is not a desktop result and was not reproduced here. Do not add an API dependency.

6. **Try later**, only as a research training set, GuitarDuets plus a role-labeled electric set that does not yet exist in public. Blooming failure addressed: centered or similar-timbre overlap that DSP cannot split. GuitarDuets itself is classical duets, has no checkpoint, and does not label lead versus rhythm.

7. **Reject** DeFormer, ISPACS six-stem, Stem Fission, Banquet/QSCNet, and MoisesDB tone classes as lead/rhythm solutions. Blooming failure addressed: none. They separate instrument families or guitar tone. DeFormer’s NC license and access form also fail the desktop-ship test.

8. **Reject** Who Plays What for this audio-only product. Blooming failure addressed: none. It needs video, and its same-instrument test has no guitar.

9. **Reject** SpaIn-Net as the Blooming fix. Blooming failure addressed: none, unless a later measurement shows the missing lead is simply hard-panned. The current mid/side path already uses stereo placement.

10. **Reject** the 2026 abstention papers as a separator gate. Blooming failure addressed: none directly. They abstain on classification or language answers. The split already keeps one Guitar when confidence fails. A new abstain head is unnecessary until a model starts emitting fake second parts.

11. **Reject** treating MelBand guitar refine as the Blooming repair. Already measured: 9.0% → 9.2% lead share on the 170 s clip. Refine cleans a guitar stem. It does not assign a wide lead to Lead.

## 4. What this research does not solve

- No source opened here shows a licensed, documented, independently scored checkpoint that splits an isolated guitar stem into Lead and Rhythm and abstains on a one-guitar song.
- No source shows that a community Lead checkpoint keeps Blooming’s missing line in the 0:50–1:00 and 1:20–1:30 windows, or returns the highs above 3 kHz to Lead.
- DSP still cannot invent two dead-center, same-register guitars. GuitarDuets still reports that monotimbral SDR can look better than the separation sounds.
- A quieter lead under a louder rhythm bed is not solved by any verified public method in this sweep. Level-balance withholding in the current engine is a product rule, not a published separator.
- Reverb and delay that jump across the stereo field are outside every audio-only method verified here. A community comment on an unofficial MSST page says MVSep lead/rhythm struggles with long delay and reverb; that comment was not treated as a primary measurement.
- The mixer message that lists temporal times after a failed temporal pass and a mid/side emit is a reporting bug in this repo. Literature does not fix it.
- Training data with true lead and rhythm guitar roles, commercially usable, was not found. GuitarDuets is classical duets, CC BY 4.0, about three hours. MoisesDB guitar labels are tone, and the dataset library is CC BY-NC-SA 4.0.
- 8–16 GB fit of the community checkpoints on a full song was not measured in this repo. Sound Razor’s 1.4 GiB figure is one 43 s clip on an M2 Max.
- Python 3.10–3.12, no new pip dependency, and the ban on emitting HPSS as Lead/Rhythm stay in force. Nothing in this note authorizes a code change.

## 5. Source list

Primary pages opened or queried on 2026-12-21:

- https://arxiv.org/abs/2507.01172
- https://arxiv.org/html/2507.01172
- https://github.com/mariosgly/guitarduets
- https://api.github.com/repos/mariosgly/guitarduets
- https://raw.githubusercontent.com/mariosgly/guitarduets/main/README.md
- https://zenodo.org/records/12802440
- https://huggingface.co/api/models/listra92/MyModels
- https://huggingface.co/api/models/listra92/MyModels/tree/main/misc
- https://huggingface.co/listra92/MyModels/resolve/main/misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml
- https://huggingface.co/listra92/MyModels
- https://huggingface.co/api/models/noblebarkrr/mvsepless_resources
- https://huggingface.co/noblebarkrr/mvsepless_resources
- https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml
- https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint_config.yaml
- https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/htdemucs
- https://huggingface.co/Acapellas/mvsepless_resources
- https://huggingface.co/api/models/Acapellas/mvsepless_resources
- https://guitarset.weebly.com/
- https://zenodo.org/records/3371780
- https://huggingface.co/api/models?search=lead%20rhythm%20guitar&limit=20
- https://huggingface.co/dshdaaf/separation-models
- https://huggingface.co/api/models/dshdaaf/separation-models
- https://mvsep.com/full_api
- https://www.mvsep.com/news/67
- https://raw.githubusercontent.com/pedromtcosta/sound-razor/master/README.md
- https://api.github.com/repos/pedromtcosta/sound-razor
- https://doi.org/10.1109/gcce65946.2025.11274787
- https://arxiv.org/abs/2202.07523
- https://arxiv.org/abs/2512.15532
- https://arxiv.org/abs/2501.16171
- https://arxiv.org/abs/2307.15913
- https://raw.githubusercontent.com/moises-ai/moises-db/main/LICENSE
- https://arxiv.org/abs/2611.29411
- https://huggingface.co/datasets/amaai-lab/who_plays_what
- https://api.github.com/repos/AMAAI-Lab/who_plays_what
- https://arxiv.org/abs/2612.27220
- https://github.com/facebookresearch/DeFormer
- https://raw.githubusercontent.com/facebookresearch/DeFormer/main/README.md
- https://raw.githubusercontent.com/facebookresearch/DeFormer/main/LICENSE
- https://huggingface.co/facebook/DeFormer
- https://huggingface.co/api/models/facebook/DeFormer
- https://arxiv.org/abs/2612.27694
- https://ismir2026.ismir.net/accepted-papers
- https://ismir2026program.ismir.net/poster_146.html
- https://doi.org/10.1109/ispacs70819.2026.11813249
- https://arxiv.org/abs/2609.04362
- https://arxiv.org/html/2608.20326v1
- https://ar5iv.labs.arxiv.org/html/2509.09212v3
- https://zenodo.org/records/11406378 (EGSet12; solo electric guitar, not a two-guitar set)

Repo files read for context, not modified: `eval/lead_rhythm/RESEARCH.md`, `eval/lead_rhythm/README.md`, `src/audio_to_tab/lead_rhythm.py`, `PROJECT_TREE.md`.

Not opened, so not used as evidence: the GCCE 2025 full PDF; an MVSep algorithm HTML page ( `/algorithms/101` returned the Woodwind page); WASPAA 2026 program; ICASSP 2026 full paper PDF list beyond search snippets.
