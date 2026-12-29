# Literal caption entity fidelity — 2026-12-29

Parent cumulative review 42fd46dec48c519791feeaabc24394febdabfc3c; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and continuation #8175608234. Current app.py parent blob d37cf545eba98cbfad5abf4ec6047f0dc2798afd.

The declared dependency floor youtube-transcript-api v1.2.4 already XML-decodes and HTML-unescapes captions in _TranscriptParser.parse; inspected upstream tagged source (blob 55baa426ff89bad218339ce108d7c080351f66b4) and current upstream implementation. LinkScribe then applied html.unescape again, altering literal entity notation (including numerical character references), and dropping entire cues if the notation became whitespace. Remove only the second decode, retaining existing trimming, Unicode/type checks, timing, language selection, and provider access policy.

Upstream reference: https://github.com/jdepoix/youtube-transcript-api/blob/v1.2.4/youtube_transcript_api/_transcripts.py

Local targeted regression used the recovered production caption functions, recovered v1.2.4 parser implementation with actual defusedxml and standard-library HTML processing, and controlled track listing. Full package and application dependencies were not installed; the local harness supplied surrounding imports/metadata validation. The seven failures were five changed literal-text cues and two erased cues. Parent 6/13, candidate 13/13 (0.04 s). English/Greek, ordinary ampersand, Unicode, timestamps and malformed text controls included. Test file blob 06aa02863970943e0c7c5c45c92fbe7dc0c0a63a. This is a local parser/projection regression, not live provider qualification. The new repository test imports the actual dependency and app for future full execution.

Clone DNS failure confirmed. Hosted cumulative job 160112353523 log retrieval returned HTTP 404 BlobNotFound again. No additional hosted run for the isolated correction. No fresh native ASR, full application/browser/installation qualification or acceptance gate closure. No change to version, supported providers, model, input limits, access rules or release requirements.
