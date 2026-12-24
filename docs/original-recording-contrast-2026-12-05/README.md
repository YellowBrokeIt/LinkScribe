# Original recording versus transcript — 2026-12-05

Parent: f73f83bb4a43d5cd9e02ac6ba7d5de16c57872f8, feature/linkscribe-v03-reliability, draft PR #2. Version 0.3.0.

## Exact parent results and diagnosis

Platform push 47453721288, PR 47453727769, browser 47453721067, candidate archive/install 47453721147 all succeeded. Independent QA [47453721084](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47453721084) passed API Python 3.11/3.13, fresh Linux install, actual speech upload and translation execution; actual summary job 145462213084 failed. The captured translation evaluation completed 12/12 cases: 8 automatic passes, 4 reviews, zero errors. The last checkpoint's name guidance coincided with both Eleni mentions in the long library translation being correct; other semantic issues remain. The automatic-pass terminology case's first response inverted elapsed duration and called the original recording a little car. Its existing retry repaired the duration but saved the original recording as a written transcript, despite the distinction being explicit in the source. The conditional-publication translation still changes Giannis into Antonios and distorts the approval relation.

Summary evaluation: 5/6 structural passes. Direct Greek quotation/correction completed in 227.528s; long English in 249.871s. Long Greek failed after 1164.940s with final synthesis timeout at 240s, transcript retained with warning. Artifact inspection shows map/reduction information loss: first reduction receives the exact EUR215 funding limit but omits it, second drops the two confirmed/three interested volunteers. Final input 3196 bytes includes the exact venue reservation qualification. More source coverage and lower runtime remain required; no semantic approval.

Source archive artifact 15902957532 outer SHA256 f7460924c8480c58e871e90c0451507f4b0c887449d1096c41384ea92f0d7723, inner cb12da2173abfe6a640cea5adbd0c07511d00e3807f53abc8861329b4bd09a52, manifest exact parent. Direct git unavailable (DNS failure). Translation artifact 15903758932 ZIP SHA256 8e2aa64dc5f38acf97037537e022595bb38a5c9968124550256a5a3aeb919e1b; evaluation SHA256 61da602094f6e0c5c9dc8090629cc349c64372d668c0872aa5a06f00dca68278. Summary artifact 15906235503 ZIP SHA256 f08dfd913f79e1122a7d0079f9efd2d0ab6fd96d250090c5c7c5b2faf06cf72e; evaluation SHA256 3641bd641e1c28d6e28f6c9f7c5d1a530fa9111a820f416716b59207fde6d91d. Actual model qwen3:4b digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7, Ollama 0.40.12, four threads.

## Candidate

Add same-request, same-entry guidance for explicit original-recording/written-transcript contrast and final bidirectional validation when an explicit original recording is instead described as an original transcript. When the source actually names both artifacts as original, or the result explicitly retains the original recording, the narrow check does not guess. No automatic rewriting, additional inference, model substitution, retry/budget change or modification of original source. Both JSON and alternate paths reach the common final admission check.

New tests: parent 7/12, candidate 12/12. Selected local suite 961 passed in 4.55s using:
python -m pytest -q tests/test_*translation*.py tests/test_*summary*.py tests/test_greek_compact_synthesis.py tests/test_spent_retry*.py tests/test_isolated_*.py --disable-warnings

Offline actual-parent transport replay of all twelve cases: 44/44 exact request/timeout events, saved outputs equal. Candidate 42/44 exact, only two system messages in terminology case contain new guidance (removing it reconstructs the original requests); same retained replies now reject the erroneous saved translation; remaining eleven saved outputs reproduce exactly, source unchanged. No fresh model call. Tests of corrected replies are synthetic. Tested blob identities: enhancements.py fbf6b874d0eac7df556b0944d429d3ae0e916108, tests/test_translation_original_recording.py f990c63a1f5e03c31f13128f167b5dd069cdfd39. Gate file b32d941725ec527e030baf0276b585168cb8ce22 unchanged.

## Limitations

This check cannot infer all paraphrased artifact names, omitted nouns or incorrect negation scope. It may reject a legitimate unusual paraphrase and changes an automatic pass into an explicit partial workflow failure if the model still returns the observed substitution. The prompt's actual effect on quality is unverified. Long-summary source retention, provider access, broader acoustic checks and measured whole-machine resource fit remain open. No manual hosted rerun, release or gate closure.
