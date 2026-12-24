# Greek summary: pending item outside the confirmed group (24 December 2026)

Parent: 4fd493d84dce8eeb241f908f851e5e0c1633604e; draft PR #2. Exact parent release gates and continuation #8017382844 read. All four push workflows succeeded, including real speech upload, fresh installation, browser and independent language jobs. Native language artifacts inspected, not inferred from job status.

- Source artifact 17728649153 outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4; inner ZIP SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (manifest match).
- Summary artifact 17729412872 SHA256 e4cf50ef6e845aa9adb947c42e3275bb1e3ec3e69929214976ea9df277a5a734; evaluation JSON SHA256 0bf4c642175baa2ddb9b1d02c6d7c0ea70b50777c210fa1566bf47ef93b2da41. Long Greek artifact 17730449606 SHA256 4128b17f29457aae3c1183f1481046ed98c61a4aa8166658930f6a195aaf208a. All six development summaries structurally passed. Long Greek took 1536.616 s; concurrent process peak RSS 4443553792 bytes / PSS 4416703488 bytes, 6144 MiB process limit passed, no observed OOM delta. Host 16758362112 bytes; OS/browser/other processes excluded, not 7.3 GiB whole-machine qualification.
- Translation artifact 17729128077 SHA256 7d935a0e55b1bde9c132543a016ed4522c843780c0378a1becf6e6b7eb9e33b7; 10 automatic passes, two reviews, no errors. Actual development outputs still use Nick for Νίκος and Βιτκοιν for Bitcoin; long outputs contain grammar and semantic errors. No frozen fresh evaluation used.

## Actual defect and correction

Development case summary-el-quotation-and-correction: source explicitly states two meetings confirmed and a third pending. Native direct output says "Επιβεβαιωμένες είναι δύο συναντήσεις, μία από τις οποίες περιμένει απάντηση από εισηγητή" (one of the two confirmed meetings is pending), in conflict with source and its own closing sentence.

The indexed direct projection substitutes "μία τρίτη" only when one complete unquoted source declaration explicitly names that ordinal, another later unquoted turn corroborates adding the same ordinal after the same respondent's answer, counts/nouns/roles match, and no competing matching declarations or explicit subsequent conflicting status is detected. No inference call added. No generic coreference or semantic classifier claimed; other phrasings and ambiguous cases are left unchanged. Both summary and selected points are projected from the same corrected sentence. Existing chapter, schema, admission and resource caps remain unchanged.

## Local verification

Exact recovered parent enhancements.py blob b278f3d6a18e695146a41175fe6d188c4caf18b4. Parent end-to-end regression fails (one test). Candidate 29 focused controls pass; broader Greek, English and generic summary tests: 612 passed plus 12 subtests in 6.41 seconds. Exact recorded direct and unload requests/timeout replayed 2/2 with original captured responses (model qwen3:4b, four threads); initial replay lacked recorded thread setting and was corrected before counting. Only the relative clause in saved summary and its indexed key point changes; chapter, remaining statements, and source unchanged. Local tested blobs: enhancements.py 53962553f03ca81c849926b369ac1e8c8ab28813; tests/test_greek_summary_pending_membership.py 34b3a00bfbad593ca41b4ae0ffb25d7bbe677e56.

Fresh candidate native inference and complete application verification not run here. The other Greek summary inaccuracies (including tense/room context), translation fidelity, broader speech/speakers, provider access, packaged installation and whole-machine resource gates remain open. No model/default/acceptance criterion changed; no release approval.

[Exact parent native QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/51490212736)
