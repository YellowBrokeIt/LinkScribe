# Compact Greek reduction sentence endings — 2026-12-04

Exact parent cfe566aa299344401ac7eeec6a86cb6bba3d2345, draft PR #2. Parent platform, browser and candidate archive workflows 47343286939, 47343287075 and 47343287205 passed. Independent QA 47343286873 passed Python 3.11/3.13 API tests, fresh Linux installation and real PyAV/Whisper/SQLite/upload exports; both language jobs failed. Actual summary job 145077097622 completed all six cases: short English 2/2 and **long English passed structurally in 229.392 s** after the previous schema change. Both short Greek timed out at 240 s; long Greek failed after 825.006 s. None of these structural passes is semantic approval.

Source archive recovered from artifact 15846776625; outer ZIP SHA256 324cb6116bfc6a6ffe4a8affbfe558038be22343378f32b9de7ef8b8c0e77089; inner source ZIP SHA256 1d33de58936fac01826705e4cb8f8057bbda6cf130bbcde7073a63626c29afe1 matches manifest and exact parent. Summary artifact 15849110809 SHA256 a8dcd9b222be912036a8b8d4bbde9d8004d2d38eb865f88d02fca4baa040603e matches hosted job upload log; extracted JSON SHA256 e74b22580075cd4e9ebdb68799c1bcee091d1db0e2a7d83eb2fb91d963d55d0a.

The real Greek first compact reduction stopped normally with a 220-character note ending mid-word ("ασφαλή χρο"). The prior guard correctly rejected it. The candidate adds the sentence-ending regex to the generated compact reduction schema only; exact-source enum selections, quote-bearing maps, input, 220-character cap, 384-token generation budget, model, deadlines, retry budget and final summary schema remain unchanged. Production rejects under-cap unfinished or multiline reduction notes as well. Independent phase accounting checks the new pattern. A synthetic marker test now returns a complete sentence-ending string; marker coverage assertion remains unchanged.

Eight focused controls: parent 3 passed/5 failed, candidate 8 passed. Combined local summary/translation suite 829 passed (3.34 s). Exact artifact transport replay: parent all 20 requests and original replies; candidate 19 exact, final reduction identical except new pattern; all 20 original replies replayed, source unchanged, old bad reply rejected with no extra inference. Successful end-to-end synthetic recovery preserves 11 chapter starts and independent synthesis accounting, not real inference. No full-suite or fresh native model claim.

Tested blob hashes:
- enhancements.py 2c6bfd6e5954101cc19845fe3e2961e1f1f88441
- tests/evaluate_summary_quality.py 9089a0a5ca2f13578746355517ca43a96faadcb8
- tests/test_greek_summary_length_recovery.py 8aed8e921b1bbaf9a92072c8220a3034a43bb225
- tests/test_greek_summary_reduction_ending.py afd8c8824ab58b9b5e68c7d477385d105199ca2e

Chosen experiment: use the structurally successful English schema approach for the failing compact Greek reducer, not another unconstrained prompt or extra call. It may reject legitimate multiline or closing-quote endings; it cannot guarantee a factual or semantically complete sentence, and actual Greek runtime grammar and effectiveness are unverified. Short Greek timeouts, translation accuracy, source access, wider acoustic and resource fit remain open. No release criteria weakened or closed; version 0.3.0. No manual duplicate hosted dispatch.
