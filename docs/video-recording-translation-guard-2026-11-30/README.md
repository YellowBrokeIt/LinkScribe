# Video recording must not be translated as speech transcription

Parent: `1b368d1d99bb133519f2c4357afa898dafe452d4` on
`feature/linkscribe-v03-reliability`, draft PR #2. Version remains 0.3.0.

## Exact production output that exposed the defect

The exact-head workflow [46339141992](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46339141992)
ran the actual default Ollama 0.40.12 / `qwen3:4b` Q4_K_M model
(digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`).

In its real bilingual smoke, the source segment was:

> Maria recorded 3 short videos in Athens.

The generated Greek segment was:

> Maria απομαγνητοφώνησε 3 σύντομα βίντεο στην Αθήνα.

The model changed filming/recording into speech-to-text transcription. The
translation passed structural, numeric and writing-system checks, so it was
saved as a completed translation. This is a real semantic defect, not a
synthetic test result.

The same exact-head twelve-case evaluation reported 6 automatic passes, 3
review flags and 3 errors. Independent inspection also found severe word and
relation errors in the long English-to-Greek case and a name shortening
(`Ελένη` to `Ele`) in the Greek-to-English case. Those failures remain
unresolved; this change addresses only the video/transcription confusion.

## Production correction

The bilingual request builder now adds a conditional video-recording note only
when the same source segment contains both a video/clip term and an explicit
recording/filming action. The existing audio-transcription glossary remains
separate and can coexist with the video note.

A narrow post-translation guard checks each original segment independently.
For an explicit video-recording action without an explicit transcription action,
it rejects a Greek transcription verb in English-to-Greek output or an English
transcription verb in Greek-to-English output. A source that explicitly says
both "recorded a video" and "transcribed its narration" remains allowed.
Rejected output is not saved as a completed translation; the original transcript
remains available.

No reference translation, case-specific name, model change, decoding option,
provider permission, request budget, output schema, numeric guard or release
threshold is added or changed.

## Candidate correction before counting tests

Source inspection of the first checkpoint `3c895fa` found that the newly added raw-regex patterns had doubled word/word-character escapes. That would make the prompt-context matcher miss the observed video-recording phrase. This was caught before treating any focused test result as a pass. The follow-up below uses real Python regex boundaries; the first candidate is superseded and is not counted as verified.

## Local verification

Six focused tests cover:
- Conditional English-to-Greek video guidance while retaining the existing
  audio-transcription glossary.
- Conditional Greek-to-English video guidance.
- No video guidance when a video is mentioned without a recording action.
- Rejection of the exact observed Greek transcription substitution.
- Rejection of the reverse-direction English substitution.
- Acceptance when the source explicitly contains both video recording and
  speech transcription, plus ordinary audio transcription without video.

The helper patterns were also exercised directly against both observed error
shapes and the legitimate combined-action control. Exact-head hosted tests and
a fresh actual default-model evaluation remain required.

## Limitations

This is a narrow relation guard, not a grammar or semantic validator. It does
not fix personal-name transliteration, ordinary word-sense errors, long-form
coverage, negation, or summary faithfulness. A new automatic pass would still
require independent source/output review. No v1.0 release gate is closed here.
