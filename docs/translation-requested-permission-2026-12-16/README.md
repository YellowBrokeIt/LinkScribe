# 2026-12-16 — requested versus granted permission

Parent: c8de315c97b986e875cb71684191ce0468b94a79; draft PR #2. Source recovered from exact-head candidate artifact 16935269840 (inner source ZIP SHA256 189bdab8b87822e1545cc21af09823f77bb1be38bd80d98364450183b033d0b2). Source before changes matched Git blob and evaluation binding. Direct git DNS unavailable.

Actual independent QA [49663145044](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49663145044): both Python suites, fresh Linux installation, real PyAV/Whisper upload and translation passed execution; five short/English summaries passed structure; long Greek and combined gate failed. Long Greek job 152968109628: final synthesis timed out at 240s, 2428 prompt tokens, at least 622 generated tokens, total case 1451.25s. Source retained with warning, no fabricated summary. Platform run 49663145577, browser 49663145379 and candidate package 49663145488 passed.

Actual translation artifact 16937688863: all 12 completed (9 automatic pass, 3 review, zero errors). Previous postponement defect corrected in actual archive output, but development case long-en-el-community-archive dropped the explicit requested-permission clause in paragraph 7. Other semantic and grammatical issues remain. No holdout tuning.

Artifact ZIP SHA256:
- translation 16937688863: d10915b3bd5d2b076653c6f043478856277d1f39ec60af4791a33b525c10e277
- summary 16938951031: 350aaa228718abe27d7a0dce869f9a9b777787a42ae0f4f7102ab7f8b16c02b4
- long Greek 16939664128: ae4d5967e6a9db27c56793f15339bc2f936c6dd5b15b3a3d4e53b75dc3afd82a
- candidate outer 16935269840: efcb672f5b1a00f44a005fe3498690492d514334634c9f1e24f01e10987fbe80

Production: narrow English-to-Greek explicit grant-versus-request detection; request-local guidance and paragraph-aligned lexical evidence checks; uses existing single recovery allowance. Rejects missing request clause without modifying original transcript. Not a general semantic validator; lexical paraphrases and differing paragraph counts limit coverage. No model, deadline, resource, retry, version or release gate changed.

Local verification: 17 new focused tests, 71 combined focused passed. Initial broader run exposed 10 fixture interactions; corrected synthetic admitted-neighbor fixture and retained independent color-failure control. Final command:
    python -m pytest -q tests/test_*translation*.py tests/test_spent_retry*.py tests/test_isolated_*.py tests/test_ollama*.py
1486 passed in 19.13s.

Exact recorded transport replay: parent consumed 14/14 events, saved exact artifact; candidate consumed 12/14, only system prompt changed at index 10, all other compared payloads/deadlines matched, rejected defective translation after existing recovery allowance spent. No new inference. Successful alternative replies synthetic only.

Tested Git blobs:
- enhancements.py bd2edfbd9cb4133d17160c20d86462d9191d28c1
- tests/test_translation_requested_permission.py af83e81253dbfea1e283493befc06988c82fca10
- tests/test_translation_color_objects.py 1484b6f2a9de9612c2a32257efeb3fd5147da844
- tests/test_translation_reference_paragraph_recovery.py 8dff26a706071741940bbbd08689610ef990fd74

Remaining: actual new candidate inference; bilingual semantic review, reliable Greek synthesis, provider access without bypass, broader ASR/speaker and whole-machine 7.3 GiB resource qualification. No release approval.
