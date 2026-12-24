# Protected Greek subject recovery — 1 December 2026

Parent: 45f3f6874a84f584e8275175bd69c7be4c522422. Draft PR #2. Version stays 0.3.0.

## Exact-parent observations

- [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46677729297), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46677729275), [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46677729268), independent Python 3.11/3.13, fresh Linux and actual audio upload passed.
- [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46677729313) failed both actual model jobs. Translation job 142751044463: 7 automatic passes, 3 review flags, 2 errors; summary job 142751044568: 3/6 structural passes. Both direct Greek cases timed out at 240 seconds; long Greek failed on final synthesis after 12 intermediate requests and 968.695 seconds overall. No cause such as OOM is established.
- The long English archive translation now completed with review flags; semantic approval remains open. The short Bitcoin-amount case still returned copied/incorrectly divided English on recovery, then failed numeric validation.
- Actual translation artifact 15504333051 SHA-256 e9b5c3687444b6027dac7c749623196cb1a259f558dee6b6c31db382d1e39898; summary artifact 15507781433 SHA-256 30a1eb4b01da77375f4ae3d77971f327faf97653c3b1a4f19704dc87e1586e63; both match GitHub metadata. Extracted reports SHA-256 e59a09d18c090932ff4d16871816d3bfaef14c5ee08b789e493e59be154824c6 and da66778b9f3042ddec8160402c389b50c2c1b007d64b73e226ef35dbd4b88aff respectively.

## Candidate

The actual Greek distinct-name case again collapsed Eleni and Elena on the initial request. The protected retry preserved every marker, but returned "The [[LSNAME_C]] is the translator." The existing final grammatical guard rejected it. Rather than relaxing the guard or silently editing generated English, a narrow source-side representation change includes the singular nominative article inside the protected name marker only when the source entry starts with that article and name immediately followed by an explicit Greek copula (είναι or ήταν). Other positions, prepositions, case cues, original source, exact marker validation, final grammar checks, request budget, model and limits remain unchanged. This represents the grammatical subject, not a general name or grammar repair.

## Verification

- Exact-parent candidate artifact 15504256023 SHA-256 7ba90f7c82cbba0efb91d31899e76586d495555339f290e042a7f866eae055e8 matched GitHub metadata. Inner source archive SHA-256 cc44bb008916b9c4ad91632f74126e48e5be494dc0b090e77e425dd409df693f matched its exact-commit manifest. Original changed-file and gate-document Git blobs matched GitHub.
- Focused tests: 15/15 parent, 21/21 candidate including six positive/negative source-representation cases. Existing rejection of the bad English article remains in place. Selected translation, Marian, feature and Greek summary suites: 507 passed. Python syntax checks passed.
- Replay of the two exact observed model replies still rejects the wrong article. Replay with only the retry reply synthetically corrected accepts the distinct names, preserves source, timestamps and speaker labels and uses exactly two requests. No new model execution or semantic approval claimed.
- Tested blobs: enhancements.py e57447a41be7b02c5e78a9846a2f79e3fb6caabc; tests/test_translation_protected_names.py 292bc0d7b74b1cd6534a6862215f81c6635d742d.

Actual new inference, semantic review, Greek synthesis latency, provider access, broader ASR/speakers, whole-machine resource limits and packaged installation remain open. No acceptance gate weakened.
