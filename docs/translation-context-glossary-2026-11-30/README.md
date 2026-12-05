# Context-aware audio terminology in bilingual translation — 30 November 2026

Parent: `71b4345a03fabbb15a58cac1c4a008b6b259f425` on
`feature/linkscribe-v03-reliability`, draft PR #2. The release gates and newest
continuation comment were read before this change.

## Observed failure

The real Ollama 0.40.12 / `qwen3:4b` run on parent `369d8a2` exposed a clear
audio-domain terminology failure. In the first English-to-Greek case, the model
rendered “transcript” and “transcription” using `μετάλλευση` (mining/exploitation)
rather than the written record of speech and the speech-to-text process. The
evaluation's required-term indicators correctly flagged both terms. This was
not merely a style preference: the output changed the subject.

## Production change

The generic Ollama translation request now receives a short bilingual
terminology note only when the source itself contains a transcript/transcription
term **and** clear audio/recording context:

- English → Greek distinguishes a saved transcript
  (`απομαγνητοφωνημένο κείμενο`), transcription
  (`απομαγνητοφώνηση`) and translation (`μετάφραση`).
- Greek → English distinguishes the written transcript, the speech-to-text
  process and translation.
- Academic transcripts, manuscript transcription without audio context, and
  recordings without transcript terminology do not receive the note.

The hint is appended to the system prompt, not mixed into source data. Source
segments, timestamps, batching, 1,000-byte source JSON limit, response schema,
model selection, temperature, context, output limit, numeric/script guards,
provider policy and failure behavior are unchanged. This is a prompt candidate,
not a semantic validator or a guarantee of correct translation.

## Deterministic verification

Five focused tests use the real production request builder with synthetic model
responses. They check both directions, source immutability, unchanged source
content in the user message, and the negative cases that must not trigger the
audio glossary. These tests do not establish model accuracy.

## Actual model verification

The push-triggered independent QA workflow is expected to run the unchanged
12-case translation corpus with the default `qwen3:4b` model and retain the
exact request/response artifact. The result must be independently reviewed
against the existing frozen references and criteria. No fresh validation set
is opened by this development change. A successful response or lexical
indicator pass is not semantic approval.

Version remains 0.3.0. All v1.0 release gates remain open.


## Review correction before acceptance

The first pushed implementation at `f427ab1` contained a double-escaped
Python regex word boundary in the English source-term matcher. A direct local
probe showed that it did not recognize the observed phrase, so the first
candidate's pending workflow results are not counted. The source was corrected
to use the actual word-boundary expression. The five request-builder tests
remain the acceptance check for this helper; the corrected exact-head hosted
run must pass before any prompt effect is discussed.


## Second implementation correction

The exact-head hosted logs for `9a42d76` showed that the initial fix corrected
the opening word boundary but left the closing boundary double-escaped in both
English regexes. The new request-builder test therefore still failed on
Python 3.11 and 3.13 (1,096 passed, 1 failed, 54 subtests). The production
matcher now uses a single real word boundary at both ends of each expression.
The local normalized-context probe was rerun for the English audio case, the
Greek audio case and all three negative controls. The corrected exact-head
hosted run is still required; neither earlier candidate's results are counted.
