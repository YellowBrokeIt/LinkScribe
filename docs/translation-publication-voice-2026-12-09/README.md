# Publication voice and completed hosted evaluation — 9 December 2026

Exact feature parent 6b8f6b846d058779dcf61ed46e55251744f813cd. The previous checkpoint's staged launcher fixture correction cf15c528285391dba38cb788f7fc1dff2c0961bf is the immediate parent of this change. It is not a production launcher change. The Windows matrix subsequently failed the same refusal fixture as macOS (3765 passed, 55 skipped, 56 subtests); the native platform retest is still required.

## Actual independent QA

[Run 48397445180](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48397445180) completed. The translation job passed execution (12/12 cases, 10 automatic passes, 2 review flags, no errors), but semantic approval is not warranted. The summary job failed: five of six structural cases passed; long Greek archive produced no summary, preserving the transcript and a visible warning that notes could not fit the bounded synthesis request. Its artifact records stalled reductions, including repeated count-note outputs; some reduced notes omit source propositions. No summary acceptance threshold was changed.

Downloaded and independently inspected both exact-parent artifacts, with ZIP digests matching GitHub:
- Translation 16334431284: 644396463d6d924a6ea4b50361fc2020acead1678f28052a222a269e2015d558
- Summary 16335111361: e43f57d6caf74de46835e90480490181106224b7497bbabf1fca9b36cb16c930

The English-to-Greek **development** case dev-en-el-conditional-publication received an automatic pass although the output read “Anna θα δημοσιαστεί το βίντεο μόνο αν Γιάννης εγκρίνει το κείμενο.” It confused an active publisher with a passive publication verb while retaining an explicit object. The long translations also contain meaning/fluency defects; for example, the Greek-to-English final approval passage uses “it” for the person expected to answer. Neither automatic pass count nor this regression constitutes corpus semantic approval.

## Correction and verification

For a directly named English publisher with an explicit future publishing action and a supported publication object, add request-local terminology guidance. Reject only a narrow matching actor + passive verb + matching object conflict in the final English-to-Greek translation; allow active paraphrases and legitimate passive/by-agent paraphrases. No response is silently rewritten. No extra inference, schema, model, input/output budget or acceptance-threshold change. The guard deliberately does not cover all passive, naming, pronoun, or approval-condition errors.

Actual recorded development case transport replay (Ollama transport replaced by captured JSON, no new model inference): parent matched both inference and unload requests and admitted the bad response. Candidate matched both requests except for the new system hint on the first; it rejected the recorded reply. A synthetic correction of the first translated entry was accepted, with source unchanged. The second entry's spelling defect was not corrected or certified. Initial replay setup omitted the captured four-thread setting; corrected replay matched the actual runtime options. No production networking or model access restriction was bypassed.

Local full production-module tests: 12 focused controls and 932 selected translation regressions passed (the latter includes the 12). Tested source blob 356c3e313c2e504e6d0f44dbfcb11493e051c92f; test blob 3034e5e6f7f8f5c4e72275f5ddac32640fc70f26. Local source recovered from exact-parent candidate ZIP, SHA-256 f484fa6ef4f0aecbe0e2cd8056653f1c92bc95907c0256fb89dfea5db395bbb3. The full hosted suite and actual new inference are still required. Source availability and broader acoustic, speaker and resource gates remain open.

No v1.0 gate closed. No version change. No manual duplicate hosted model run; use normal candidate workflows.
