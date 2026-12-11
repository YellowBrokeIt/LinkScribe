# Greek compact summary: retain omitted closing source (2026-12-11)

Parent: `98af7c380aa64dcfcb12231fdd80a81888b07085`. Draft PR #2. Version stays 0.3.0.

## Exact-parent actual native evaluation

[Independent QA 48697901173](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48697901173) completed. The isolated long Greek case now passed all structural checks in **700.451 seconds**, compared with the preceding 1351.876-second structural failure (48.2% shorter). All three English cases passed structurally. Both direct Greek cases failed: workshop timed out at 240.181s; quotation returned four sentences totalling 825 characters against the existing 644-character limit at 222.255s. Combined structural gate correctly failed (4/6). Translation completed 12/12, 10 automatic passes and two reviews, no semantic approval. Fresh Linux, Python 3.11/3.13 API, real upload/PyAV/Whisper/SQLite/exports, [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48697901196), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48697901346) and [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48697901175) passed.

Long actual model job 149690525508, artifact 16480712833:
- ZIP SHA256 dd6ff9e2eb6a22c329ee411a6a390652b544437c7f3741cb173af68f4d0a49d0
- summary-evaluation.json SHA256 3b93e6c8e73050819d0d327bd31535a3014ee4f2de9fd155f8ddf1db317c1f5c

Short actual model job 149690525655, artifact 16481725079:
- ZIP SHA256 573b312fd9381061b2d76c30fc4e1ad50f71e7a5901011ae88ff93ff356d931a
- summary-evaluation.json SHA256 c92e457f47b652554247b663d300569052bd7e395d24c6339560ee999de164b6

## Semantic review and correction

The structural pass is not semantic approval. The long Greek generated prose has grammatical errors, omits the distinction between two confirmed volunteers and three interested volunteers, omits the unpaid status of the quote and fails to retain the final permission scope and the four pending assigned checks. Its first chapter title is clipped at 60 characters. The 3200-byte synthesis request could not accommodate the original closing group; its final note retains just the 54/72 count. This checkpoint preserves the entire bounded, complete closing group separately from the unchanged AI prose when compact recovery could not include it in synthesis. The saved Greek label explicitly says verbatim source, not a summary. Original time and speaker stay intact. The closing group must be composed of complete unique source turns and fit within 1600 UTF-8 bytes including labels. If already present verbatim, partial, empty or oversized, do not append it. The public 12000-character limit and original transcript remain unchanged. No extra inference, new model, changed request bytes, budget or gate.

## Local verification

Recovered exact source from candidate archive artifact 16479884924: outer ZIP SHA256 21bbe123a70c00fa68c9235f347f9b5cb781d587de907c2caf656d61b2cbe41e, inner ZIP SHA256 759503ef8afea46edadd83778a316fe1d8f9580cc5f3ccb1ec4a52ba84ed5e09 matches commit-bound manifest. The existing 30-event capture matches actual parent request hashes and response message content; the three newly retained events are actual reduction, synthesis and unload responses. Replayed all 33 requests with exact payload hashes/timeouts; the parent fails the new closing-scope regression, candidate passes, preserving all 11 existing chapter times, exact generated prose/key points and original source. Independently reconstructed projection rejects removed evidence, changed speaker, count or generated prose. Actual SQLite save/reload, JSON/Markdown/ZIP exports and restore to a distinct database pass. All nine focused controls and 1677 selected summary/translation/Greek tests pass:
    PYTHONPATH=.:tests python -m pytest -q tests/test_greek*py tests/test*summary*py tests/test*translation*py --ignore=tests/test_translation_api.py
Compileall passed. Tested blob identities:
- enhancements.py 45596cb26b47cd8e52014559a07043ba368551b9
- tests/evaluate_summary_quality.py b4da7f6ab0c7247580be62c79d1aa2d2f0f3e7a6
- tests/test_greek_closing_source.py b94b4550aec0bce37cdf1d3df4606414228903c9
- tests/fixtures/summary_long_greek_success_98af7c3.json 097f90919c8383a3f9aa051718754797f736bda9

## Limitations and next work

Native candidate inference has not been run locally. This is supplementary source context rather than a correction of the model's Greek grammar or a proof of summary fidelity. The excerpt may duplicate paraphrased facts and makes the displayed summary longer. Earlier missing facts and the clipped title remain; short Greek timeouts/length failures still require investigation. No provider, ASR/speaker, translation, resource or summary semantic gate closed. Use normal exact-head hosted verification; do not duplicate or interrupt it.
