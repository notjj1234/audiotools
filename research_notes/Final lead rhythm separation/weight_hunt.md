# Lead-versus-rhythm guitar weights a desktop app could vendor

Observed 8 December 2026. A file can ship only with all of: a stable HTTPS URL, a byte size or a hash, a license that allows a commercial desktop app (MIT, Apache, BSD, CC BY, or a clear author grant), local inference, and two audio outputs that are musically two guitar parts. An API, a demo with no weight file, CC BY-NC, OpenRAIL with no author grant, or a missing license is recorded as cannot ship.

## Can a desktop app vendor a two-output lead-versus-rhythm checkpoint?

### Takeaway
No file seen on 8 December 2026 meets every ship condition. The only weight whose config names two guitar outputs is `demucs4_lead_rhythm_guitar_drypaint.ckpt` (109,822,623 bytes), and the Hugging Face repo that hosts it publishes no license. The Mel-RoFormer file that earlier notes called a lead/rhythm model is a one-stem lead extractor under OpenRAIL++. MVSep’s Lead/Rhythm Guitar product is still an API separation type, with no weight link in the 2026 news.

### Cited Findings
- Ship verdict for the two-output Demucs file: stable URL, size, and SHA-256 are present, and the yaml names two instruments, but the hosting repo has no license — [noblebarkrr/mvsepless_resources API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources), [checkpoint tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/htdemucs), [yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint_config.yaml).
- `htdemucs/demucs4_lead_rhythm_guitar_drypaint.ckpt` is 109,822,623 bytes. LFS SHA-256 `946ffd50d7f2fd87e447d880525283e88bd9061e1b428d4f1d380e764d54d618`. The matching yaml is 3,356 bytes. Download URL: `https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint.ckpt` — [htdemucs tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/htdemucs).
- That yaml sets `model: htdemucs`, `instruments: ['lead', 'rhythm']`, and `target_instrument: null`. It has no `num_stems` field and no license text — [drypaint yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint_config.yaml).
- `noblebarkrr/mvsepless_resources` has no model card. API tags are only `onnx` and `region:us`. `cardData` is absent. `lastModified` is `2026-12-05T04:10:04.000Z`. The sibling list has 786 files — [model API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources), [card page](https://huggingface.co/noblebarkrr/mvsepless_resources).
- The Mel-RoFormer checkpoint is the same bytes in three places: `misc/model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` and `mel_band_roformer/mbr_lead_rhythm_guitar_listra92.ckpt` are both 337,073,664 bytes with SHA-256 `b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef`. The dshdaaf card lists that file as 321 MiB with SHA-256 prefix `b3c47bca33609ca1` and says it was copied from listra92 — [listra92 misc tree](https://huggingface.co/api/models/listra92/MyModels/tree/main/misc), [noble bark mel tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/mel_band_roformer), [dshdaaf card](https://huggingface.co/dshdaaf/separation-models).
- Both Mel-RoFormer yamls that were opened set `num_stems: 1` and `target_instrument: Lead`, with training instruments `Lead` and `Rhythm`. They are not the same config file: listra92’s yaml is 2,673 bytes; the noblebarkrr copy is 1,800 bytes — [listra92 yaml](https://huggingface.co/listra92/MyModels/resolve/main/misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml), [noblebarkrr yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml).
- listra92’s entire README is the front matter `license: openrail++`. API `cardData.license` is `openrail++`. No other grant text is on that card — [README](https://huggingface.co/listra92/MyModels/raw/main/README.md), [model API](https://huggingface.co/api/models/listra92/MyModels).
- dshdaaf’s card license line is: “Licenses: each model keeps whatever terms its author set. Where the author stated none, none is claimed here.” API `cardData.license` is `other`. `lastModified` is `2026-11-11T07:37:21.000Z` — [card](https://huggingface.co/dshdaaf/separation-models), [model API](https://huggingface.co/api/models/dshdaaf/separation-models).
- A community log attributes this sentence to Dry Paint Dealer Undr: “My own very mediocre model for it that I never shared. It does work but has issues that I imagine any better executed model won't.” The same entry says the Demucs file was trained for MSST and “doesn’t work in UVR.” That page is a compilation, not a license, and it does not add an author grant — [MSST Bible news](https://msst-bible.pages.dev/last-updates-and-news).
- MVSep’s API still lists `MVSep Lead/Rhythm Guitar (lead-guitar, rhythm-guitar)` as separation type `101`, with model type `0` “Two-stage model (SDR: 9.21)” default and `1` “One-stage model (SDR: 9.02)”. That row has no weight URL — [full API](https://mvsep.com/en/full_api).
- A community log quotes MVSep: the two-stage variant applies “Best guitar model” and then “a 2-stem model”; the one-stage variant is “a single model … trained on a 3 stem dataset.” The only link in that note is a demo wav, `https://mvsep.com/result/20251120090832-f0bb276157-mixture.wav` — [MSST Bible news](https://msst-bible.pages.dev/last-updates-and-news).
- The 15 October 2026 MVSep news adds Pedal Steel Guitar as a demo and does not mention Lead/Rhythm Guitar. “Link to model” lines in that issue point at karaoke, de-reverb, de-effect, phantom centre, and upmixing, not at a lead/rhythm weight — [news](https://mvsep.com/en/news).
- The March 2026 news, also shown as 21 March 2026 on a dated news page, introduces “MVSep Lead/Rhythm Guitar (Demo)” in a table of demos and does not attach a weight URL — [news](https://mvsep.com/en/news), [news/67](https://www.mvsep.com/news/67).
- `adityalakhani/htdemucs-6s-guitar-ft` is Apache-2.0, local, and 329,654,071 bytes (`guitar_htdemucs_6s.pt`, SHA-256 `4fde369e41582ba5c2759b6ab926a44af467c64d4566bf914374ab267b19260e`). The card says the architecture outputs six stems and the guitar stem is index 4: drums, bass, other, vocals, guitar, piano. That is one guitar stem — [model API](https://huggingface.co/api/models/adityalakhani/htdemucs-6s-guitar-ft), [file tree](https://huggingface.co/api/models/adityalakhani/htdemucs-6s-guitar-ft/tree/main), [card](https://huggingface.co/adityalakhani/htdemucs-6s-guitar-ft).
- Two other guitar Mel-RoFormers on the same unlicensed noblebarkrr repo are one-stem “guitar versus other” models. `mbr_guitar_becruily.ckpt` is 45,142,183 bytes, SHA-256 `83472bbf125774af5282d2e0b86df89eaf2dd45e8a4ec8d68e820ebf3e42a83c`, yaml `num_stems: 1`, `target_instrument: Guitar`, instruments `Guitar` and `Other`. `mbr_guitar_chencfd.ckpt` is 276,726,667 bytes, SHA-256 `1a81a87b46eed215c051579ac5cff3b139bfdfb9fa3bf4666df059ef87404d14`, yaml `num_stems: 1`, `target_instrument: guitar`, instruments `guitar` and `others` — [mel tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/mel_band_roformer), [becruily yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_guitar_becruily_config.yaml), [chencfd yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_guitar_chencfd_config.yaml).

### Inferences
- The drypaint Demucs yaml is the only opened config that declares two named guitar outputs and does not pin a single target instrument. It still cannot ship, because the repo that holds the bytes states no license and no author grant was found on the card.
- The Mel-RoFormer filename says “lead & rhythm,” and a catalog entry lists stems `Lead` and `Rhythm`, but the yaml’s `target_instrument: Lead` plus `num_stems: 1` means the published checkpoint is a lead extractor. Rhythm would be whatever remains, not a second trained output.
- MVSep’s higher SDR figures (9.21 and 9.02) describe a service. The pages opened do not hand over the two-stage or one-stage weights.

### Gaps
- No checkpoint was executed, so “musically two guitar parts” is taken from the yaml instrument names, not from listening.
- Byte sizes were not retrieved for `mdxnet/mdx_6s_acoustic_guitar_anvuew.onnx` and `mdxnet/mdx_6s_electric_guitar_anvuew.onnx`. Those names were in the noblebarkrr sibling list. Their yamls were not opened.
- The MSST Bible mentions “Stereorize by gilliaan” in a lead/rhythm note, but the converted page did not include the weight URL. A separate MVSep API extract lists `Stereoize by gilliaan (Mono → Stereo)` as separation type `143`, which is mono-to-stereo, not two guitar parts — [full API](https://mvsep.com/en/full_api).

## What did each required page show on 8 December 2026?

### Takeaway
The required pages still show a dataset, training code, one-stem reuploads, and an API. None of them added a licensed two-output weight. Model-name search on Hugging Face was empty for all four required queries. Full-text search, which those empty pages offer as a different index, is what surfaced the reuploads and the Apache one-guitar fine-tune.

### Cited Findings

#### 1. github.com/mariosgly/guitarduets
- Releases page text: “There aren’t any releases here” — [releases](https://github.com/mariosgly/guitarduets/releases).
- GitHub API `license` is `null`. The repo was created `2026-03-10T18:28:19Z` and last pushed `2026-03-16T13:37:03Z`. The API reports 2 stars — [repo API](https://api.github.com/repos/mariosgly/guitarduets).
- The recursive tree at commit `e97532c520a992b55b4ad5ad9025c0b5064291fb` contains README, yaml configs, Python, and environment files. It contains no `.pt`, `.ckpt`, `.th`, or `.pth` — [tree](https://api.github.com/repos/mariosgly/guitarduets/git/trees/HEAD?recursive=1).
- The README says separation expects a caller-supplied checkpoint, for example `artifacts/checkpoints/train_guitarrecordings_time_freq/best.pt`, which is not in the tree. An example experiment yaml lists sources `guitar1` and `guitar2`. The only license sentence in the README is a third-party notice that copied Demucs code is MIT. The repo itself has no license — [README](https://raw.githubusercontent.com/mariosgly/guitarduets/HEAD/README.md).
- Cannot ship: no weight file, and no license on the code.

#### 2. zenodo.org/records/12802440
- Record title GuitarDuets, version `version-1.0`, published 23 July 2024, resource type Dataset, DOI `10.5281/zenodo.12802440`. License line: “Creative Commons Attribution 4.0 International” — [Zenodo](https://zenodo.org/records/12802440).
- One downloadable file: `GuitarDuets.zip`, listed size 3.5 GB, md5 `b4f03550a01f1dd35b9b3c258702b982`. The preview is wav and midi pairs (`guitar1.wav`, `guitar2.wav`, `mix.wav`, and `notes.mid` on synthesized tracks). No checkpoint is in the file list — [Zenodo](https://zenodo.org/records/12802440).
- Cannot ship as a separator. CC BY 4.0 would allow commercial use of this dataset. The bytes are recordings, not a model.

#### 3. huggingface.co/dshdaaf/separation-models
- Files whose names match lead, rhythm, guitar, phantom, or center, as listed on the card and the sibling API:
  - `GUITAR/GUITAR-Mel-Roformer_lead_rhythm_by_Dry_Paint_Dealer_Undr/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml` (card: 0 MiB, SHA-256 prefix `fc47975bba58b7b4`)
  - `GUITAR/GUITAR-Mel-Roformer_lead_rhythm_by_Dry_Paint_Dealer_Undr/model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` (card: 321 MiB, SHA-256 prefix `b3c47bca33609ca1`)
  - `PHANTOM/PHANTOM-CENTER-HTDemucs_by_wesleyr36/model_htdemucs_ep_21_sdr_13.6970.ckpt` (card: 160 MiB, SHA-256 prefix `b9970dca36a15c0d`)
  - `PHANTOM/PHANTOM-CENTER-HTDemucs_by_wesleyr36/model_htdemucs_ep_21_sdr_13.6970.yaml` (card: 0 MiB, SHA-256 prefix `cdc9f166e42ef308`)
- The phantom-centre names are a center extractor by wesleyr36, not two guitar parts. A file on noblebarkrr, `htdemucs/demucs_mid_side_wesleyr36.ckpt`, is 168,122,809 bytes with SHA-256 `b9970dca36a15c0d0cf3338d24592aa35469697dc3be4b07e9056f5d54b82185`, matching that prefix — [dshdaaf card](https://huggingface.co/dshdaaf/separation-models), [dshdaaf API](https://huggingface.co/api/models/dshdaaf/separation-models), [htdemucs tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/htdemucs).
- Cannot ship: license `other`, and the guitar checkpoint is the one-stem Mel-RoFormer.

#### 4. listra92/MyModels and noblebarkrr/mvsepless_resources
- The listra92 card page shows no file table. The API sibling list puts the lead/rhythm pair under `misc/`, not the repo root. `lastModified` is `2026-08-13T09:19:31.000Z` — [card](https://huggingface.co/listra92/MyModels), [API](https://huggingface.co/api/models/listra92/MyModels).
- noblebarkrr lead/rhythm files, besides the Demucs pair above:
  - `mel_band_roformer/mbr_lead_rhythm_guitar_listra92.ckpt`, 337,073,664 bytes, SHA-256 `b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef`
  - `mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml`, 1,800 bytes
- A commit diff of `models.json` on that repo labels the Mel file “Mel-Band Roformer Lead-Rhythm Guitar by listra92”, lists stems `Lead` and `Rhythm`, and sets `target_instrument` to `Lead` — [commit 68a1f7a](https://huggingface.co/noblebarkrr/mvsepless_resources/commit/68a1f7a9b82142d5e40f437999b45c8f2119273f).
- Cannot ship: OpenRAIL++ on listra92, no license on noblebarkrr, and the Mel checkpoint is one stem. The Demucs checkpoint fails on the missing license.

#### 5. mvsep.com news and full API
- Lead/Rhythm Guitar remains an API separation type. See the type `101` row above. No 2026 news item opened here links a new weight file for it — [news](https://mvsep.com/en/news), [full API](https://mvsep.com/en/full_api).
- Cannot ship: API, no weight file.

#### 6. python-audio-separator model lists
- The package directory contains `audio_separator/models.json` (16,433 bytes) and `audio_separator/model-checksums.json` (26,739 bytes) — [package listing](https://api.github.com/repos/nomadkaraoke/python-audio-separator/contents/audio_separator?ref=main).
- The whole of `models.json` was read. It has `vr_download_list`, `mdx_download_list`, `mdx23c_download_list`, and `roformer_download_list`. A case-insensitive count of `guitar`, `rhythm`, and `lead` in that file is 0. The same three counts in `model-checksums.json` are 0. The string `htdemucs_6s` occurs once in the checksum file — [models.json](https://raw.githubusercontent.com/nomadkaraoke/python-audio-separator/main/audio_separator/models.json), [model-checksums.json](https://raw.githubusercontent.com/nomadkaraoke/python-audio-separator/main/audio_separator/model-checksums.json).
- Cannot ship from this list: it does not name a lead/rhythm or guitar-duet checkpoint. `htdemucs_6s` is the known six-stem model with one guitar stem, not two guitar parts.

#### 7. Anjok07/ultimatevocalremovergui
- The application repo license is MIT. `created_at` is `2020-07-20`. `pushed_at` is `2026-10-06T22:39:26Z` — [repo API](https://api.github.com/repos/Anjok07/ultimatevocalremovergui).
- `models/` contains `Demucs_Models`, `MDX_Net_Models`, and `VR_Models`. The only weight file at the VR folder’s top level is `models/VR_Models/UVR-DeNoise-Lite.pth`, 17,922,277 bytes. `Demucs_Models/model_data` contains only `model_name_mapper.json` (1,463 bytes). No lead/rhythm filename was in those listings — [models](https://api.github.com/repos/Anjok07/ultimatevocalremovergui/contents/models?ref=master), [VR_Models](https://api.github.com/repos/Anjok07/ultimatevocalremovergui/contents/models/VR_Models?ref=master), [Demucs model_data tree](https://api.github.com/repos/Anjok07/ultimatevocalremovergui/git/trees/dc4ff0f36bfad4f87a1106ee74189b3182dff1a3).
- Discussion `#2021`, title “Is there a way to separate rythm guitars and lead guitars?”, is dated 31 October 2025 and shows “Replies: 0 comments” — [discussion 2021](https://github.com/Anjok07/ultimatevocalremovergui/discussions/2021).
- Discussion `#1226`, “Separating Lead Guitar and Rhythm Guitar?”, is dated 6 March 2024 and shows 2 comments. Neither comment names a weight file — [discussion 1226](https://github.com/Anjok07/ultimatevocalremovergui/discussions/1226).
- Discussion `#1739`, “Is there a model for separating the rhythm and the solo guitar?”, is dated 16 February 2025 and shows 2 comments. The question says `htdemucs_6s` left rhythm and solo together — [discussion 1739](https://github.com/Anjok07/ultimatevocalremovergui/discussions/1739).
- No discussion dated in calendar year 2021 about lead versus rhythm guitar turned up. GitHub issue search for `repo:Anjok07/ultimatevocalremovergui lead rhythm guitar` returned `total_count: 0`, which disagrees with the discussion pages above, so that API result is not evidence the threads are absent — [issue search](https://api.github.com/search/issues?q=repo:Anjok07/ultimatevocalremovergui+lead+rhythm+guitar&per_page=20).
- Cannot ship: the MIT license covers the application. The model folders opened here do not contain a two-guitar weight.

#### 8. Hugging Face model search
- All four model-search pages displayed “No results found. Try Full-text search instead.” The matching API calls returned `[]`.
  - Query URL: https://huggingface.co/models?search=lead+rhythm+guitar — [page](https://huggingface.co/models?search=lead+rhythm+guitar), [API](https://huggingface.co/api/models?search=lead%20rhythm%20guitar&limit=50)
  - Query URL: https://huggingface.co/models?search=rhythm+guitar+separation — [page](https://huggingface.co/models?search=rhythm+guitar+separation), [API](https://huggingface.co/api/models?search=rhythm%20guitar%20separation&limit=50)
  - Query URL: https://huggingface.co/models?search=guitar+duet — [page](https://huggingface.co/models?search=guitar+duet), [API](https://huggingface.co/api/models?search=guitar%20duet&limit=50)
  - Query URL: https://huggingface.co/models?search=two+guitars+separation — [page](https://huggingface.co/models?search=two+guitars+separation), [API](https://huggingface.co/api/models?search=two%20guitars%20separation&limit=50)
- Full-text search is a different index. `https://huggingface.co/search/full-text?q=lead%20rhythm%20guitar&type=model` did return hits. The separation-relevant ones opened were dshdaaf’s backup card and `adityalakhani/htdemucs-6s-guitar-ft`. The rest of the visible hits were generation or transcription cards (ACE-Step LoRAs, guitar fingering tables, a chart model with lead/bass/rhythm/keys as symbolic instrument IDs, and YuE2 files tagged `license:cc-by-nc-4.0`). Those are not two-guitar audio separators. Every full-text card was not opened — [full-text search](https://huggingface.co/search/full-text?q=lead%20rhythm%20guitar&type=model).

#### 9. Papers with Code music source separation
- Direct fetches of `https://paperswithcode.com/task/music-source-separation` and `https://paperswithcode.com/task/music-source-separation/latest` returned a Hugging Face “Trending Papers” page, not the task page. That is a fetch failure, not a finding that the task page is empty.
- A search extract of `https://paperswithcode.com/task/music-source-separation/latest` showed the task title, the description “decomposing music into its constitutive components, e. g., yielding separated stems for the vocals, bass, and drums,” benchmarks MUSDB18, MUSDB18-HQ, and Slakh2100, and datasets Cadenza Woodwind, SynthSOD, MuseScore, CocoChorales, MUSDB18-HQ, MIR-1K, Slakh2100, MedleyDB, and MUSDB18. GuitarDuets and a lead/rhythm checkpoint were not in that extract — [task latest](https://paperswithcode.com/task/music-source-separation/latest).

#### 10. GitHub code search
- Query URL: https://github.com/search?q=%22lead+rhythm+guitar%22+checkpoint&type=code
- Query URL: https://github.com/search?q=%22guitar+duet%22+demucs&type=code
- Both result pages rendered only the query heading. No repository rows were in the converted page. The code-search API for the same queries returned HTTP 401. The site did not allow an unauthenticated result list — [lead rhythm query](https://github.com/search?q=%22lead+rhythm+guitar%22+checkpoint&type=code), [guitar duet query](https://github.com/search?q=%22guitar+duet%22+demucs&type=code).
- A general web search for the first phrase, used because code search was blocked, did not return a GitHub code-result list. It did surface the noblebarkrr `models.json` commit, `rayBastard/tabforge`, deezer/spleeter issue 619, and the MSST Bible. Spleeter issue 619 is dated 6 May 2021. The maintainer comment of 18 May 2021 says they tried a guitar stem, “got quite unsatisfactory results,” and did not publish that model — [issue 619](https://github.com/deezer/spleeter/issues/619).
- TabForge’s README says the app is MIT and has an optional `--split-guitars` flag. It also says Demucs weights are not bundled and download on first run into a cache (about 50 MB). It does not give a URL, size, or hash for a lead-versus-rhythm checkpoint. It does say optional MuScriptor weights are CC BY-NC 4.0 — [README](https://raw.githubusercontent.com/rayBastard/tabforge/main/README.md). Cannot ship from that README.

### Inferences
- Empty Hugging Face model search does not mean the files are gone. The lead/rhythm bytes live inside repos whose cards do not contain the search phrases, so only full-text search and direct URLs find them.
- GuitarDuets is a CC BY dataset plus unlicensed training code. It is a way to train a two-guitar model, not a checkpoint to vendor.

### Gaps
- Papers with Code was not successfully opened as HTML. The dataset list above is from a search extract of the `/latest` URL.
- GitHub code search returned no usable result list. Repos that exist only inside private code-search indexes would have been missed.
- `models/Demucs_Models/v3_v4_repo`, `models/MDX_Net_Models/model_data`, and `models/VR_Models/model_data` were not expanded file by file. The levels that were listed did not show a lead/rhythm weight.
- TabForge’s `--split-guitars` implementation was not read, so this note does not say which checkpoint that flag loads.

## What are num_stems and target_instrument in the Mel-RoFormer yaml?

### Takeaway
Both opened copies of the lead/rhythm Mel-RoFormer config set `num_stems` to 1 and `target_instrument` to Lead. The file is a one-stem lead extractor trained with Lead and Rhythm as the instrument list.

### Cited Findings
- From `https://huggingface.co/listra92/MyModels/resolve/main/misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml` (2,673 bytes), the fetched yaml contains:

```yaml
num_stems: 1
```

```yaml
instruments:
- Lead
- Rhythm
target_instrument: Lead
```

  The fetch showed those tokens under `model:` and `training:` respectively — [listra92 yaml](https://huggingface.co/listra92/MyModels/resolve/main/misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml).
- The noblebarkrr copy at `mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml` (1,800 bytes) contains the same two fields, rendered as:

```yaml
num_stems: 1
```

```yaml
instruments:
- Lead
- Rhythm
target_instrument: Lead
```

  — [noblebarkrr yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml).
- A root URL without the `misc/` directory, `https://huggingface.co/listra92/MyModels/resolve/main/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml`, returned 404. The file is not at the repo root — [404](https://huggingface.co/listra92/MyModels/resolve/main/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml).
- The drypaint Demucs yaml is a different architecture and has no `num_stems` key. Its corresponding fields are `instruments: ['lead', 'rhythm']` and `target_instrument: null` — [drypaint yaml](https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/htdemucs/demucs4_lead_rhythm_guitar_drypaint_config.yaml).

### Inferences
- Quoting the card title “lead & rhythm” would overstate the Mel checkpoint. The yaml is the authority, and it asks for one stem aimed at Lead.
- `target_instrument: null` on the Demucs yaml is the setting that matches a two-output model in this config family. That contrast is why the Demucs file is the two-output candidate and the Mel file is not.

### Gaps
- The listra92 yaml was read through a markdown conversion that inserted spacing. The field values are quoted from that conversion and confirmed by the second, cleaner copy. A byte-exact quote of the 2,673-byte file was not saved.
- dshdaaf’s copy of the yaml was not re-downloaded. The card says the backup is a byte-for-byte copy and gives SHA-256 prefix `fc47975bba58b7b4` for the yaml, which was not recomputed here.
