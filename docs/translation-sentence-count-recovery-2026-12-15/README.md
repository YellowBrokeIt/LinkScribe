# Sentence-bound count recovery — 15 December 2026

Parent 47f9d6e43b56b2e42bac716b6adcf20e2160bd1e, draft PR #2. Version 0.3.0. All four parent push workflows completed before this change. [Independent QA 49470678544](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49470678544): fresh Linux, Python 3.11/3.13 API, real upload and five short/English summary cases passed. Platform, browser and candidate archive workflows passed separately. Actual translation 9 automatic passes, 2 reviews, 1 error; long English-to-Greek archive first reply repeated 17, then existing recovery removed that surplus but turned recordings into printed copies. The guard correctly rejected it. Artifact 16847801946 SHA256 fa931fc02648d1f3a0f6e7db665bcc119a53fc3ac6c5aa1d4aa6e7c818936d28. No semantic approval.

Actual long Greek summary timed out in final compact synthesis, after 709 generated tokens recorded in the daemon log. Evaluator elapsed 1201.767 seconds, wrapper 1205.166 seconds. Peak process RSS 4582.56 MiB, PSS 4557.30 MiB, 4384 samples, zero sampled swap; cgroup scope acquisition still incomplete (4379/4384, FileNotFoundError), no event-delta or modest-host fit conclusion. Artifact 16849346142 SHA256 da70bd497db3bb774ea7ccf4520204c6952d5f048b157e9bdb3fa77d8e2f94f8. No summary change in this checkpoint.

## Implementation and local verification

For the existing single-surplus-number recovery of a safely splittable dense English media-recording paragraph (not mixed print, references, or ambiguous sentence boundaries), put the complete consecutive sentences in one request and require separate full-stop-terminated responses. Preserve contextual guidance, add positive recording terminology without the observed wrong print noun, and apply existing validation to every sentence and the reconstructed paragraph. Rejoin using the original separators. Other cases retain the former recovery. The one shared retry, source-byte bound, model, decoder, timeout and public output schema are unchanged. No source or gate changed.

The actual first reply is unchanged in the regression; the actual second reply is also retained and split only for the negative framed test. Successful replies are synthetic references, not native candidate inference. The new moved-count control preserves the aggregate count while swapping sentence quantities and is rejected. 14 focused tests and 1258 combined translation tests passed locally; changed files compile. Exact archive 16847640698 recovered after direct Git DNS failure; manifest bound to parent and inner ZIP SHA256 dbb81d247a0a2a43196dbecee242fe1149ae0303edda68045c754bb427a2a613. Parent code/test hashes match GitHub.

Tested blobs:
- enhancements.py 7cf17562001a7302f4cdebdba873908256df9fc9
- tests/test_translation_surplus_number_recovery.py b249ae9b059310186eae88a04ec2359a2ed8b510

Remaining: fresh native verification, semantic review, long Greek synthesis, cgroup completeness and whole-machine fit, broader provider and speech/speaker quality, packaged installation. No gate closed. No redundant manual hosted dispatch.
