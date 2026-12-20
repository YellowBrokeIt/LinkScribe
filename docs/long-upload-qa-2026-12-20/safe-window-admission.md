# Physical-window native result and conservative admission candidate

21 December 2026 (Athens). Feature head 45b70c456f2fa63f7c1ff0bb97652eae673a4490. Experimental parent d4f9a4499ca33a72b130f5f484fecfcc75bb24c3.

[Native run 50688066726](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50688066726) passed 43 preliminary tests and both actual native workers. Downloaded [artifact 17390638388](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50688066726/artifacts/17390638388), ZIP SHA-256 8b673b9d3352c9db345efcfa9b40f1b1e1fd6779a575ec81463bcbd1d6f3e60b. Independently checked matching historical input source/decoded identity, equal decoder options in every window, exact sample coverage across 14 windows, bounded ordered saved intervals and independently computed edit distance of both full outputs. The identical 170.5795625-second synthetic English prefix and 315-word reference produced:

| Measurement | Baseline | Physical windows |
| --- | ---: | ---: |
| Word errors | 3 | 0 |
| Deleted words | 0 | 0 |
| Recognition elapsed seconds | 74.354965038 | 28.781089776 |
| Compression fallback messages | 28 | 0 |
| Worker peak RSS bytes | 1706885120 | 787062784 |

61.292% faster elapsed and 53.889% lower worker RSS. Actual paired native development screen passed. Both worker scopes used the specified CPU/memory/swap limits. Not a complete-machine measurement or evidence of two-hour end-to-end inference. Synthetic clean speech, not independent natural English/Greek, noisy speech, speakers or overall semantic validation. No production promotion.

The previous experimental planner forced a cut after 30 seconds if digital silence was unavailable. That may split live speech. New standalone asr_safe_windows.py instead admits explicit en/el ordinary recognition only if exact-zero pauses of >=600 ms permit complete contiguous spans with no forced speech cut. It returns None to signal the original full-array path for noise, sustained speech without suitable pauses, short inputs, automatic/other languages, speaker timing, timestamp retries, nonfinite or unsupported inputs. This is intentionally conservative: some otherwise feasible layouts may fall back. The candidate does not change model, decoder, app.py, defaults, packaging or public acceptance thresholds. It is not yet wired to actual recognition; no native inference was performed using this new planner.

18 focused local tests passed using the exact new module (NumPy arrays), including full sample coverage, no source modification, cross-block silence, tiny nonzero values, partial frames, unsupported routes and invalid samples. Local Git blob fingerprints: eff14da0ff76509bfb3ac29e89e67dc736477ae6 (module), 6db9930b52541066fc52cb104bcc48287a279447 (tests); readback from GitHub matched. On a synthetic two-hour float32 array with one-second digital gaps every 20 seconds, planner alone returned 360 spans in 0.231 seconds; process high-water RSS including input allocation was 559087616 bytes. No native model or app process was included. This is a geometry/cost control, not a release resource pass.

Next qualification: wire the candidate in an isolated native adapter, verify exact previous prefix geometry against real reconstructed PCM, and screen on distinct permitted natural English/Greek recordings including noise/fallback, full original clock, original text/timing/speaker workflows and long recording end-to-end budget. Keep original recognizer for unsupported paths; do not activate by default before quality evidence. No redundant repeat of the already successful native prefix run was dispatched. All release gates remain unchanged, version 0.3.0.
