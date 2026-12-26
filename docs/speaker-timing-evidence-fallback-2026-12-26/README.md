# Optional speaker timing: retain original bounds when word evidence fails — 26 December 2026

Exact cumulative parent 03fddd7b936baab8705441dbff196e302b441bbe, 46 ahead and zero behind draft feature c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the acceptance gates and latest PR #2 continuation (#8079056309), rechecked both branch heads and the last comment before publication. No existing branch overwritten.

## Reproduced defect and correction

The retained real fixed-text alignment of the full official Tears of Steel recording (November 28, 86 segments) shows that the parent discards invalid private word times yet still sends the altered segment bounds to whole-segment speaker assignment. For example, zero-duration word evidence in "I'm... I'm sorry." moves the start from 407.0 to 398.68 seconds without usable word timing; "Come on!" moves from 372.0–373.0 to 369.68–372.34. This is a risk for assigning a speaker to the wrong part of the recording, not proof the original recognizer bounds are acoustically correct.

The candidate restores the accepted original segment bounds when optional word evidence fails and the optional interval differs. It clears the invalid private word list, counts the fallback in the existing warning/provenance, and applies the existing conflict resolution to neighbors. Valid changed bounds, unchanged intervals without word evidence, ordinary recognition and the speaker backend are not changed. All source words and order retained. In the actual retained full-recording replay six invalid intervals revert; one neighbor with previously valid word evidence must also revert to avoid overlap. Total fallback segments 2 → 9; word-timed segments 78 → 77. The loss of one optional word-timed segment is explicit, rather than silently misrepresenting support. Four historical short Greek/English recordings and the actual retained eight-segment two-reader speaker timing projection are identical, including the latter's warnings/provenance. No new acoustic accuracy claim.

## Verification

Recovered the verified candidate source artifact 17728649153 for 4fd493d84dce8eeb241f908f851e5e0c1633604e: outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4, inner source ZIP SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (manifest match). Exact parent asr_timing.py blob 95e4c2cb1679b4b3b8eab58517a8d00871d10a54, tests/test_asr_speaker_timing.py 6cc6aa00823a642199a69864e6284c88caf89e21, tests/test_timing_conflict_frontier.py 80fcc7e4c722c1d4a2cf51c3d977f4b5634077c3. The app and other dependencies/tests are from the archive, not claimed cumulative.

Retained diagnostic input-cases.json SHA256 5219ccd8ca12714e563e34fde2c66e9c2685aa621ba0f0e0c980817775801690; original-stage results/report.json SHA256 2633406921d09adc2db49c0d8c2823ce69c47ba5459ceede6d9e683ea9711a28; old reviewed projection report SHA256 4d281171afc29b8e9ee32b87598e7147d55ca047bc879aac84522c6711d56c6c. Actual hosted speaker app report SHA256 aebd6acac5cb2ce461d985443a7d3a3bc1f958f632fe4b782e46372b1fdb5299. Historical files not modified.

Focused parent 5 passed / 6 failed, candidate 11/11. Broader candidate 15 passed (25 deliberately deselected because no native runtime), plus 36 passed timing conflict/speaker window/cluster controls. Reproduce:

    python -m pytest -q tests/test_asr_speaker_timing.py -k 'production_projection_matches_all_five or changed_optional_interval or unchanged_invalid_interval or retained_actual_two_reader or conflict_fallback or restoring_a_conflict or terminal_row or many_bad_word_intervals'
    python -m pytest -q tests/test_timing_conflict_frontier.py tests/test_speaker_turn_coverage.py tests/test_speaker_cluster_admission.py

Tested blobs: asr_timing.py d02748219aeb6ef8490a454447037f56b9d1dee9; tests/test_asr_speaker_timing.py b6373e45ad0c6aa5a86bc8605bd430c5f35ddd2e. The historical projection test now explicitly expects seven changed indices in the 86-segment case, and exact parity elsewhere; no old reference or acceptance thresholds edited.

## Native execution blocker investigated

Git and pip still fail DNS; faster-whisper, CTranslate2, PyAV, yt-dlp and ONNX Runtime absent. Current cumulative qualification job 160112353523 (run 51791080374) failed in seven seconds with an empty steps array; log download returned BlobNotFound/HTTP404 on December 26 at 00:21 UTC. The connector rejected the check-run and annotation endpoints, so the exact pre-execution cause cannot be established. A runner/account/budget restriction is possible, not confirmed. No new hosted rerun, no spending changes.

Actual December 23 live provider artifact 17623077062 (SHA256 d7ec6c2874687d438be40b2a2a3c348b80c2478ee039ede7c88fe1dfcc3ca947) still reports world_changed outside its frozen 510–529s anchor (509.18–520.18s); this optional speaker timing correction does not change ordinary ASR or regrade that failure. Fresh native transcription, broader acoustic and generated-language quality, provider access, packaged installation and full cumulative resource qualification remain open. No version or release gate changed.
