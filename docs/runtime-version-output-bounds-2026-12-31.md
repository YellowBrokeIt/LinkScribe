# Bounded runtime version output — 31 December 2026

Parent a915debfd9c167a9c5b84a1fe8b43ea7de388813; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Checked current PR, review branch and latest continuation, read acceptance gates. Exact runtime_check.py parent recovered from historical archive plus Deno patch, Git blob 5914ae043a32949de4b733d9f4e9f3e6dbc588ee verified.

Real subprocess fixtures reproduced admission of a valid-looking first line followed by 32 MiB of unrelated stdout, and oversized Deno preempting valid Node fallback. Bound total capture to 64 KiB plus one byte for overflow detection; retain four-second deadline, nonzero rejection, exact runtime version/security policy and canonical version parsing. Reap direct child; do not wait indefinitely for a descendant retaining the pipe. A detached descendant may keep the daemon reader alive until it closes stdout; no arbitrary descendant is killed. Native Windows behavior not tested.

Final fixture parent 2 passed / 3 failed in 5.82s. Initial candidate 48/49 due to slow Python fixture startup; diagnostic direct probe succeeded. Changed fixture to use Python -S and POSIX shell for normal Node. Final candidate combined 49 passed in 4.89s, measured elapsed 11.89s, peak RSS 129960 KiB. Large-output tests require traced peak below 2 MiB. Production blob 7f8e42a441436af7c92f2915154b4633274799ef; new test e1958b7443ac0d7c05c93d5e27ae27446d3a4c4a. Four existing suites from historical archive; their exact current identity must be checked separately. No full current-tree or native inference qualification.

Fresh direct git access failed DNS; PyAV pip install reported no matching distribution. No provider access bypass; no new hosted run, no release gate weakened or closed, version remains 0.3.0.
