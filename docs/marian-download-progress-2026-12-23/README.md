# Marian model-download progress and resource boundary — 2026-12-23

## Continuation and scope

Re-read the integrated v1 release gates and continuation #7996061117. Draft PR #2 started at cd65361d26b8ea4b5a8b739053cb3de2178cbf94; stable master 71812b370eeb49774a465331290442a817eeb49a. This correction is independently based on that integrated head, not on the unapproved context experiment or its packaging delta. Exact candidate source recovered from hosted artifact 17647655103; outer SHA-256 29df6c9eff583e518d2ed59d7e29f129edfa8ab28e98152057cf9fcfd7a5bec5, inner source ZIP SHA-256 67a99f1210468e9957eb45885fea36f36f4b059fb9a1cc27077fc959463d54f6 matches its manifest; local parent Marian Git blob c3aae5f48bce69b88bfd598ccc85849654e85420 matches the connector. Direct Git network checkout unavailable.

## Reproduced defect and correction

A real loopback server delivered a 20-byte body one byte at a time, with content-length, chunked, and connection-close framing. The previous response.read(4 MiB) waited for the full body despite the elapsed-time budget having already expired; the previous loop also did not check elapsed time at EOF. A separate controlled oversized body read consumed 10,000 bytes for a 20-byte declared model before rejecting it. All five new controls failed against the exact parent. The existing 600-second budget is retained; the new implementation checks elapsed time before and after each available-body read (including EOF), uses HTTPResponse.read1(), and asks for at most one byte beyond the remaining pinned archive size. Existing archive hash, expected byte length, upstream identities, socket timeout, model conversion, and provider access policy are unchanged.

The accelerated-clock tests use real HTTP framing and a controlled local server; 600 virtual seconds corresponds to about 0.25 real seconds. They do not prove a hard wall-clock deadline while resolving DNS, receiving headers or chunk metadata, or waiting inside a single blocked read. The one-byte excess bound refers to bytes returned to the application, not bytes buffered by the network or server. No partial data are accepted as a verified model.

## Verification

- Exact parent: new regression suite 0/5; candidate: 5/5.
- Focused download, HTTP transport and translation: 44 passed (repeated after publication).
- Combined maintained Marian tests: 170 passed in 24.22 s. No CTranslate2 inference claim.
- Published production blob 70c3dc1cbdd1da4fbf57f6f7d0aa356b13d94b53 and test blob cb443b94be9c24c4ce16e7f9f3386ff30bc7f0b2 exactly match local tested bytes. Code checkpoint 2ba1099a8732bcb93d6f093e9e6c53f4d590fd09, regression checkpoint d02c3f71013a9293c478b83cdf02e61cbe0f3090.
- Real 64 MiB (67,108,864 bytes) owned loopback transfers in fresh downloader subprocesses, both content-length and chunked framing, independently rehashed from disk after completion. All four outputs exactly matched SHA-256 281e519df3077b557c6b03f5da83c4e8d397219259615dd7c3308f89cae8f2a6.

| Source | Framing | Elapsed seconds | Peak downloader process RSS (KiB) |
| --- | --- | ---: | ---: |
| Parent | Content-Length | 0.2862 | 106904 |
| Candidate | Content-Length | 0.6459 | 105684 |
| Parent | Chunked | 0.3783 | 109692 |
| Candidate | Chunked | 0.6162 | 98556 |

The reproducible Linux-only measurement harness is [measure_download.py](measure_download.py), Git blob e59fc386a8da714d0fe0263acd46f2e6fc5c5b83. Run with the parent and candidate module paths as its two arguments. Measurements are single runs; the changed loop was slower on fast loopback, not a speed improvement. RSS includes the downloader process/runtime but not the HTTP server, browser, native translation engine, or the whole machine. The payload is synthetic archive bytes, not real Marian weights. Do not equate transport correctness with model installation, semantic approval or whole-machine resource qualification.

## Integration decision

Publish on the new isolated review/marian-download-progress-20261223-cd65361 branch, verify expected branch heads before each sequential content write and preserve the feature/stable refs. This does not trigger a redundant full hosted language suite for a locally reproducible transfer defect. Integrate with the next verified compatible checkpoint after checking the latest feature head. No release criteria weakened or closed; version remains 0.3.0. Actual provider access, broader acoustic/speaker quality, English/Greek semantic qualification and complete whole-machine resource evidence remain open. No user-side tests required.
