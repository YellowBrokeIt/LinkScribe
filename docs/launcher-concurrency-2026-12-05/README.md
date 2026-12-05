# Desktop launcher concurrency — 5 December 2026

Parent: 0f2b7fe49b469f2ede3781a7b80112203508efd4. Reconstructed desktop_launcher.py locally; its Git blob matched the parent exactly (da4eb8c74ca920645d34624fb680ccd4057285f7).

Two independent launcher processes, using a delayed first refused probe to expose the race, launched two actual Uvicorn processes against one port. The parent test failed (1 failed, 3 deselected, 2.44 s). One launcher raised LauncherError: LinkScribe exited with code 1; see server.log. Actual server log excerpt:

    INFO:     Started server process [463]
    INFO:     Started server process [464]
    ERROR:    [Errno 98] error while attempting to bind on address ('127.0.0.1', 60143): address already in use

The candidate serializes the first probe and startup under an OS-owned per-installation advisory lock. The lock handle is non-inherited, released on close or process exit; the file is deliberately retained. A second launcher waits and reuses the first verified server rather than spawning another. Unrelated service identity checks and owned-child cleanup are unchanged. The lock wait is bounded (startup timeout plus 10 seconds). Requires a writable installation root. Cooperating launchers only; manually started servers and old launcher versions do not take this lock.

Local Linux verification: Python pytest ran 4/4 new tests in 3.13 seconds. Two independent processes and a real Uvicorn 0.48.0 minimal ASGI fixture started exactly one child; both launcher commands succeeded and verified the same server. Other tests cover bounded contention, exception release and forced process exit. Exact candidate launcher blob d557a0055692e85f343ce44ad2746062e7134379; exact test blob bd6dcb6dff495246039a8ae495bd5d42a4fd77d4. This is not a full app startup or Windows test; full local repository cloning was unavailable (DNS failure). The Windows msvcrt branch remains to be verified on Windows. No standalone packaging or resource gate closed.

Exact parent hosted run 47547974392: both Python API suites, fresh Linux installation and real upload passed; translation completed 12/12 with 8 automatic passes and 4 reviews, semantic quality unreviewed. Actual summary logs (job 145761227317) show four structural passes and two failures (Greek direct 240.196 s; long Greek 1235.555 s); the job was cancelled at its deadline. Logs show both reports' artifact IDs 15944996861 and 15945423615; artifacts not inspected in this increment. Separate platform, browser and archive workflows passed. No redundant hosted jobs dispatched. Keep this isolated review branch pending integration; do not promote language models or change gates.
