# Full-module packaging integration follow-up — 2026-12-28

The production change is at 4b39bc0fde902ab36f879ad115164f39821b3eab. The earlier evidence record is preserved; the following supersedes only its narrower local verification scope.

Recovered source artifact 17728649153, nested archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (manifest commit 4fd493d84dce8eeb241f908f851e5e0c1633604e). Reconstructed the entire current distribution/linux_bundle.py, not just five functions. Local Git blob hashes independently matched the published source and two test files:

- distribution/linux_bundle.py: 19218dae00210cd9ed5cdc596ed8cbf492573faa
- tests/test_linux_bundle.py: 2db6a261170f278bd21d204090ceeff63b7beaed
- tests/test_bundle_requirement_preflight.py: 49c14ca737cb6ac89d04a23e0b85ffc8c5e67cef

The initial unfiltered run reached 16 progress dots before the 120-second command timeout, consistent with the earlier reported timeout. No complete pass is claimed for that invocation. Collection identified the next case as inactive-marker; isolated it with verbose subprocess output and a 12-second faulthandler timer. It passed in 5.50 seconds with genuine pip installation, dry-run and pip check. The underlying reason for the earlier long-running command is not established.

Then split the same 43 unique tests into complementary selections (not a weakened suite):

    python -m pytest -vv -s tests/test_linux_bundle.py -k 'requested_extras' -o faulthandler_timeout=18 --durations=10 --tb=short
    5 passed, 16 deselected in 21.73s.

    python -m pytest -vv -s tests/test_linux_bundle.py tests/test_bundle_requirement_preflight.py -k 'not requested_extras' -o faulthandler_timeout=18 --durations=8 --tb=short
    38 passed, 5 deselected in 19.69s.

The split selections cover all 43 tests, 43/43 passing, with the exact complete current packaging module. This includes actual build from a miniature committed Git tree, extract and digest verification, archive corruption/duplicate/traversal/symlink/missing/wrong-target rejection, real offline pip installs, direct and transitive missing extras, present/unrequested/inactive extras, new empty-plan enforcement, actual rollback and prior environment preservation. The legitimate fixture import succeeds. In the deliberate post-admission fault test, real pip prints "Would install outside-probe-1.0", and the new check rejects the pending plan.

The earlier parent regressions, true candidate source and no-remote-contact constraints remain as recorded. This follow-up does not establish a full native dependency bundle installation, application-wide exact-source tests, live media, fresh bilingual inference, browser qualification or whole-machine resource fit. Direct public source archive retrieval also failed in this environment. No new hosted job dispatched. Version and all release gates remain unchanged.
