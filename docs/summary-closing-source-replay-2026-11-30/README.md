# Verbatim closing source in bounded synthesis — 30 November 2026

## Verified baseline and retained output

Development head at inspection: `1d4e9b5f84532244443026000f5bab53ac0f62ee`. Its independent workflow [46461630742](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46461630742) completed both API matrices, fresh Linux installation and real audio upload successfully; the actual Ollama job failed. Cross-platform [46461630924](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46461630924) and PR [46461646408](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46461646408) completed successfully. The prior Greek generation-length recovery candidate `91be289fbf50c8cf603dcd87940ac0c7fe6a442a` is one commit ahead with no divergence; it is the parent of this correction. Its prior 128 selected tests are documented separately; its actual model result remains unverified.

Downloaded real model artifact [15399073518](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46461630742/artifacts/15399073518); ZIP SHA-256 `9de26e64471295a69e39ef63f578b608839d51bb25f5f8dc5f1c35589c09a627` matches the previous workflow evidence. The long English case has four map requests and one synthesis. The final source excerpt says "These actions remained future tasks." and "The organisers had planned an event; they had not yet held it." Its final generated note omits those qualifications; the final summary says Nadia organized the event and the volunteers were briefed. Correct final venue/date/capacity therefore did not establish faithful event status. The Greek long case still fails at the intermediate output limit; prior recovery code is retained.

## Production correction

If the complete last source group fits alongside all already-bounded final notes, append it verbatim, with the original timestamp and speaker annotations, after an explicit source marker. The final system instruction distinguishes the repeated evidence from an additional event and prioritizes its exact statements when a generated note conflicts. No note is removed, no raw source is truncated, no extra inference or reduction is added, and the existing 3,200-byte input cap, 384/2,048 output-token caps, model and timeout remain unchanged. The direct and no-room paths retain their original request contract. This is a source-grounding change, not a guarantee of correct generated text.

The evaluator now verifies each original speaker annotation, reconstructs chronological note grouping from actual observed map/reduce responses, checks exact reduction requests, and checks final synthesis input including the conditional full closing excerpt. The prior bounded Greek retry is still accounted for using the exact documented retry rules. This strengthens the structural evidence gate; it does not approve meaning.

## Actual retained-response replay

| Measurement | Observed |
| --- | --- |
| Prior synthesis UTF-8 bytes | 1,687 |
| Candidate synthesis UTF-8 bytes | 3,055 |
| Original input SHA-256 | be95efc85683a732b038e9953472c9d35ebeeda337250d919951b1c17638a04c |
| Candidate input SHA-256 | 7e316fa47cf3fbcf3c7167bbacfbf6a1fee328cb5c350e69381cae05bb32f86c |
| Inference requests | 5 before and after |
| All map messages match retained actual requests | Yes |
| All original note text and source segments preserved | Yes |
| Exact event-not-held and future-task statements restored to synthesis input | Yes |
| Independent checker rejects omitted replay and accepts exact candidate input | Yes |

This offline replay used retained model responses to exercise the actual production request builder; it did **not** run the model again and does not establish improved output.

## Local verification and limitations

Reconstructed the production and evaluator files on the manifest-verified `8b7ea93` source archive (outer artifact 15380548406 SHA-256 `816d586c4008425dd9a766e0ffb9a9851e49edd47caa6041eee3c0d4c8c77531`, inner SHA-256 `7814d8d863c22c24d12a1cec5838541c6ee0a1a732c9fcf3be24e0be391bb3bb`). Before the new edits, the production and evaluator blobs matched `91be289` exactly (`63fdfbc8ae3c3662b079972cebd642fc02f50a26` and `1f3e11eb0bab681070d049f80d88c7832c124208`); the updated boundary test matched `2c4c26f59074ff7933a97900ff3ed3d6d99c3672`. The initial local assertion expected notes only and was updated to check every reduced note plus the exact closing source. A local unary-plus error in the first prompt refactor was reproduced and corrected before the final test run.

Final local selected command: `python -m pytest -q tests/test_summary*.py tests/test_translation*.py tests/test_model_lifecycle.py tests/test_ollama_configuration.py tests/test_enhancement_robustness.py tests/test_ml_privacy.py tests/test_features.py` — **466 passed in 6.91s** on Python 3.13.5. This includes nine new controls (UTF-8 exact-boundary/fallback, actual request contract, note/reduction integrity, speaker attribution, combined Greek retry); earlier added test files absent from the source archive are not counted in this local total. New tested Git blobs: production `c31da9db65e522a3cd43940df4af7acf3ef06eb0`, evaluator `7dfb97ce1435567b12223c2bbadab66d34c3f38f`, prompt contract `f8c845e0215cd6afdd03b2d57f31545f24039706`, regressions `8a3d4aa6752e1984e31078cdfdec186f4e59a1a2`.

Direct git DNS access failed, and PyAV, yt-dlp and faster-whisper are not installed locally. This is selected exact-source testing, not a full exact-head application/ASR suite. Additional input could increase prompt-evaluation time despite unchanged caps and call count. Actual new Ollama inference, English/Greek semantic review, wider speaker accuracy, permitted live acquisition, and whole-machine long-recording resource fit remain open. No v1.0 gate closed; version 0.3.0.
