# Local model HTTP deadline and framing — 14 December 2026

Exact feature parent 39c7cdd235b9e4c29abe8211c421bec5bc3cae11. Version 0.3.0; no provider, generation, model or release-gate changes.

## Rejected prior native experiment

The isolated indexed-final experiment at 107c3b1139cd1837ab4afed9b687912dac2d1192 actually completed its request on the pinned Qwen3 4B / Ollama 0.40.12 runtime in 86.492 seconds, followed by a confirmed unload. It did **not** return valid JSON. The content included an unexpected summary field, an unmatched bracket and a repeated summary_ids field, with only one generated sentence. The server returned HTTP 200 and done_reason=stop. Strict admission correctly rejected it; no generated result was saved or promoted. The malformed response is retained as a negative replay in the new test file. Do not repair this output into a passing summary. Earlier notes already omitted required facts.

[Native trial](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49185074466), job 151306711669, artifact 16705727509. ZIP SHA256 4c53f7417a6e44e0a324ee58f18e5cdf02c31de05d030100e42dac77ccff092a; indexed-final.json SHA256 db344e404b116dcd8e9c463735bc5645b9fc8a44cf39e5fdf321aff1d76e65fc. The request used the expected 1024 generated-token budget, 240-second deadline and native schema; before/after source fingerprints matched. The report's structural_pass is false. No semantic or resource qualification inferred from this run.

## Implemented

The existing local-model HTTP timeout was an idle timeout, not a total response deadline. A server sending a byte before each idle timeout could hold an enhancement worker beyond the specified 240-second limit (or indefinitely). Bounded urllib reads could also accept a complete-looking JSON prefix when the declared Content-Length was larger than the actual body; malformed chunk framing could escape the intended readable error handling.

Use a direct owned HTTP connection, retaining the exact supported loopback URL and endpoints, no proxy, no redirect, no shared pool, existing request JSON, HTTP status handling and 2 MiB response limit. A socket watchdog uses the remaining monotonic deadline after connecting and shuts down only this request's socket. Check expiry before accepting the body. Reject declared oversize or incomplete bodies and normalize HTTP framing exceptions. Cancel/join the watchdog on every path. No new inference attempts; the existing phase cleanup and 240-second/5-second/diagnostic budgets are unchanged. This bounds connected request I/O, not server-side compute after disconnect, OS scheduling, or hostname resolution. No native model performance or whole-machine resource improvement is claimed.

## Local verification

Direct git clone failed DNS resolution. Recovered exact feature source from candidate artifact 16703066477; inner ZIP SHA256 ed470029d24ade87eed739a9a080fecc68144c2aee57f48b245a268ce9ae79b5 matches its commit-bound manifest. Parent enhancements.py Git blob 5d0fbf24c9f15238a6bdec85fc519922fbcc00cf matched the repository.

- Initial 12 real loopback tests at exact parent: 7 passed, 5 failed (three trickling response forms, two truncated framing forms).
- Candidate: all 14 focused tests passed, including original malformed native response replay and readable model error on truncated valid-looking JSON. Three delayed header/body/chunked tests took 0.26–0.27 s each with a 0.25 s deadline including test cleanup.
- Focused transport + enhancement robustness + model lifecycle: 67 passed.
- Broad unique-file selection of test_*summary*, test_greek*, test_translation*, test_ollama*, model lifecycle and enhancement robustness: 1920 passed, 12 subtests passed (116 files, 20.82 seconds). Actual local sockets, production Python and the maintained selected tests, not fresh ASR or Ollama inference.
- Candidate enhancements.py blob 3d139cc705cc718e9ab50be86bd090c6ac6da00d (SHA256 037973a4a9f92e58569da0ac75298c40a3d95120c2c453a3f051827802305f14); new test blob 22828dd9e65541f1062f33701cc79610143406b7 (SHA256 7c129b87ebaf79ed8f978b3e8ffc88da247cd51608cd47c75bd1f57a97c8b817).

Full suite and fresh native model/media execution were not run locally; the environment lacks yt_dlp, PyAV and Faster Whisper. Native platform, actual daemon compatibility, language semantics, provider and whole-machine resource gates remain open. No manual hosted retry. No release gate weakened or closed.
