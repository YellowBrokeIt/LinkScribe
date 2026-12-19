# Protected financial amounts during copy recovery — 1 December 2026

Parent: 5689a684171d939e2483a7a69d00ba577c0022fe. Draft PR #2; version remains 0.3.0.

## Exact-parent verification

- [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46690329796), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46690329270), [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46690329267), independent Python 3.11/3.13, fresh Linux and real audio upload passed. [Independent QA 46690329327](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46690329327) failed translation job 142796458413; summary job 142796458396 passed all six structural cases, long Greek 586.038 seconds, 13 inferences. Semantic quality remains unapproved.
- Translation artifact 15513320799 SHA-256 8b91de8e5a4b830df7f437320e5bc9470c7ebbdf676f87a621aa3b053f790753; extracted report d48cd510ad579458de63b34535bca5cf4cf26c246048ca445b3cef99de4dcd50. Summary artifact 15513975871 SHA-256 036e1d8df650b1aacd0d2ce30375193d873499b91b030fafcd6ab93bcb213eee; extracted report b255872d64afb132334f713292d8a8d6ac08cee2748186494b066b29f8c2a50c. ZIP hashes matched GitHub metadata.
- Actual translation: 7 automatic passes, 4 review flags, 1 error, all 12 cases completed. The protected Greek subject retry now yields distinct Eleni/Elena and correct articles/roles; the automatic report still flags Nikos rendered as Nick. Long Greek summary retains 54 versus 72 and the replacement date/time, but omits important consent restrictions and payment qualifications. No corpus-level semantic pass.
- The remaining hard translation error is the Bitcoin-amount case: first reply copied both English inputs; retry returned the opening English fragment as entry 0 and the second sentence of entry 0 as entry 1, dropping the original second entry. Existing numeric guard rejected it.

## Candidate

Use a reversible financial-amount ledger only on the existing exact-copy recovery (when reference/name recovery does not take precedence). Eligible whole entries with explicit prefix currency symbols or sat/sats amounts receive unique opaque markers. Numeric values are parsed with the existing locale rules and restored using ungrouped target-locale decimal notation, preserving signs and units. Reject missing, duplicated, reordered, cross-entry, glued, invented and case-damaged markers, and copied prose even if localized numbers would hide it. Split entries, ambiguous amounts, marker collisions and budget overflow retain the existing unmasked path. Original text, per-entry numeric validation, other final guards, model, schema, single retry, timeout and generation limits remain intact. This is not a general currency/meaning validator and may conservatively reject legitimate reordered translations.

## Verification

- Exact-parent candidate artifact 15510824645 SHA-256 1d1a5823dbc4fd4dc3a9149ccecda458b85ea6942cb2cff378037949e0f32b0c matched GitHub metadata; inner source ZIP cc1bf689f80855a9b39cc3238e54f6e225b1bb9881c74791f50eed31d149e916 matched its exact-commit manifest. Parent changed Python Git blobs e57447a41be7b02c5e78a9846a2f79e3fb6caabc and 67984c73139dd58ff399d2a7fd313b558f5ed2b8.
- 527 selected translation, Marian, feature/API and Greek summary tests passed, including 32 copy-recovery tests; Python syntax passed. Existing transport contract tests preserve 2048 tokens, 240 seconds, same schema/model/options and explicit unload. An actual copied response followed by the actual corrupt retry fails closed; only synthetic protected recovery succeeds. Screening 25 parseable actual replies, conservatively treating each input as a whole segment, found only the observed Bitcoin-amount copy eligible.
- Tested changed Python blobs: enhancements.py f7cc4bc77a67ffa6189815a2ab1066d8573fe9c7; tests/test_translation_copy_recovery.py e99054bda329e025b1f25864353f28a3d4663204.

Actual new inference, semantic review, wider ASR/speakers, provider access, long-recording resource fit and packaged installation remain open. No release gate weakened.
