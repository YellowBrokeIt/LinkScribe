# Framed translation interior ellipsis — 14 December 2026

Exact parent: 1f713a9fd0ec66c9e9f21eebbe7c1251619a9ad7. Draft PR #2. No acceptance or version changes.

## Actual results

[Independent QA 49371533835](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49371533835): Python 3.11/3.13, fresh Linux install, actual speech upload, both summary jobs and combined summary corpus check passed. Translation completed all 12 cases (9 automatic passes, one review, two errors). Long Greek summary structurally passed in 695.007 s. [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49371533795), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49371533780) and [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49371533856) succeeded. Structural results do not approve semantic accuracy.

Actual translation artifact 16801780656 ZIP SHA256 c6f423f3f470930b1065994f66dd35f0f78074c09e35b51061899c254190be04; translation-evaluation.json SHA256 6baa77d878b1a1aadaa227b27d8d1855eaf6cec6c3c3e9fce59df6d871edbf6c. Source candidate artifact 16800950450 contained the source ZIP SHA256 241c3a9352fdf0cdfb331faad41aa0a710286cc981c4921e1bdf4d324d90c432, verified against manifest and archive commit. enhancements.py SHA256 matches actual model evaluation.

The long English-to-Greek archive failed after 177.398 s. The fifth inference returned a clipped Greek sentence with an ASCII ellipsis, parenthetical editorial note, then English model commentary ending with a full stop. The existing final-stop schema admitted that exact string, although the independent editorial guard rejected it. The financial case's two requests completed in 31.374 s: the protected-marker grammar preserved all markers, but the recovery still rendered transfer as departure. The latter is not fixed here.

## Candidate

For the existing narrowly scoped complete declarative sentence frame only, change the regex to admit single interior stops (e.g. decimal amounts and abbreviations), not consecutive ASCII periods. Retain the single final stop, Unicode ellipsis/newline exclusions, independent validation, request count, model, input, budgets and prior recovery handling. No output text is edited or guessed. The runtime can still generate other forms of bad prose; this is not semantic validation.

## Local verification

* New focused controls: parent 1/2, candidate 2/2 (actual offending string was admitted by parent schema; runtime ignoring schema fails closed both before and after).
* Candidate frame and related tests: 31 passed. All maintained tests matching tests/test_translation*.py: 1202 passed.
* Independently replayed the actual five inference response arrays from the new artifact, using the exact first four source paragraphs in the existing fixture. The new candidate rejected the exact last response after five inference calls; there is no successful fresh inference claim.
* Exact candidate source Git blobs: enhancements.py a7f4d28d8641757ea25b3c1c1230eb889e4f1576; tests/test_translation_framed_clip.py 6c5d4f315153791551e380ec260583ffe1f4f547.

Native grammar compatibility and faithful output remain unverified. Next investigate the financial recovery failure without weakening the financial guard and continue resource qualification. No gate closed.
