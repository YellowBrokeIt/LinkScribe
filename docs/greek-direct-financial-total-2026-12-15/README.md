# Greek direct-summary financial total scope — 2026-12-15

Parent: c52873f5c91d050a106eb2907dffa52ce2a56c46; draft PR #2. Release gates unchanged. Version remains 0.3.0.

## Exact-parent hosted evidence

Independent QA: https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49507088902 (failed overall).
Platform 49507089079, browser 49507088900 and candidate archive 49507088905 succeeded. Independent API Python 3.11/3.13, real upload/Whisper/PyAV/SQLite/exports, fresh Linux installation and native translation jobs succeeded. Summary coverage remains 5/6 structural passes: Greek quotation/correction exceeded the 644-character limit (665), correctly rejected without replacing the source.

Long Greek summary now completed in 835.755 seconds (monitored 839.515 seconds). RSS 4232.8 MiB / PSS 4207.5 MiB against 6144 MiB; 2474/2474 cgroup and event observations, 11 verified zero-resident zombie observations, no missing observations, errors, pressure/OOM counter increases or swap. Host memory 16.76 GB, not modest-machine qualification. Long Greek artifact 16864906865: ZIP SHA-256 5e85011c0850a051b41c5a5ff38a13f5d72222f6426a3c574aeea482b1d1b189; summary report 94dfe7f9684598a57f6e540a82120905b80592cf80533bef2d10c9b1e4b46d51; memory report a061cf91063fb6f8d6571fcf1fc359aa443d6ce1c2a4e5286deadeb2c5276501.

## Reproduced defect and correction

The actual successful workshop summary omitted the explicit distinction that the EUR 39.60 quote was for all cables together, not per bicycle. The source states: Η προσφορά που συζητήθηκε ήταν €39.60 για όλα τα καλώδια μαζί, όχι για κάθε ποδήλατο.

The indexed Greek direct-summary projection now restores the explicit source total-versus-unit qualification only when a uniquely matched positive offer/amount declaration in one unquoted source turn binds the same exact currency amount and collective object in a single output sentence. Multiple claims, quoted or ambiguous context, existing per-unit language, different amounts/objects, and nonmatching output predicates are left unchanged. Both summary and selected key points use the corrected projection. Existing full size validation remains mandatory; no truncation or additional model requests. The independent evaluator reconstructs the projection separately.

Actual captured direct and unload requests/response replay (exact request hashes) uses short artifact 16863718641, ZIP SHA-256 286c692ff3ed2ef8ad435bea3d0d09dacfdc773e8de874953b5bc3c599abaa16; report SHA-256 9c5e06d08fde0c96695708432d6a7784fe7ab7ec97c21a5e757447b601e82ac0. Saved summary grows from 616 to 645 characters (654 limit), retains source, and preserves the restored qualification in referenced key points. SQLite and backup/restore verified. Synthetic overflow rejected; ambiguous/nonmatching cases unchanged. No fresh native inference is claimed.

## Local verification and limitations

Direct Git DNS unavailable; recovered exact candidate archive 16862552512, outer SHA-256 e3fe38f1cb56f874319e258d0da546a80e256bd56b77b0cb656664979053a064, source ZIP SHA-256 7b10856a351e5dba36d850b628f47eb33fbd5a04282bbebbba2c36c188fd435c; manifest matches parent; original source fingerprints match actual reports.

27 new tests. Focused combined: 89 passed. Broader Greek/summary/translation selection: 2144 passed, 12 subtests passed (18.74s), with test_translation_api.py excluded because local media/server dependencies unavailable. No native model installed locally.

Other semantic failures remain, including Greek grammar, missing distinctions and date supersession in long Greek, missing roles in English consent, missing permissions and unaccepted estimate in long English, and workshop grammar/omissions. No language semantic approval or whole-machine resource qualification. No production prompt, model, timeout, budget, schema, requirement or gate changed. Fresh automatic candidate QA required; no redundant manual hosted dispatch.
