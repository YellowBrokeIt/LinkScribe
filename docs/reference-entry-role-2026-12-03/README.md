# Reference entry entity-type protection — 3 December 2026

Exact parent: `d2377714d328bb5d1ea7e19f4b2d55820e0ba6b3`. Its [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47148840633) completed the translation phase with 8 automatic passes, 4 review cases and zero errors, while summarization had 4/6 structural passes. The [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47148840650), [browser QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47148840772), and [platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47148840643) succeeded. The exact source archive was recovered and verified against its manifest (SHA256 7111c5571c25c835b11353575183b328101e6b161825e08ad84253a72f88b963); direct git access remained unavailable.

## Actual failure and change

The real long Greek-to-English library translation now correctly retains the previously corrupted B-19 reference using the proactive marker and completes. However, the saved final paragraph translates "καταχώριση B-19" as "recording B-19", changing the kind of entity despite correct digits. Artifact 15750290681, final passage, is the source of the focused regression; earlier errors also remain (including name rendering). The change provides a source-local terminology hint only when an explicit singular Greek entry noun immediately precedes a unique opaque code and checks the final translation for the observed recording substitution, including reversed word order. It retains existing marker, numeric and other output checks, accepts entry/record equivalents, and excludes ambiguous repeated identifiers and unrelated recordings. There is no additional retry, model change or resource-limit change.

## Verification

- Exact parent transport replay: all 11 captured inference/control payloads matched; actual returned translation accepted.
- Candidate replay: 10/11 exact payloads; only final inference system guidance changed. The actual old response, with the correctly restored marker, is rejected for changing the entity type. A synthetic replacement of recording with entry in that response is accepted, with all other recorded payloads and responses unchanged. This is not fresh inference or semantic approval.
- 757 selected local translation/summary regressions passed, including the new focused tests. The original source is unchanged in the replay. Locally tested blobs: enhancements.py 0f7c3d8c5eec01fde0603bd14c9385e340cc1943; tests/test_translation_entry_roles.py 3561853863d4298393f40ff012fa25c99583dc7d.

## Limits and next work

The check is deliberately narrow; it is not a general terminology validator and may reject unusual legitimate wording. Fresh inference must verify that the hint produces a valid translation instead of simply rejecting it. Both long summaries still fail, and broad semantic, source acquisition, acoustic quality and resource gates remain open. No acceptance gate has changed; no release or full local app suite is claimed.
