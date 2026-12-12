# Absolute loopback health deadline — 9 December 2026

Exact parent: 8f3dac6d78f8348236de4dc263e3a70725531aca, draft PR #2. Version stays 0.3.0.

The health probe's socket timeout was an inactivity timeout, not a whole-response deadline. A service sending small header/body fragments before each idle timeout could hold the startup lock indefinitely or be accepted after the configured deadline. The production launcher now uses a monotonic deadline including the connection attempt, and an owned-connection-only watchdog interrupts reads at that deadline. It cancels and joins the watchdog on every normal/error exit. No unrelated process is terminated; the existing identity checks, loopback-only connection, refused-port semantics and response size limit are unchanged.

## Verification

Linux Python 3.13.5, uvicorn 0.48.0. Parent launcher blob b384518534c63150e379505934279a6cb777ddad; tested candidate 8045b650b29ef8d30709a5129dac969eaf48c106 and regression blob 08dcdc79cce9a66bc47e9bcf2053823d164c2ef8. Seven real loopback socket controls: parent 3/7, candidate 7/7 in 0.95s. Slow status/headers, persistent HTTP/1.1 body, closing HTTP/1.0 body, fast fragmented valid health, refusal, and lock release/no spawn covered. Combined with unchanged exact prior concurrency blob bd6dcb6dff495246039a8ae495bd5d42a4fd77d4: 11/11 in 5.06s, including independent launcher processes and real minimal uvicorn child. Compilation passed.

With a 0.20s configured timeout, three repeated slow-body parent probes accepted the response after 1.118, 1.048 and 1.049s; candidate rejected after 0.202, 0.201 and 0.201s. Thirty consecutive valid probes left the same one active Python thread before and after the loop. These are local launcher measurements, not whole-machine inference/resource qualification. Native Windows/macOS watchdog behavior, actual app, browser and package installation are not verified.

## Infrastructure and remaining gates

Exact-parent PR platform run 48361730852 and push runs 48361711247 (platform), 48361711277 (browser), 48361711385 (archive), 48361711314 (independent QA) all failed. PR Ubuntu job 148509801645 had null steps; actual log retrieval returned HTTP 404 BlobNotFound. Windows and macOS steps also null. Direct Git DNS failed; faster_whisper, av and yt_dlp absent locally. No redundant manual hosted retry. No release criteria weakened or closed.
