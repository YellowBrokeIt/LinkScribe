# Separated Greek turn: bounded source selection (2026-12-11)

Parent: 5b6a61f3c0fb1fd920b00b32f019ec2596ed5ac9. Draft PR #2. Version stays 0.3.0.

## Actual failure

Independent QA run 48688494886, long Greek shard artifact 16477953650. The isolated case summary-long-el-photo-archive finished naturally in 1351.876 seconds, structural false. It did not hit the former shared job deadline. Final inference event 30 (21 inference and 11 control events total) was a separated unquoted neighboring turn reduction. The model repeated a phrase until the 384-token generation limit (done_reason length, 107.818 seconds); the returned JSON was incomplete. No evidence of OOM. The original transcript and original exports remained verified; summary was null with a warning. Actual failure response is retained in tests/fixtures/summary_separated_turn_failure_5b6a61f.json.

Artifact ZIP SHA256: c828baf14be9bc9367347c8a5cee220c7d399a70cd12668a332cb5e8f404aa15
Evaluation JSON SHA256: 2b85cc1d192692aa0314b6c7d5b54ab901c06faee57d715c73ce2d74ae214b2d
Source artifact 16475002654 outer ZIP SHA256: 0bd69432243bd497644787f01c45d2bfe56a224ac75e919061572f6d8ba094a5
Inner source ZIP SHA256: 1df7f4057bb2d9cfb2dcfd55df6f7e39010d39b38931b0b1b2b5112e2c59f92d

Parent platform, browser, installation, API, real upload/ASR/SQLite/export checks passed. Translation 10 automatic passes and 2 review cases, not semantic approval.

## Candidate

Only in the separated unquoted Greek turn compact reduction, use a finite enum of exact contiguous complete source sentences, retaining speaker and every digit-bearing sentence in each option. Options contain one or two sentences, at most 199 characters, strictly shrink UTF-8 bytes, with at most 24 options and 3200 serialized bytes. No eligible choices means use the existing path. The whole original turn is still provided, 384-token request limit retained, no extra inference call. Independently validate the response and reconstruct source choices, schema and context in the evaluator. Original protection, synthesis, transport, release and quality gates remain in force.

## Local verification

Exact parent source archive and manifest checked. First 30 captured request payloads/timeouts replayed exactly; they also matched the maintained previous capture. The actual failed response was rejected. With a synthetic valid enum selection and synthetic final response, the synthesis request was 3182 UTF-8 bytes, the 11 source chapter starts and protected repudiated quote survived, and independent source/request accounting passed. Wrong speaker, invention, truncated choice, extra fields, incorrect schema, wrong context and actual length failure are rejected.

46 focused tests passed. 1668 selected language tests passed:
    PYTHONPATH=.:tests python -m pytest -q tests/test_greek*py tests/test*summary*py tests/test*translation*py --ignore=tests/test_translation_api.py
compileall passed for changed Python files.

Tested blob identities:
- enhancements.py e945f25091a7569d72580c174c53b008a8bd08fa
- tests/evaluate_summary_quality.py d3998930017b4d852445868bffa8cb9f2d9204fe
- tests/test_greek_quote_stall_split.py 3d3842448dbcd547d283bc5e9a0f0716f480d173
- tests/fixtures/summary_separated_turn_failure_5b6a61f.json 41405aaeb15ae8f3ea124d64e38ba5e41f163ba7

## Limitations and next work

Native candidate inference was not executed locally; direct GitHub DNS and native Ollama/application dependencies unavailable. This is a scoped intermediate extractive reduction, not a general semantic summary fix. A complete source sentence can be omitted from the intermediate selection (including a long nonnumeric sentence in this case). Full source transcript is unchanged. Actual candidate model output and semantic coverage still require review; no gate is closed or weakened. Use the normal exact-head hosted QA rather than duplicate costly runs. Continue provider, speaker and whole-machine resource validation.
