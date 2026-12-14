# Native sentence-ending constraint — 14 December 2026

Exact parent 06d96f4c1a1f451a2afc683d8b0a57f472118850, draft PR #2. Source recovered from artifact 16756301559; manifest commit and inner source ZIP SHA256 4f292e9867250ce01e660dba8c195b6a49a87a531b0a6f58218408816c0aaae3 verified. Parent enhancements.py SHA256 98103fa7dc79bcaa8b9639109a2b35ad0715298a1fe68e79dc9a935cc1d1056a matches the native evaluation source binding.

## Exact-parent actual results

[Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49296897165), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49296897228), [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49296897032) passed. [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49296897169) passed both Python API jobs, fresh Linux installation and real upload; native translation and direct summary jobs failed, combined summary corpus gate failed. Translation: 9 automatic passes, 2 review flags, 1 error, all 12 cases attempted. Actual translation artifact 16757741050 ZIP SHA256 bffe0bb87c61d765d220a424e6db4b1308999e69c6e369393f4abab65c1c3932. The preceding isolated unit recovery actually executed on the entire affected source entry and restored "500 sats" (both satoshi quantities retained). This is a real improvement in explicit unit preservation, not semantic approval: the case remains review-flagged, Bitcoin spelling and awkward Greek remain.

The long EN-to-EL archive case again failed on the framed sentence ending "κείμε..." with done_reason=stop. The previous validator correctly rejected it but the native schema still allowed it. Actual summary artifact 16759475390 ZIP SHA256 08f37d689920bf2d55c7d372df2e87d9d6c09f41727c18c69b75e9fa46435d8b: quotation/correction direct Greek summary exceeded its unchanged 644-character ceiling and was rejected; five of six structural cases passed. Long Greek took 707.156 seconds on this run. No semantic approval or whole-machine resource qualification.

## Candidate

For the existing alternate sentence frame only (unquoted complete declarative source sentences with the shared retry already spent), add a native JSON schema regex requiring a single terminal full stop after a non-dot, non-space character and excluding newline and Unicode ellipsis, plus a matching instruction. Independently validate the response before reassembly and retain the prior specific clip error. This deliberately does not admit incomplete punctuation even when runtime ignores grammar. Ordinary translation and noneligible spoken pauses, questions, quotes and fragmented source remain on the existing path. No new requests, no additional retry, output truncation, guessed repairs, change to source, corpus, model, options, timeout or release threshold. A full stop cannot establish completeness or fidelity; native grammar compilation and output quality require fresh inference.

New tests: parent 5/10, candidate 10/10; 29 combined framing/clip controls passed, 1209 selected translation regressions passed in 11.95 seconds on Python 3.13.5. Real source archive used. All 44 recorded native transport events replayed exactly on parent, candidate 43/44 exact plus only the one frame's schema/prompt change. All prior results including the actual clipping rejection reproduced; source metadata unchanged. Complete reference reply in local tests is synthetic; no new native inference or full application test claimed. Local yt_dlp, faster_whisper, PyAV and Ollama unavailable. No manual dispatch, no gate closed, version remains 0.3.0.

Tested Git blobs:
- enhancements.py: 4756879d576386c46f6f817b1f7a95eb0b80424e
- tests/test_translation_framed_clip.py: 6602809ae6c6b89a381e38cbf20f355a4b55e6e8
