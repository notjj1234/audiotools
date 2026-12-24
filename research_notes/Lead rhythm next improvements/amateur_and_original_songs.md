# Original songs and home recordings — lead versus rhythm

Date: 18 December 2026. This note adds the home-recording case to the 8 December 2026 notes in this folder. It does not replace them, and nothing in the app links to it.

Songs in scope: one guitar, two guitars bounced up the middle, a phone recording, a DAW export with both guitars centered. It does not add a separator.

## What the two debug packs showed

Both packs are this app, version 0.1.7, Lite, `htdemucs_6s`, `prefer_split`.

- ヨルシカ - 言って。 (pack generated 2026-12-18 22:04 local). Guitar left/right correlation 0.44, side/mid 0.63. Split method `midside`, reason `split`. Lead 31% of guitar energy, Rhythm 69%. Playing-level gap 1.0 dB. Lead is centered (correlation 0.97); Rhythm is wide (side/mid 0.79). Rhythm is active 99.8% of the song, Lead 50.9%. Source: that pack's `AGENT_REPORT.md`.
- フルスピード・ボーイ (pack generated 2026-12-18 20:09 local, before the note mask). Guitar correlation 0.98, side/mid 0.11. Method `midside`, reason `split_labels_unsure`. Lead 96.3%, Rhythm 3.7%, energy gap 14.2 dB. The center mask sent 90% of the spectrum to the centered stream. A later check with the note mask, on the same guitar stem, wrote a split: 1,073 upper notes, Lead 19% of the audio while those notes are on, 9% of the whole song, Rhythm 76%. Sources: that pack's `AGENT_REPORT.md`, and the re-split run in this session.

Vocal overlap on the guitar stem was about 0.57 on both songs. Bass share inside the guitar stem was 0.30 (Yorushika) and 0.40 (Full Speed Boy).

## What published work allows this app to claim

- Musicians practicing preferred a solo that still contained the other part over a solo full of clicks and dropouts. A clean multitrack split was preferred to the mix. That second result assumes a high-quality split. Source: Cano, Dittmar, and Schuller, JASP 2014, as opened in `research_notes/Final lead rhythm separation/what_to_do.md`.
- No opened paper from 2018–2026 asks guitarists to rate a lead-versus-rhythm guitar split while playing. Source: the same note.
- Features that tell solo from comping (single notes versus chords, register) work on one guitar doing one job. They fail when two guitars overlap in the same texture. Sources: Foulon et al. 2013 and Régnier et al. 2021, as opened in `research_notes/Lead rhythm split tricks/role_and_failures.md`.
- A timeline ("this section is the solo") does not recover the chords playing under the solo. Source: Pati and Lerch 2017, same note.
- The only opened numbers for two guitars from one stem are GuitarDuets. On real classical duets the second guitar's SI-SDR stays negative. Estimated note labels barely move that number. There is no public checkpoint with a URL, a hash, and a license this desktop app can ship. Sources: `research_notes/Final lead rhythm separation/what_to_do.md` and `research_notes/Lead rhythm next improvements/missed_sources.md` (checked 8 December 2026).
- Basic Pitch on acoustic GuitarSet has onset F-measure 0.79 for one guitar. It returns one mixed note list. No opened paper gives that number for two distorted electrics summed to the center. Source: `research_notes/Final lead rhythm separation/pitch_mask.md`.
- A harmonic mask built from an estimated pitch, with a steep harmonic rolloff, misses the energy of a distorted tone. On the Full Speed Boy solo clip, rolloff 0.35 kept 9% of the clip on Lead; rolloff 0.90 kept 33%. Source: this session.

## What an original recording usually is

| Recording | Cue the stem actually has | What the app can do honestly |
|---|---|---|
| One performance (singer-songwriter, one take, phone) | One pitch texture | Keep one Guitar |
| Two guitars panned apart, even in a home mix | Left/right or center/wide, both parts loud | Spatial or mid/side, as on Yorushika |
| One guitar: chords, then a solo, then chords | Time, not stereo | Temporal split |
| Two parts bounced to the center, different register (chords under a higher line) | Notes, not stereo | Note mask, as on the Full Speed Boy re-split |
| Two parts bounced to the center, same register, both playing | Neither stereo nor a pitch split | Keep one Guitar |
| Loop under a changing line | Repetition | Stay off until a person listens (`allow_repetition_emit`) |
| Room mic, vocal loud inside the guitar stem | The transcriber hears the singer | Fix the guitar stem before any split |

## Recommendation

Do not aim for two stems on every song. Aim for the split the recording supports, and one Guitar when it does not. That is the practice result above, and it is already the product rule.

The order that matches the table: wide stereo first, then who-plays-when, then the note mask only when stereo was refused and the notes move, otherwise one Guitar. A second neural model is not the next step: nothing shippable exists, and the published second guitar is the kind of leftover the practice test ranked as worse than the unsplit stem.
