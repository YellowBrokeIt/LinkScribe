# 25 December 2026 — requested offline extras must be declared

Read docs/V1-RELEASE-GATES.md (including acceptance table and evidence rules) and newest continuation #8060975635. Draft head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; verified latest cumulative parent 112db11a162232549cd792e4a55a4954ad351299. Source archive artifact 17728649153, nested SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (source 4fd493d); recovered exact parent installer blob e64b4e741fc89fa3178dc3580c819692a7b79e37 and existing installation test blob 2db6a261170f278bd21d204090ceeff63b7beaed. Prior build integrity tests recovered exactly (fc49dac671922740a166f460f268b53c489eb40f).

## Actual failure and fix

Two real offline miniature wheel installations unexpectedly succeeded even though the direct or transitive requested extra was not declared by the installed package. Pip's dry-run exited zero with warnings, and pip check reported no broken requirements. For the transitive case the actual stderr included: WARNING: extra-helper 1.0 does not provide the extra 'deep'. This could silently admit incomplete optional dependencies (the actual requirements request yt-dlp[default]).

Preserve resolver output and return-code checks, but reject its explicit undeclared-extra warning and remove only the newly created environment through the existing exception path. No network, package/model changes, new dependencies or relaxed requirements. Active declared root/transitive extras and inactive marker controls still install and import. The warning matcher depends on pip's current English diagnostic wording; other pip versions/localizations remain to be qualified.

## Verification

- Exact parent: both missing-extra cases failed (pytest 2 failed in 8.41 s); actual pip completed installation in both.
- Candidate: five new controls passed in 19.74 s, GNU time 22.12 s elapsed, 130432 KiB maximum RSS; measured test process only, not whole-machine or full application.
- Exact original bundle suite: all 21 cases passed in two selections (16 in 8.69 s and 5 in 18.70 s).
- Final selected suite with the prior copy-integrity tests and new platform-marked tests: 9 passed in 20.29 s. Thus 30 distinct packaging controls passed including actual miniature wheel installation, import, marker handling, existing data/environment preservation, failure cleanup, corruption and checked extraction.
- Candidate installer blob 5ce5525d89c7546c249e2b1b0cc2e94b1f3ce42b; new test blob 4c53c1e68847fc024365cc87e929bcca0e357109.

## Limits

Direct git DNS failed again. Hosted job 159211952554 log retrieval on this run returned HTTP404 BlobNotFound at 09:19 UTC; public GitHub status reports Actions operational. Local faster-whisper, PyAV and transformers unavailable. Full current application tree/inference, packaged full-dependency installation, real browser and semantic/whole-machine gates remain open. No version, acceptance threshold, draft or stable branch change. No blind costly hosted rerun.

Publication preflight rejected the first unattached commit because its module blob differed from the locally tested bytes (replacement-string expansion during transfer). The corrected tree was verified before updating a ref; no existing branch was changed by the rejected attempt.
