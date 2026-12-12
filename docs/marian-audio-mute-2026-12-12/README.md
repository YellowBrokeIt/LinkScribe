# Optional Marian audio-channel imperative correction — 12 December 2026

Exact development parent `52286d1fabddcd29ff60dc77bda080c96086b7f8`; candidate remains isolated for review. The previous contextual-pair experiment is not promoted by this change.

Recovered source artifact 16629585983 (outer SHA-256 `609a047f796666f45b8f0d85a9d9a80f00e6173c7693b845f5be3ab17a8948a8`; inner SHA-256 `0483ff0220b1f149fde58815a6f429c4e10ec9975471914c5142b2171c903a11`, exact parent manifest). Parent translator Git blob `a68fd005defbe99d8c2ce51a4e80178ace032d1c`. Downloaded actual native evaluation artifact 16600560099 (ZIP SHA-256 `16659fc2e51f1080b025c2c4d14c6a87dcfd440516c7ff630a893262d9a95f71`); both fixture hashes and all 18 complete fixture objects matched the committed corpus. The theatre cue is already exposed and is not independent validation evidence.

The actual model returned “Κούνησε το κανάλι του κοινού και ανήγγειλε ότι η πρόβα τελείωσε.” for “Mute the audience channel and announce that rehearsal is over.” The existing validator accepted it. The optional Marian fragment assembly now corrects only the known wrong imperative to “Σίγασε” when both fragments have a unique, corresponding explicit audio-channel object at the beginning and the same conjunction shape. Other text, quotation delimiters, timestamps, speaker labels, input text, native token budgets and existing validation are unchanged. No extra inference and no default backend change. This is not a general semantic validator.

Verification:
- Actual captured reply through the application with the native decoder boundary substituted: parent fails (wrong verb), candidate passes. Native call arguments and segment/source preservation checked. No fresh native inference.
- 23 focused cases passed including negative controls; 1,619 selected translation/Marian/summary tests + 12 subtests passed locally (15.68 s).
- All 18 retained native plans reconstructed the exact source and output, then replayed with the existing decimal correction and unchanged final validator. All 18 accepted; exactly one fragment changed by the new correction, no other metadata or wording altered. This is structural replay, not semantic approval.
- Local candidate blob `a5be5bbf04535e7bd06ac7ebdfe1d94c69265ce5`; focused test blob `31581f491b17239cc071a057cb1e0e0ea4bd9ebc`.

Parent hosted platform tests 49003729547, candidate archive 49003729539 and browser QA 49003729550 passed. Independent QA 49003729557 failed (known long Greek summary problem); no redundant hosted run requested. Other known issues including actor continuity, Mars/Aris and Greek summary accuracy remain. Full application media, browser, whole-machine resource qualification and fresh candidate native verification not performed locally. No v1.0 gate weakened or closed; version remains 0.3.0.
