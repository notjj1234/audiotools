# Missed sources on lead and rhythm guitar

Checked on 8 December 2026. This pass found no new checkpoint that splits one guitar stem into lead and rhythm waveforms and that a desktop app can ship. Nothing here has a public URL, a content hash, and a license that allows a desktop product. The files already ruled out (unlicensed Demucs and Mel-RoFormer weights, MVSEP API type 101, GuitarDuets without weights) are unchanged.

## Did 8 December 2026 add a shippable two-guitar checkpoint?

### Takeaway
No new licensed two-output lead-and-rhythm guitar checkpoint appeared. Two adjacent items are real and still unusable for this app: a November 2026 video-click model under CC BY-NC 4.0, and a September 2025 GCCE paper that describes two electric-guitar parts and publishes no weights.

### Cited Findings
- Hugging Face model `amaai-lab/who_plays_what` was created 2026-11-21 and last modified 2026-11-27. `cardData.license` is `cc-by-nc-4.0`, and the tag list includes `license:cc-by-nc-4.0`. Files are `.gitattributes`, `README.md`, `mega53.yaml`, `stats.npz`, and `who_plays_what.pt`. Reported `usedStorage` for the repo is 175,720,572 bytes. The model JSON does not give a per-file byte count or a content hash for `who_plays_what.pt`. The git commit recorded there is `da5b9f9e7f8462c4a39b2a5bf1f29fdc1aae0680`. — [Hugging Face model API](https://huggingface.co/api/models/amaai-lab/who_plays_what)
- The model card text says "CC BY-NC 4.0" and says the model is fine-tuned from MVSep Mega (ZFTurbo), with frozen V-JEPA 2, SAM 2.1, and RTMW at inference. — [amaai-lab/who_plays_what](https://huggingface.co/amaai-lab/who_plays_what)
- The arXiv record for the same work, submitted 2026-11-22 as v1 only, lists the paper license as CC BY-NC-SA 4.0 (`http://creativecommons.org/licenses/by-nc-sa/4.0/`). — [arXiv:2611.29411](https://arxiv.org/abs/2611.29411)
- The GitHub README shows both "License: MIT" and "License: CC BY-NC 4.0", and the run command is a video plus a click (`python -m whoplays.separate video`). The separator block in that README is "MVSep Mega BS-RoFormer + cross-attention". — [AMAAI-Lab/who_plays_what](https://github.com/AMAAI-Lab/who_plays_what)
- The paper's URMP same-instrument test is 58 clicked players: 26 violins, 2 violas, 12 flutes, 16 trumpets, and 2 saxophones. A click returns that musician's sound alone. The paper states that removing Mega's weights drops pure-duet SDR from 6.75 dB to 0.51 dB. — [arXiv HTML](https://arxiv.org/html/2611.29411)
- "BLSTM-Based Music Source Separation Method for Separating Two Electric Guitar Parts" (Haruki Yamanishi, Shun Muramatsu, Takahiro Yoshida) is a GCCE 2025 paper, Osaka, 23–26 September 2025, pages 1344–1346, DOI `10.1109/GCCE65946.2025.11274787`. The abstract says lead and rhythm guitars are still under development and reports a three-layer BLSTM that isolates two electric guitar parts with different timbres, with SDR of −0.21 dB and 2.85 dB. The open university record links only the DOI. — [Tokyo University of Science record](https://tus.elsevierpure.com/en/publications/blstm-based-music-source-separation-method-for-separating-two-ele/); [DOI](https://doi.org/10.1109/gcce65946.2025.11274787)

### Inferences
- `who_plays_what.pt` is a public file, and it is not a desktop lead/rhythm guitar model. The weight license on the model card is non-commercial, the paper license is non-commercial and share-alike, inference needs video and a click, the published listening test has no guitar, and the trunk is MVSep Mega. CC BY-NC does not allow a desktop product. The MIT line on the GitHub page was not treated as a weight license, because the model card's license field is `cc-by-nc-4.0`.
- The GCCE paper is the closest audio-only two-electric-guitar write-up this pass found outside the venues already walked. With no weights, no public model URL, and no license for a checkpoint, it does not change what the app can ship.

### Gaps
- The GCCE PDF was not opened. IEEE serves it at the DOI, and the university page stops at the abstract, so training data, output count, and any hidden code link inside the PDF were not read.
- `who_plays_what.pt` was not downloaded, so its byte length and SHA-256 are unknown. That measurement was skipped because the license already fails the desktop-product test.

## Which ICASSP 2026 titles sit outside the music-separation session?

### Takeaway
The official accepted-paper list, sorted by title, has no title containing "guitar", "duet", or "monotimbral". The one same-class separation title outside the music oral session is a sound-scene paper. The a cappella separation paper is inside the music session the earlier pass opened.

### Cited Findings
- The full accepted-paper list is the CMS page "List of Accepted Papers", alphabetical by title, at the ICASSP 2026 workshop site (Barcelona, 4–8 May 2026). A saved copy of that page was scanned for guitar, duet, monotimbral, timbre, accompaniment, solo, and source-separation titles. — [Accepted papers](https://cmsworkshops.com/ICASSP2026/papers/accepted_papers.php)
- No row in that list contains "guitar". The guitar-related title that does exist is "PARAMETRIC NEURAL AMP MODELING WITH ACTIVE LEARNING" (paper 4365), which is amp modeling. — [Accepted papers](https://cmsworkshops.com/ICASSP2026/papers/accepted_papers.php)
- "CLASS-AWARE PERMUTATION-INVARIANT SIGNAL-TO-DISTORTION RATIO FOR SEMANTIC SEGMENTATION OF SOUND SCENE WITH SAME-CLASS SOURCES" (paper 14499, Binh Thien Nguyen and NTT co-authors) is scheduled in AASP-P26, "Audio and Speech Source Separation and Signal Enhancement III", Friday 8 May 2026, poster. Its abstract is the DCASE 2025 Task 4 spatial semantic segmentation setup: label-queried separation when a mixture repeats a sound class. It is not guitar, and it is not monotimbral music. — [Session page](https://cmsworkshops.com/ICASSP2026/view_paper.php?PaperNum=14499); [Abstract index](https://aiconfpaper.com/paper/icassp-2026-p14499)
- "SOURCE SEPARATION FOR A CAPPELLA MUSIC" (paper 17467, Luca Lanzendörfer, Constantin Pinkl, Florian Grötschla) is in AASP-L8, "Music Signal Processing, Production, and Separation", Thursday 7 May 2026, oral. That is the music session. — [Session page](https://cmsworkshops.com/ICASSP2026/view_paper.php?PaperNum=17467)
- "SEPARATE THIS, AND ALL OF THESE THINGS AROUND IT: MUSIC SOURCE SEPARATION VIA HYPERELLIPSOIDAL QUERIES" (paper 18518) is also AASP-L8. The paper evaluates stem queries on MoisesDB, including bass guitar as one stem class among others, and does not split one guitar stem into lead and rhythm. — [Session page](https://www.cmsworkshops.com/ICASSP2026/view_paper.php?PaperNum=18518&bare=1); [Paper text](https://doi.org/10.1109/icassp55912.2026.11462687)
- Other separation titles on the same list, none of them guitar or same-instrument music, include joint blind source separation (18898), language-queried audio source separation (10402), sampling-frequency mismatch (12183), music source restoration (19037, 19045, 19105, 19113), guided source separation (14355), drum-machine separation (19053), blind data cleaning for music source separation (11809), and training-free inference-time scaling (16133). — [Accepted papers](https://cmsworkshops.com/ICASSP2026/papers/accepted_papers.php)

### Inferences
- A scan that opened only AASP-L8 would have seen the a cappella paper and the hyperellipsoidal-query paper. It would have missed paper 14499, and missing that paper does not hide a guitar splitter. The title list itself is enough to say ICASSP 2026 did not add a lead-versus-rhythm guitar paper.

### Gaps
- IEEE Open Preview is advertised for the proceedings (`https://ieeexplore.ieee.org/xpl/conhome/11460365/proceeding`), and the PDFs for 14499 and 17467 were not downloaded. Rejection rests on the official session listing plus the class-aware abstract. A guitar experiment buried in a PDF whose title does not say guitar would not have been caught.

## What did the four arXiv queries return after 1 July 2025?

### Takeaway
The quoted query "guitar duet" returns only the already-known GuitarDuets preprint, submitted on 1 July 2025. "Lead rhythm guitar" and "electric guitar separation" return no paper that splits lead from rhythm. The same-instrument neighborhood adds the video model above, plus ordinary instrument-class separators.

### Cited Findings
- "Classical Guitar Duet Separation using GuitarDuets" is arXiv:2507.01172, submitted 2025-07-01, version v1 only, with journal reference ISMIR 2024, pages 95–102, and paper license CC BY 4.0. Web search for "guitar duet" on arXiv returned this paper and no later submission. — [arXiv:2507.01172](https://arxiv.org/abs/2507.01172)
- Web search for the quoted phrase "lead rhythm guitar" returned no arXiv paper. The hits were the Moises product announcement (24 April 2024) and MVSEP pages, including API separation type 101, "MVSep Lead/Rhythm Guitar (lead-guitar, rhythm-guitar)", with model options "Two-stage model (SDR: 9.21)" and "One-stage model (SDR: 9.02)". — [MVSEP API](https://mvsep.com/es/full_api); [MVSEP March 2026 news](https://www.mvsep.com/news/67)
- Web search for "same instrument source separation" did not surface a paper whose title is that phrase. The post-1-July-2025 paper it did surface is "Who Plays What: Same-Instrument Music Separation from Video", arXiv:2611.29411, submitted 2026-11-22. Rejected above: video click, non-commercial license, no guitar in the URMP test, one player per click. — [arXiv:2611.29411](https://arxiv.org/abs/2611.29411)
- "SCISSOR: Score-Conditioned Instrument Source Separation for Orchestral Recordings" (arXiv:2609.33265, v1) separates orchestral sections with a score query. It is not a guitar duet. — [arXiv HTML](https://arxiv.org/html/2609.33265v1)
- "A Conditioned UNet for Music Source Separation" (QSCNet, arXiv:2512.15532, submitted 2025-12-17) reports MoisesDB median SNR for acoustic guitar 1.3 dB, clean electric guitar 3.6 dB, and distorted electric guitar 4.0 dB. Those are instrument classes in a query model, not lead versus rhythm from one guitar stem. — [arXiv:2512.15532](https://arxiv.org/abs/2512.15532)
- ACMID (arXiv:2510.07840) trains a 7-stem model whose stems include acoustic guitar and electric guitar as different classes. The best reported electric-guitar SDR in that paper is 5.72 dB when ACMID-Cleaned is added to MoisesDB and MedleyDB. Rejected: one electric-guitar stem, not two guitar parts. — [arXiv HTML](https://arxiv.org/html/2510.07840v1)
- "Score-informed Music Source Separation" (arXiv:2503.07352) is dated March 2025, before 1 July 2025, and is orchestral. — [arXiv HTML](https://arxiv.org/html/2503.07352v1)
- The ISMIR 2018 jazz solo-instrument paper that mentions noisy separation of distorted electric guitar is outside the date window. — [ISMIR 2018 PDF](https://archives.ismir.net/ismir2018/paper/000145.pdf)

### Inferences
- If "after 1 July 2025" is strict, the GuitarDuets preprint is on the boundary day and is the ISMIR 2024 paper, not a new result. No later arXiv version of it was listed.
- QSCNet and ACMID can extract an electric-guitar class from a mix. They do not publish a two-output lead/rhythm guitar checkpoint in the pages that were opened.

### Gaps
- `export.arxiv.org` returned HTTP 403 from this environment, so the four queries were not confirmed with `opensearch:totalResults`. The hit lists above come from arXiv abstract and HTML pages and from web search, which can miss a paper that never uses those words in a title or snippet.

## Are GuitarDuets weights and a noblebarkrr license still absent?

### Takeaway
Yes. On 8 December 2026 the GuitarDuets GitHub repo still has no release, no tag, and no checkpoint file, and Zenodo 12802440 is still the dataset zip only. `noblebarkrr/mvsepless_resources` was last modified on 5 December 2026 and still has no LICENSE file and no license field. A Hugging Face model search for "lead rhythm guitar" returned an empty list.

### Cited Findings
- `GET /repos/mariosgly/guitarduets/releases` returned an empty array. `GET /repos/mariosgly/guitarduets/tags` returned an empty array. The repo was created 2026-03-10, last pushed 2026-03-16, size 66 KB, and the API `license` field is null. — [Releases API](https://api.github.com/repos/mariosgly/guitarduets/releases); [Repo API](https://api.github.com/repos/mariosgly/guitarduets); [Tags API](https://api.github.com/repos/mariosgly/guitarduets/tags)
- The repository root is `.gitignore`, `README.md`, `configs/`, `environment.yml`, `pyproject.toml`, `requirements.txt`, `scripts/`, and `src/`. There is no weight file in that listing. — [Contents API](https://api.github.com/repos/mariosgly/guitarduets/contents/)
- The README says separation runs with a local path `artifacts/checkpoints/train_guitarrecordings_time_freq/best.pt`. The model config example sets sources to `guitar1` and `guitar2`. It also says the joint transcription-separation framework from the paper is not in this release. It links the dataset, not a checkpoint download. Adapted Demucs code is described as MIT; that notice is about code, and the repo still has no LICENSE file according to the GitHub API. — [README](https://raw.githubusercontent.com/mariosgly/guitarduets/main/README.md)
- Zenodo record 12802440, concept 12802439, was created and last modified 2024-07-28. `is_last` is true. The only file is `GuitarDuets.zip`, 3,534,777,196 bytes, checksum `md5:b4f03550a01f1dd35b9b3c258702b982`. The record license id is `cc-by-4.0`. The description calls it a dataset of recordings and MIDI, not a model. — [Zenodo API](https://zenodo.org/api/records/12802440); [Zenodo record](https://zenodo.org/records/12802440)
- `GET https://huggingface.co/api/models?search=lead%20rhythm%20guitar&limit=30` returned `[]`. — [Hugging Face model search](https://huggingface.co/api/models?search=lead%20rhythm%20guitar&limit=30)
- `noblebarkrr/mvsepless_resources` was last modified `2026-12-05T04:10:04.000Z`, commit `426e5313ae90bec5840bbe9930217dee1235e36b`. The JSON has no `license` key and `cardData` is null. Of 786 sibling files, none has "license" in the filename. Top-level entries are `.gitattributes`, `models.json`, and model-family directories (`bandit`, `bandit_v2`, `bs_roformer`, `ensemble_flows`, `htdemucs`, `mdx23c`, `mdxnet`, `medley_vox`, `mel_band_roformer`, `presetless_presets`, `scnet`, `scnet_masked`, `scnet_tran`, `sub_roformer`, `vr`). The tree of `main` likewise has no LICENSE file. — [Model API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources); [Tree API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main)

### Inferences
- GuitarDuets remains training code plus a CC BY 4.0 dataset. The dataset license does not put a trained two-guitar network on disk.
- `noblebarkrr/mvsepless_resources` has not gained a license since its 5 December 2026 modification. It stays off the shipping list.

### Gaps
- The Hugging Face search endpoint can miss a model whose name and card do not contain "lead rhythm guitar". This pass did not page through unrelated guitar models, because the assigned check was that query plus the noblebarkrr license, and the license is still absent.
