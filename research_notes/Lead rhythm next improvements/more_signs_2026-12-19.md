# More signs that a lead part is not a rhythm part

Date: 19 December 2026. Candidates only. Nothing here is a threshold change, and nothing here is a reason to turn the repetition split on.

These signs are for one guitar stem when the mix is not a wide commercial pan: a home recording, a phone, or two parts bounced up the middle. They are cues the current gates do not already use. They are not the locked order (wide stereo, then who-plays-when, then the note mask only after stereo is refused), and they are not a retune of `MELODY_MIN_ACTIVE_SHARE` (0.15), `MELODY_VOCAL_OVERLAP_MAX` (0.45), `MELODY_SAME_REGISTER_SEMITONES` (4), or the note-mask harmonic rolloff (0.90).

Pack numbers below are the ones already written down from the two 18 December 2026 debug packs in `research_notes/Lead rhythm next improvements/amateur_and_original_songs.md`. Yorushika 「言って。」 emitted mid/side (correlation 0.44, side/mid 0.63, Lead 31%, Rhythm 69%, playing-level gap 1.0 dB, Rhythm active 99.8%, Lead active 50.9%). Full Speed Boy was near-mono (correlation 0.98, side/mid 0.11) and the old mid/side put 96.3% on Lead and 3.7% on Rhythm, with an energy gap of 14.2 dB. A later note-mask pass on that same guitar stem wrote 1,073 upper notes, Lead 19% of the audio while those notes are on, 9% of the whole song, Rhythm 76%. Both stems carried about 0.57 vocal energy. The carried run record, not that note, is where the playing-level gap of 7.9 dB and the MIDI picture (about 76 over about 45–57) are stated. This note does not remeasure those songs.

A sign runs only after a passing wide-stereo split has already been kept, so it cannot replace Yorushika's mid/side. It also cannot override a vocal-overlap refusal or a same-register refusal. Acoustic versus electric, and clean versus distorted, are rejected at the end. They are not lead versus rhythm.

## 1. Notes that start together

Plain-language cue. A rhythm chord is several notes in one attack. A lead note starts by itself, while the chord notes are already going or start at a different time.

Measurement. On the unsplit guitar stem's note list, group onsets that fall inside 35 ms. For each note at MIDI 62 or above, record whether that onset also contains two or more notes below MIDI 58. The number is the share of those upper notes that share the attack. MIDI 58 is the note-mask split already in `src/audio_to_tab/lead_rhythm.py` (`MELODY_SPLIT_MIDI`). MIDI 62 is that split plus 4 semitones, which is the line the partition currently always calls lead.

What it would do to the two songs. It must not change Yorushika: mid/side already passed, and this count is not a new stereo decision. It must not split a same-range centered pair: those notes sit inside 4 semitones and already stay one Guitar. It must not split a vocal-filled stem: both packs are about 0.57, above 0.45, and a singer's onsets are in the same mixed note list. On Full Speed Boy it would change the note mask only by moving upper notes that are really the top of the chord out of Lead. The packs do not report this share, so whether any of the 1,073 upper notes would move is [uncertain]. A moving line around MIDI 76 over chords around MIDI 45–57 stays a lead when its onsets are mostly unshared. This sign must not cancel that split because some chord tones happen to sit on top.

Already in code. Partly, and not as this gate. `extract_role_features_from_notes` builds the same 35 ms groups, then `RoleFeatures.lead_score` uses polyphony and melodic mobility to name two streams that already exist. `_partition_melody_events` applies the 35 ms test only to notes from MIDI 58 up to but not including MIDI 62, and only to decide that one boundary note belongs with the chord. A note at MIDI 62 or above is lead even when the chord starts with it. `score_candidate_pair` also has an onset term, and that term is the difference of energy flux between two streams after a split, not a count of notes that start together.

Source. Régnier, Martin, and Bigo, ISMIR 2021, as opened in `research_notes/Lead rhythm split tricks/role_and_failures.md`: 80% of rhythm-guitar bars contain a chord (two or more notes plucked together); 92% of non-rhythm bars contain single notes. That count is tablature bars, not these stems. The 35 ms window is the one in `lead_rhythm.py`. The share on these two packs is [uncertain].

## 2. Notes that start one at a time and are still a chord

Plain-language cue. A fingerpicked chord or a let-ring arpeggio starts one note at a time. That is still rhythm. "One at a time" is not a lead.

Measurement. Among onset groups that contain a single pitch, the share whose pitch class is already present in a low note that is sounding, or that started on the previous attack. A high share means the single notes are the chord, broken up. A low share, together with sign 1, means a line that is not the chord.

What it would do to the two songs. It must not change Yorushika. It must not refuse Full Speed Boy's high line: that line sits near MIDI 76 and the chords near MIDI 45–57, so the high line is outside the low chord's register. The packs do not count pitch-class membership, so the exact share is [uncertain]. It must keep a same-range centered pair as one Guitar, including a centered fingerstyle part. It must not treat a vocal-filled stem as two guitars.

Already in code. No. Melodic mobility does the opposite of this guard: successive single-note events that move by at least 1 semitone raise the lead score. An arpeggio that walks the chord would score as a melody. That score runs after a split, and it is not a refusal of one stem.

Source. The same Régnier note: arpeggios written as successive single notes with a let-ring marking are not counted as chords, so a chord-versus-single-note feature misses them, and fingerpicking can be accompaniment and melody at once. No opened page gives an audio pitch-class cutoff. The cutoff is [uncertain].

## 3. The high line is a riff that comes back

Plain-language cue. The same short upper phrase returns. A solo keeps changing. A riff that repeats is not a solo, even when it is the loudest guitar.

Measurement. On notes at MIDI 62 and above only, the number of times the same short interval pattern returns, and the length of that pattern in beats. This is a count on the note list. It is not a spectrogram mask, and it is not a reason to set `allow_repetition_emit`.

What it would do to the two songs. It must not change Yorushika. It must not turn the repetition split on for either song. Full Speed Boy's later pass found a moving upper line of 1,073 notes, which is already past the "one pitch" check (`MELODY_MIN_PITCH_SPAN` of 2). This sign would refuse that split only if those notes are one short cell repeated. The packs do not count repetitions of that line, so the effect is [uncertain]. A lick that returns once inside a line that otherwise moves must not refuse the split. A same-range centered pair stays one Guitar even if both parts repeat. A vocal-filled stem stays one Guitar.

Already in code. No. `repetition_mask` builds a repeating background from the spectrogram, and `split_lead_rhythm_guitar` calls it only when `allow_repetition_emit` is true. That flag defaults to false. The mask does not compare the upper note sequence with itself. Pitch span only checks that the upper notes are not a single MIDI number.

Source. Pati and Lerch, AES Semantic Audio 2017, as opened in `research_notes/Lead rhythm split tricks/role_and_failures.md` and in `research_notes/Lead rhythm next improvements/solo_boundaries.md`: a solo is improvised phrases that do not generally repeat and is longer than 2 measures; a riff is a short repeated melodic sequence; a lick is usually shorter than 1–2 measures. Rafii, Liutkus, Stöter, Mimilakis, FitzGerald, and Pardo, 2018, as opened in the same role note: on a full song the lead itself becomes redundant, so "it repeats" is not a separator. How many times Full Speed Boy's upper line repeats is [uncertain].

## 4. The high notes are one short fill

Plain-language cue. The high notes are a short burst, then the guitar goes back to chords. A chorus fill is not a lead part. A solo that is only a small piece of a long song is still a solo.

Measurement. The longest contiguous time, in seconds, covered by notes at MIDI 62 and above, after overlapping notes are merged into one run. Several separate runs do not add together. The published comparison points are a lick under 1–2 measures, a contiguous solo label shorter than 4 s, and an annotated solo no shorter than 6 s. The number this sign must not use is the upper notes' share of the whole song.

What it would do to the two songs. It must not change Yorushika: the 50.9% Lead activity there is the centered mid/side stream, not a high-note burst, and mid/side stays. It must not treat Full Speed Boy's 9% of the song as a fill. That 9% is the whole-song energy of the note mask, and a whole-song energy floor is already known to reject that solo. The 1,073 upper notes are not, by themselves, one lick. The packs do not give the longest single burst, so whether a 4 s rule would cut anything on that song is [uncertain]. The sign would change a centered home recording whose only high notes are one burst shorter than a solo, by leaving that burst in the chord part. It must not split a same-range centered pair, and it must not split a vocal-filled stem.

Already in code. The merger exists and is not this gate. `_covered_seconds` merges overlapping note spans, and only `_melody_same_register` calls it. The melody path's energy check is `MELODY_MIN_ACTIVE_SHARE`, the share of the stem while the lead notes are on, which is locked at 0.15 and is not a duration. `TEMPORAL_MIN_ROLE_SEC` (6 s) gates who-plays-when sections. Those sections are a different decision, and vocal energy removes their pitch credit. It does not measure the longest upper-note burst on the note-mask path.

Source. `research_notes/Lead rhythm next improvements/solo_boundaries.md`, from Pati and Lerch 2017: k = 4 s deletes a Lead run shorter than 4 s; their shortest annotated solo is 6 s; a lick is usually under 1–2 measures. The same note, from Fuhrmann, Herrera, and Serra 2009: a 5 s grouping fails on sections of 1–5 s. Full Speed Boy's 9%, 19%, and 1,073 notes are the later pass in `amateur_and_original_songs.md`. The longest burst on either pack is [uncertain].

## 5. One note rings on after the chord

Plain-language cue. A chord dies away until one note is left, and that leftover sounds like a melody. It is the tail of the chord.

Measurement. After an onset that contained two or more notes, the seconds until only one of those notes is still on, and whether the pitch-class spread at the start of that onset was a chord rather than a single line. Foulon's own example of the failure is a decay longer than about 5 s.

What it would do to the two songs. It would not have changed either emit. Yorushika stays mid/side. Full Speed Boy's upper part is 1,073 notes of a moving line, not one ringing chord tone, so a tail rule must not eat it. The sign is for a centered one-guitar take, or a phone recording, where the only "lead" is that tail: keep one Guitar. A same-range pair that is actually two parts stays one Guitar for the existing reason (same register), not because of this tail. A vocal-filled stem stays one Guitar.

Already in code. No. Who-plays-when uses chroma concentration per 2 s window. It does not ask whether a single remaining note continues a chord onset.

Source. Foulon, Roy, and Pachet 2013, as opened in `research_notes/Lead rhythm next improvements/solo_boundaries.md`: a chord decay longer than about 5 s that leaves a single sounding note falls outside the feature set. They name the failure and do not measure it. A guard that uses the chord's own onset is an inference in that note, not a tested algorithm. Whether either debug pack contains such a tail is [uncertain].

## 6. The high notes bend and the chord notes do not

Plain-language cue. Inside the note, the lead pitch moves (a bend or a vibrato) and the chord tones sit still. A straight-note solo is still a lead. This sign can support a split that other signs already earned. It cannot be required.

Measurement. On the bend list attached to each transcribed note, the median of the largest absolute bend, in semitones, for notes at MIDI 62 and above, minus the same median for notes at MIDI 57 and below. A positive difference says the upper notes move more inside the note.

What it would do to the two songs. It must not change Yorushika. It must not be required for Full Speed Boy: the carried run record already has a moving line (about MIDI 76 over about MIDI 45–57), and a solo can be in tune with no bend. Bend depths are not in the packs, so the difference on that song is [uncertain]. Requiring a bend would be a new way to refuse that split, and this note does not recommend that. Matched vibrato on a same-range centered pair stays one Guitar. Vibrato on a vocal-filled stem is not a guitar lead; the vocal gate stays in front of this comparison.

Already in code. The samples are stored and then dropped on the note-mask path. `_transcribe_guitar_melody` keeps the bend field from Basic Pitch. `_partition_melody_events` reads start, end, pitch, and amplitude, and ignores the bend. Who-plays-when does compute a different number: inside each 2 s window, pYIN steps smaller than 1.2 semitones are summed and passed through `tanh`, then mixed into the section score. That score is not a comparison of upper-note bends against lower-note bends, and it is not a note-mask gate. The same step size appears again in `_voicing_role_evidence`, which runs on two streams after a split.

Source. Mauch, Fujihara, Yoshii, and Goto, ISMIR 2011, as opened in `research_notes/Lead rhythm split tricks/role_and_failures.md`: pitch fluctuation of the predominant melody is one of four features for a solo section on a full mix. The output is a section label, not a bend depth on a guitar stem. `research_notes/Final lead rhythm separation/pitch_mask.md`: the Basic Pitch paper leaves note-level pitch bends as future work; the library's MIDI bends are a later packaging. No bend median for these two packs was written down. The difference is [uncertain].

## 7. The wide energy is a short copy, not a second guitar

Plain-language cue. The "wide" guitar is the same part, delayed by a few tens of milliseconds (a chorus, a short delay, or room wash). A real wide rhythm is its own part: about as loud as the center while both play, and not a shifted copy of the center.

Measurement. Two numbers on the guitar stem, before any mask. First, the playing-level gap between mid and side while both are in their loud frames. Second, the lag, in milliseconds, of the peak correlation between mid and side, searched only inside the short-delay range already written down for chorus and Haas delay (about 15–35 ms for a chorus voice, and up to about 20 ms before a copy is heard as a separate echo). A leftover copy is a quiet side whose correlation peaks inside that range. A second guitar is a side that stays loud and does not match the mid at those lags.

This is not the leftover-energy gate. `SIMULTANEOUS_MIN_ENERGY_SHARE` (0.08) already withholds a simultaneous split whose quieter stream holds under 8% of the energy. The comment on that constant says the 18 December packs put leftover splits at 2–5% and genuine two-guitar splits at 22–26%, and that a short burst can keep the playing-level gap under 12 dB. Full Speed Boy's old Rhythm was 3.7%, inside the 2–5% band. Yorushika's quieter stream is the 31% Lead, which is not that leftover band. The lag is the part the energy share does not measure: a delayed copy that is loud enough to clear 8%.

What it would do to the two songs. It must not change Yorushika. The wide stream is 69% of the energy, its side/mid is 0.79, and the playing-level gap while both play is 1.0 dB. That is a second part at its own level, not a quiet tail. The lag of that side against the mid was not measured, so a lag rule must not fire when the wide part is this loud. On the old Full Speed Boy mid/side, the 3.7% side is the leftover the 8% gate already names. A lag peak would agree with refusing that mid/side only if the peak sits in the short-delay window. That peak was not measured: [uncertain]. Refusing the mid/side must still leave the note mask free, so the high line over the chords may split. A same-range centered pair has almost no side and stays one Guitar. Vocal energy inside the stem is not width.

Already in code. The coherence mask is not a lag search. `_center_mask` scores inter-channel coherence, level balance, and phase, smoothed over about 80 ms, and uses that to separate centered bins from wide bins. It never shifts one channel against the other and looks for a peak at 15–35 ms. `_level_imbalance` records the playing-level gap and the minority energy share after a candidate exists. It does not record a lag.

Source. The song levels are `amateur_and_original_songs.md`. The 2–5% and 22–26% summary is the comment on `SIMULTANEOUS_MIN_ENERGY_SHARE` in `lead_rhythm.py`. The delay range is `research_notes/Lead rhythm split tricks 2/guitar_cues_and_data.md`: chorus voices about 15–35 ms, short delays up to about 20 ms, and no guitar SDR for separating that copy from a drier guitar. A correlation value that means "this is a copy" is not in that note. It is [uncertain].

## What was rejected

A sign that only renames the tone is not in the list above. Clean versus distorted, and acoustic versus electric, cut across role: a distorted rhythm part with a clean lead, a distorted lead over distorted rhythm, and two clean parts are all ordinary. Source: `research_notes/Lead rhythm split tricks/role_and_failures.md` (Moises ships those axes as mutually exclusive options; Pati and Lerch treat clean, distorted, chorus, and delay as a nuisance for finding the solo section, not as the definition).

YIN inharmonicity and harmonic-to-noise ratio are the same rejection. Foulon used them on one guitar, one job at a time, and spectral spread was the feature that failed when the guitar changed. They are not a gate for two parts in one stem. Source: the same role note.

No new paper was opened for this note. Where a pack does not contain the number, the row says [uncertain].
