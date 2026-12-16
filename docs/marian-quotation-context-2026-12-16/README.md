# Marian: actual directional result, quotation repair, bounded alternatives (2026-12-16)

## Exact prior evidence

- Development head `b656a553bed939c59d640229550f9dcf38001d48`; prior isolated trial `badd1c976c2512812d54614efede69d838f03d9d`. Exact development source archive artifact 16975849117 inner ZIP SHA256 `9c9855cc6a7cbc4dbf758fb0b71ab3a5c898e08b30c191badbcb95e874689e8c`.
- [Actual native directional run 49774667372](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49774667372), [artifact 16986587215](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49774667372/artifacts/16986587215). ZIP SHA256 `4d7cd40c6d8da1bd7ca4a9d37860839fe516deb8bc72e9ebdd3d59fdf49d3da5`, evaluation.json SHA256 `0f0cd99d682ebd3af2a5c5744654c7a0fa4def8e914958b10cfd2e925c470976`. Runtime/source checks passed; 2/2 automatic passes, exposed cases only. Pinned native CPU int8 model, four threads, CTranslate2 4.9.1, SentencePiece 0.2.1.
- Evaluator elapsed 7.088 s, peak self RSS 401.457 MiB (budget 6144 MiB). Separate model setup measured 2:43.25 wall time and 1327944 KiB max RSS. Not a whole-machine or full application qualification.

## Independent reading of the complete actual translations

The short object/time case preserves the red folder, blue cable, small microphone, return of only the folder to Kostas, retention of the other objects and 18:30 versus 18:03. Elena is consistently recognizable (minor accent difference `Ελένα` rather than `Έλενα`). Acceptable on these exposed criteria, not independent holdout approval.

The long archive preserves all eight paragraphs; counts 17/3/42, monetary contrasts, names and review roles, request versus grant, final identifier LA-27, silence postponement, 16:30 and absence of additional approval survive. It has material errors despite automatic pass:

- `Only 3 speakers had agreed to public release` -> `Μόνο 3 ομιλητές είχαν συμφωνήσει να κυκλοφορήσουν δημόσια` makes speakers, not recordings, the implicit released object.
- `He copied the original files` -> `Αντέγραφε τα αρχικά αρχεία` changes completed copying to imperfect/ongoing copying.
- `One interview included the sentence,` -> `Μια συνέντευξη περιελάμβανε την ποινή,` mistranslates a quoted linguistic sentence as a punishment. The separately translated quoted instruction itself is preserved. Actual native inference request index 2, entries 0 and 1 (zero-based), source tokens and hypotheses retained in artifact.
- `The group had disabled outside network access during review.` -> `Η ομάδα είχε απενεργοποιηθεί εκτός πρόσβασης δικτύου κατά την αναθεώρηση.` reverses the action into the group being disabled and fails to state that external network access was disabled.
- Final folder gender/pronoun and several review/publication terms are awkward. No long-case semantic approval or default change.

## Candidate implementation and local verification

A one-unit lookahead with actual quote-state tracking plus first quoted sentence check retains the exact translation unit stream. In English-to-Greek only, an explicit text-bearing subject + inclusion verb + `the sentence` immediately before a real multiword, complete quote without obvious penal/legal cues can correct the matched Greek introduction's `την ποινή` to `την πρόταση`. The target subject, verb and punctuation must match; no alteration to quoted text, timing, metadata, model input, decoding, or inference count. This is conservative lexical correction, not a general semantic validator; ambiguous legal contexts can still exist and are a reason not to promote on replay alone.

Actual raw native response replay against the archived production parent and candidate matched all six recorded batch requests, source tokens and options in each implementation. A deterministic SentencePiece whitespace reconstruction reproduced the entire original saved translations exactly on parent. Candidate output differs only by `ποινή` -> `πρόταση` in the long case; the short case, rest of the long case, metadata and original input remain identical. No native model executed locally. This is exposed regression replay, not fresh inference. 24 new quotation tests, 145 Marian-focused tests, 1532 combined local translation/Marian regressions (archived evaluator), and five new bounded alternative-probe tests passed. Reconstructed directional evaluator and exact source binding also passed new focused tests.

A path-scoped hosted experiment reuses the already pinned directional setup, runs the same two exposed regressions, then collects all candidate hypotheses for five original, exact source windows (network sentence/context, copying sentence/context, complete quote). Greedy and four-beam/four-hypothesis comparison is diagnostic only; no automatic alternative selection or new production inference budget. All native windows must be under the existing source token cap; incomplete alternatives are recorded, not silently accepted. The same setup avoids another model download in a separate workflow. New native results require complete manual review before any promotion. No frozen validation set is newly exposed, no release gate weakened or closed. Version remains 0.3.0.
