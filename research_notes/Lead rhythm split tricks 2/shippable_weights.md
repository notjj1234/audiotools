# Shippable lead-versus-rhythm guitar weights (8 December 2026)

Checked primary pages and file lists on 8 December 2026. A file is treated as real only when a repository file API or model-card file table lists it with a size. A catalog name, a news blurb, or an API separation type is not a weight file.

**Vendor answer: no.** No file found this pass meets every shipping rule at once (stable HTTPS file, hash, a license in the allowlist or an author grant that is more than a personal-research clause, local run, and a lead-versus-rhythm or two-guitar output). The one real lead/rhythm checkpoint is the same 337,073,664-byte Mel-RoFormer already reviewed. Its bytes are unchanged. Its host cards still do not grant a shipping license. Its config still sets `num_stems: 1`.

## Do the GuitarDuets GitHub releases, the repo, or Zenodo 12802440 now contain a .th or .ckpt?

### Takeaway
No. The GitHub release list is empty, the full git tree has no `.pt`, `.ckpt`, `.th`, or `.pth`, and Zenodo 12802440 still publishes one dataset zip.

### Cited Findings
- `GET https://api.github.com/repos/mariosgly/guitarduets/releases` returned an empty JSON array on 8 December 2026. — [GitHub releases API](https://api.github.com/repos/mariosgly/guitarduets/releases)
- The recursive tree at commit `e97532c520a992b55b4ad5ad9025c0b5064291fb` is not truncated. Paths are code, YAML configs, and docs (`README.md`, `configs/`, `scripts/`, `src/guitarduets/`). There is no `LICENSE` file and no weight file. — [Git tree](https://api.github.com/repos/mariosgly/guitarduets/git/trees/HEAD?recursive=1)
- The README tells the user to train, then pass a local path `artifacts/checkpoints/<run>/best.pt` to `scripts/separate.py`. That path is an output of training, not a file in the repo. — [mariosgly/guitarduets](https://github.com/mariosgly/guitarduets)
- Zenodo record 12802440, version `version-1.0`, publication date 2024-07-23, `modified` 2024-07-28, `is_last: true`. The only file is `GuitarDuets.zip`, size 3,534,777,196 bytes, checksum `md5:b4f03550a01f1dd35b9b3c258702b982`. Download link on the record: `https://zenodo.org/api/records/12802440/files/GuitarDuets.zip/content`. The metadata `license.id` is `cc-by-4.0`. The resource type is `dataset`. The description is classical-guitar duet WAVs plus MIDI, not a checkpoint. — [Zenodo API](https://zenodo.org/api/records/12802440); [Zenodo record](https://zenodo.org/records/12802440)
- The paper evaluates a Demucs adapted to two stereo guitar outputs (`guitar1`, `guitar2`) on the bleeding-free GuitarDuets(R) test set. The HTML table lists, among other rows, G1 SDR 4.297 / G2 SDR 0.835 when trained on GuitarDuets(R)+GuitarDuets(S)+GuitarSet, and G1 SDR 5.882 / G2 SDR 0.920 for the complete GuitarDuets training combination shown as the last row of that table. The prose says the complete GuitarDuets dataset gave the highest first-guitar SDR, and that G2 often fell below 1 dB. No weight URL is in the paper. The dataset link is the same Zenodo record. — [arXiv HTML 2507.01172](https://arxiv.org/html/2507.01172)

### Inferences
- CC BY 4.0 on this record covers the dataset zip. It does not cover a separator checkpoint, because no checkpoint is in the record.
- Code without a LICENSE file is not an author grant to ship a model. There is still no model file to ship.

### Gaps
- The CC BY deed page was not opened. The license string actually returned by the record API is the identifier `cc-by-4.0`, not the full legal text.
- The GitHub `LICENSE` URL was not requested again. The complete tree listing is enough to show the file is absent.

## Hugging Face search for lead rhythm guitar, rhythm guitar, guitar duet, and two guitar

### Takeaway
The model-name search does not surface a new two-guitar separator. The only lead/rhythm weight that is actually in a file list is `model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` (SHA256 `b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef`, 337,073,664 bytes), mirrored under a second filename. License text on the cards does not allow vendoring. The network config is one stem, target `Lead`.

### Cited Findings

Model-name search (Hugging Face `api/models`, 8 December 2026):

- `search=lead rhythm guitar`, limit 30, returned `[]`. — [HF search](https://huggingface.co/api/models?search=lead%20rhythm%20guitar&limit=30)
- `search=guitar duet`, limit 20, returned `[]`. — [HF search](https://huggingface.co/api/models?search=guitar%20duet&limit=20)
- `search=two guitar`, limit 15, returned `[]`. — [HF search](https://huggingface.co/api/models?search=two%20guitar&limit=15)
- `search=rhythm guitar`, limit 20, returned one repo: `Z301b/UlteriorMotives-RhythmGuitar`, created 2025-10-12. File list: `.gitattributes` and `UlteriorMotives-RhythmGuitar.zip`. `cardData` is absent. Tags are only `region:us` (no license tag). `usedStorage` is 104,332,161 bytes. No architecture, stem count, or metric. — [model API](https://huggingface.co/api/models/Z301b/UlteriorMotives-RhythmGuitar)

Lead/rhythm checkpoint, three listings, one hash:

| Listing | Filename | Bytes | SHA256 (LFS oid) | License text actually opened |
|---|---|---|---|---|
| `listra92/MyModels` | `misc/model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` | 337,073,664 | `b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef` | README body is only the front matter `license: openrail++` |
| `noblebarkrr/mvsepless_resources` | `mel_band_roformer/mbr_lead_rhythm_guitar_listra92.ckpt` | 337,073,664 | same oid | No README (raw README URL 404). Model API `cardData` is `null`. Tags: `onnx`, `region:us`. No license field |
| `dshdaaf/separation-models` | `GUITAR/GUITAR-Mel-Roformer_lead_rhythm_by_Dry_Paint_Dealer_Undr/model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` | card says 321 MiB; sha256 prefix `b3c47bca33609ca1` matches | card prefix matches the oid above | See quoted card text below |

- `listra92/MyModels` file list under `misc/` includes that ckpt and `misc/config_mel_band_roformer_Lead_Rhythm_Guitar.yaml` (2,673 bytes). Repo `cardData.license` is `openrail++`. `lastModified` 2026-08-13. The same repo is mostly image-model files (`checkpoints/*.safetensors`, LoRAs, VAEs). — [misc tree](https://huggingface.co/api/models/listra92/MyModels/tree/main/misc); [README](https://huggingface.co/listra92/MyModels/raw/main/README.md); [model API](https://huggingface.co/api/models/listra92/MyModels)
- Browser download URL for that file: `https://huggingface.co/listra92/MyModels/resolve/main/misc/model_mel_band_roformer_ep_72_sdr_3.2232.ckpt?download=true`
- `noblebarkrr/mvsepless_resources` file list, folder `mel_band_roformer/`, includes `mbr_lead_rhythm_guitar_listra92.ckpt` at the same size and the same LFS oid, plus `mbr_lead_rhythm_guitar_listra92_config.yaml` (1,800 bytes). Repo `lastModified` 2026-12-05. That timestamp is the repo, not a proven add-date for this one file. Raw README fetch returned 404. — [folder tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/mel_band_roformer); [model API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources); [README 404](https://huggingface.co/noblebarkrr/mvsepless_resources/raw/main/README.md)
- Browser download URL: `https://huggingface.co/noblebarkrr/mvsepless_resources/resolve/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92.ckpt?download=true`
- A commit on that repo adds a catalog entry `mbr_lead_rhythm_guitar_listra92` with `full_name` "Mel-Band Roformer Lead-Rhythm Guitar by listra92", `stems` `Lead` and `Rhythm`, `target_instrument` `Lead`, and those two URLs. — [commit 68a1f7a](https://huggingface.co/noblebarkrr/mvsepless_resources/commit/68a1f7a9b82142d5e40f437999b45c8f2119273f)
- The YAML opened at the noble config URL says `model.num_stems: 1`, `model.flash_attn: true`, `training.instruments: [Lead, Rhythm]`, `training.target_instrument: Lead`. No test-set name and no metric appear in the YAML. The only published figure attached to the weights is the `3.2232` inside the original filename. — [config YAML](https://huggingface.co/noblebarkrr/mvsepless_resources/raw/main/mel_band_roformer/mbr_lead_rhythm_guitar_listra92_config.yaml)
- `dshdaaf/separation-models` card, opened raw, `license: other`, `createdAt` 2026-10-06, `lastModified` 2026-11-11. The guitar row is still: author "Dry Paint Dealer Undr", files `config_mel_band_roformer_Lead_Rhythm_Guitar.yaml` and `model_mel_band_roformer_ep_72_sdr_3.2232.ckpt`, size "321 MiB", sha256 prefix `b3c47bca33609ca1`, copied from `https://huggingface.co/listra92/MyModels`. Quoted license text: "None of these models are ours. They were trained and released by the people credited below; all credit and all rights are theirs." and "Licenses: each model keeps whatever terms its author set. Where the author stated none, none is claimed here." The file is still in the sibling list. — [README](https://huggingface.co/dshdaaf/separation-models/raw/main/README.md); [model API](https://huggingface.co/api/models/dshdaaf/separation-models)
- Same-hash mirrors are also named on a third-party hash page: `mbr_lead_rhythm_guitar_listra92.ckpt` and `model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` under SHA256 `b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef`. — [CivArchive](https://civarchive.com/sha256/b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef)

Single-guitar files on the same noble folder (not lead versus rhythm):

- `mbr_guitar_chencfd.ckpt`, 276,726,667 bytes, SHA256 `1a81a87b46eed215c051579ac5cff3b139bfdfb9fa3bf4666df059ef87404d14`. YAML: `num_stems: 1`, `flash_attn: True`, instruments `guitar` / `others`, `target_instrument: guitar`. No metric and no license text in that YAML. Catalog commit calls it "Mel-Band Roformer Guitar by chenCFD" with stems `guitar` and `others`. — [YAML](https://huggingface.co/noblebarkrr/mvsepless_resources/raw/main/mel_band_roformer/mbr_guitar_chencfd_config.yaml); [commit 58f81ef](https://huggingface.co/noblebarkrr/mvsepless_resources/commit/58f81efd629c4f8f20d6f0290918d69abeaaabe3); [folder tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/mel_band_roformer)
- `mbr_guitar_becruily.ckpt`, 45,142,183 bytes, SHA256 `83472bbf125774af5282d2e0b86df89eaf2dd45e8a4ec8d68e820ebf3e42a83c`. YAML: `num_stems: 1`, `flash_attn: true`, instruments `Guitar` / `Other`, `target_instrument: Guitar`. No metric. The noble repo has no license card. — [YAML](https://huggingface.co/noblebarkrr/mvsepless_resources/raw/main/mel_band_roformer/mbr_guitar_becruily_config.yaml)

Flash attention, from the ZFTurbo class this YAML schema uses:

- `models/bs_roformer/attend.py` on `main` does not import the `flash-attn` package. `flash=True` calls `F.scaled_dot_product_attention` (PyTorch SDPA), including a `torch.backends.cuda.sdp_kernel` block. `flash=False` uses einsum and softmax. The constructor asserts PyTorch ≥ 2.0 only when `flash` is true. — [attend.py](https://raw.githubusercontent.com/ZFTurbo/Music-Source-Separation-Training/main/models/bs_roformer/attend.py)
- audio-separator 0.49.0's PyPI page says MDXC / RoFormer `.ckpt` models run on CPU and on Apple Silicon MPS, and that an unsupported complex op falls back to CPU. That page does not name this guitar checkpoint. — [audio-separator 0.49.0](https://pypi.org/project/audio-separator/0.49.0/)

### Inferences
- File exists, and it is hashable. The noble filename is a rename of the listra92 bytes, not a new model. dshdaaf's October–November 2026 card is a preservation copy of those bytes and explicitly refuses to invent a license.
- `license: openrail++` on `listra92/MyModels` is a repo tag on a dump that is mostly image checkpoints. The opened README has no grant from "Dry Paint Dealer Undr" and no sentence that these guitar weights may be shipped in a desktop app. OpenRAIL++ is not MIT, Apache, BSD, or CC BY. The dshdaaf card says that where the author stated none, none is claimed. That fails the shipping rule even if a later reader treats the residual of a 1-stem lead model as "rhythm."
- `num_stems: 1` plus `target_instrument: Lead` is a single learned target. The catalog's two stem names (`Lead`, `Rhythm`) are labels in `models.json`, not a second head in the YAML. This is not a two-output guitar-versus-guitar network.
- The 337 MB file is small enough that the weights themselves fit in an 8–16 GB machine. Peak inference RAM was not measured. Running without the `flash-attn` package is what the opened `attend.py` already does; the published YAML still sets `flash_attn: true`, which selects PyTorch SDPA rather than the einsum path. This checkpoint was not executed on CPU or Apple Silicon in this pass.

### Gaps
- No page opened states which test set produced SDR 3.2232.
- A direct HTTP HEAD of the resolve URLs from this environment returned 403 before a redirect (sandbox), so Content-Length was not re-measured over HTTP. Size and hash come from the Hugging Face file-list API.
- `forward()` in `mel_band_roformer.py` was not opened, so the exact tensor layout for `num_stems: 1` is taken from the YAML fields, not from a line-by-line read of the forward pass.
- No statement by Dry Paint Dealer Undr was found. The MSST page quotes someone, in the same bullet as those models, saying "my own very mediocre model for it that I never shared." That sentence is not tied to a filename. — [MSST Bible](https://msst-bible.pages.dev/lead-and-rhythm-guitar)

## audio-separator / UVR model index (Anjok07, nomadkaraoke, jarredou, aufi)

### Takeaway
No lead-versus-rhythm or guitar-versus-guitar filename was found in the audio-separator README, its 15 March 2026 model-mapping doc, the UVR discussion that asks for this split, or Hugging Face author searches for jarredou and aufr33. The guitar entry those pages do list is Demucs `htdemucs_6s`, one guitar stem among six.

### Cited Findings
- nomadkaraoke README and the PyPI page for audio-separator 0.49.0 name guitar as a stem UVR-style models can emit. The concrete filename in the list example is `htdemucs_6s.yaml`: vocals (9.7), drums (8.5), bass (10.0), guitar, piano, other. Six stems, one of them a single guitar. No lead/rhythm filename appears in that README. — [README](https://github.com/nomadkaraoke/python-audio-separator/blob/main/README.md); [PyPI 0.49.0](https://pypi.org/project/audio-separator/0.49.0/)
- `docs/deton24-model-mapping-and-ensemble-guide.md` is dated 2026-03-15. A full-text read of the fetched page has "lead" only in karaoke / lead-vocal presets. It has no guitar lead/rhythm row. — [mapping guide](https://github.com/nomadkaraoke/python-audio-separator/blob/main/docs/deton24-model-mapping-and-ensemble-guide.md)
- Anjok07 discussion #2021, "Is there a way to separate rythm guitars and lead guitars?", opened 31 October 2025 by Ztellar. The page shows 0 comments. — [discussion 2021](https://github.com/Anjok07/ultimatevocalremovergui/discussions/2021)
- Hugging Face `author=jarredou&search=guitar` returned `[]`. `author=aufr33&search=guitar` returned `[]`. aufr33 is the UVR author usually meant by "aufi" in this ecosystem; no separate "aufi" model index was found. — [jarredou search](https://huggingface.co/api/models?author=jarredou&search=guitar&limit=20); [aufr33 search](https://huggingface.co/api/models?author=aufr33&search=guitar&limit=20)
- A June 2025 IsolatedTracks thread says `htdemucs_6s` in UVR's Download Center outputs guitar and piano, and a reply says lead/rhythm or acoustic/electric was not available then. That is a forum claim, not a file list. — [r/IsolatedTracks](https://www.reddit.com/r/IsolatedTracks/comments/1l2d5zz/any_rumours_of_uvr5_outputting_additional_guitar/)

### Inferences
- Nothing in the opened 2025–2026 UVR / audio-separator write-ups adds a lead-versus-rhythm checkpoint to the index those apps download.
- `htdemucs_6s` does not answer the objective. It emits one guitar stem against the rest of a mix.

### Gaps
- The runtime `models.json` that audio-separator downloads from its GitHub model release was not opened as a raw file. Absence is established for the README, the March 2026 mapping doc, discussion #2021, and the jarredou/aufr33 Hugging Face searches, not for every byte of that release asset.
- Anjok07's in-app Download Center JSON was not fetched. The discussion with zero replies is the page that asks the question inside that project.

## Did MVSEP, ZFTurbo, or the MSST community publish the lead/rhythm weights after the March 2026 note?

### Takeaway
No public weight file. MVSEP still offers Lead/Rhythm Guitar only as separation type 101 on the API. The news page through 15 October 2026 does not link a checkpoint. The MSST Bible still points at the service and at the Dry Paint models already covered above.

### Cited Findings
- The full API page, fetched 8 December 2026, still lists `MVSep Lead/Rhythm Guitar (lead-guitar, rhythm-guitar)` as sep_type `101`. Options: `0 - Two-stage model (SDR: 9.21) (default)` and `1 - One-stage model (SDR: 9.02)`. The create-separation endpoint is `https://mvsep.com/api/separation/create` and requires `api_token`. No checkpoint URL is on that page. The same type-101 block is on the Germany-2 mirror. — [MVSEP API](https://mvsep.com/en/full_api); [de2 API](https://de2.mvsep.com/en/full_api)
- News, March 2026: "We have introduced" MVSep Lead/Rhythm Guitar as item 1 in a table of site models with demo links. The same post thanks Dry Paint Dealer Undr for help creating MVSep SATB Choir (type linked as algorithm 104), not for a guitar weight download. — [MVSEP news](https://mvsep.com/en/news)
- News dated 2026-10-15: new site models for pedal steel, risers, clap, and other instruments, plus "new weights" inside the site's Bowed Strings algorithm (BS Roformer by gilliaan, SDR strings 4.69) and a karaoke model (SDR 10.77). Lead/rhythm guitar weights are not in that item. — [MVSEP news](https://mvsep.com/en/news)
- The API page also still lists single-guitar site models, not files: Guitar type 31 (guitar, other; default BS Roformer SW, SDR 9.05), Acoustic Guitar type 66, Electric Guitar type 81. — [MVSEP API](https://mvsep.com/en/full_api)
- MSST Bible "Lead and rhythm guitar" lists moises.ai (paid), MVSep Lead/Rhythm Guitar as a 1-stage and 2-stage service, a ZFTurbo reply that the two-stage model extracts guitars first, Stereorize by gilliaan as a model someone found could sometimes separate rhythmic versus lead playing, the BS-Roformer MVSep Mega 53-stem model, phantom-center extraction, and "Dry Paint Dealer Undr's Melband Roformer and Demucs Lead and Rhythm guitar models." The page does not show a `.ckpt` filename or a license. The Demucs lead/rhythm file is not in any file list opened in this pass. — [MSST Bible](https://msst-bible.pages.dev/lead-and-rhythm-guitar)
- ZFTurbo's public training repo was opened only for `attend.py`. No lead/rhythm checkpoint is linked from the news or the API page into that repo.

### Inferences
- SDR 9.21 / 9.02 are MVSEP's published figures for the hosted type-101 models. The test set is not named on the API table. Those numbers are not the filename SDR 3.2232 of the public Mel-RoFormer, so they are a different (or at least unpublished) system.
- An API and a Gradio-style hosted demo remain "cannot ship." October 2026 did not change that for lead/rhythm guitar.

### Gaps
- MVSEP's "open models" GitHub topic, mentioned in older news for other algorithms, was not opened as its own thread. The news items after March 2026 that were opened do not point that topic at a lead/rhythm file.
- Stereorize's model and YAML links on the MSST page did not survive conversion to text, so that file was not opened. The visible description is a listener anecdote about rhythmic versus lead playing, not a two-guitar stem spec.
- No Demucs lead/rhythm `.th` or `.ckpt` from Dry Paint Dealer Undr showed up in the file lists. The Bible names it; the files opened do not include it.

## Any ONNX or Core ML two-guitar model sized for 8–16 GB?

### Takeaway
No. The Core ML RoFormer packages opened this pass are a vocal model and a six-stem model with one guitar stem. No ONNX two-guitar file was in the searches or file lists.

### Cited Findings
- `TrevorJS/MelBandRoformer-Vocal-CoreML` is Kimberley Jensen's vocal Mel-Band RoFormer (MIT, 228 M parameters) as a float16 Core ML package. Files include `mbr_fp16.mlpackage/Data/com.apple.CoreML/weights/weight.bin` (490 MB). "The instrumental is the mix minus the vocals." It is not a guitar model. — [README](https://huggingface.co/TrevorJS/MelBandRoformer-Vocal-CoreML/blob/main/README.md)
- `jonkubis/BS-ROFO-SW-Fixed-CoreML` is a Core ML port of jarredou's BS-Rofo-SW-Fixed. Outputs are bass, drums, other, vocals, guitar, piano. One guitar stem. The README's timing table is a 16 GB MacBook Air, FP16, `cpuAndGPU`. The checkpoint it converts is `https://huggingface.co/jarredou/BS-ROFO-SW-Fixed/resolve/main/BS-Rofo-SW-Fixed.ckpt`, which is the six-stem model, not a lead/rhythm model. — [GitHub README](https://github.com/jonkubis/BS-ROFO-SW-Fixed-CoreML)
- `noblebarkrr/mvsepless_resources` is tagged `onnx`, but the lead/rhythm and guitar files opened in `mel_band_roformer/` are `.ckpt` plus YAML, not `.onnx` or `.mlpackage`. — [model API](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources); [folder tree](https://huggingface.co/api/models/noblebarkrr/mvsepless_resources/tree/main/mel_band_roformer)
- Hugging Face searches for "two guitar", "guitar duet", and "lead rhythm guitar" returned no ONNX or Core ML repo. See the search citations in the Hugging Face section.

### Inferences
- A six-stem Core ML model that happens to emit "guitar" is the same product shape as `htdemucs_6s`: one guitar versus everything else. It is not a lead-versus-rhythm file, and this pass did not re-check jarredou's weight license.
- There is still no ONNX or Core ML two-guitar model to vendor.

### Gaps
- The noble repo was not walked outside `mel_band_roformer/` for a differently named `.onnx`. The lead/rhythm catalog entry points at the `.ckpt` only.
- No Core ML conversion of `model_mel_band_roformer_ep_72_sdr_3.2232.ckpt` was found. The vocal Core ML recipe is a different model.

### Vendor decision
No. As of 8 December 2026 this desktop app still cannot vendor a lead-versus-rhythm guitar weight.

The only hashable lead/rhythm file is the 337,073,664-byte Mel-RoFormer (`b3c47bca33609ca1ba0bb2d2076410bfd1eb941b051b72afc1f3e24d12b17eef`). It fails the license rule: the preservation card states that no author license is claimed, the listra92 card shows only `license: openrail++` with no author grant, and the December mirror has no license text at all. It also fails the two-output reading of the objective: the opened config sets `num_stems: 1` and `target_instrument: Lead`. GuitarDuets, MVSEP type 101, and the UVR indexes still have no shippable weight beside that file.
