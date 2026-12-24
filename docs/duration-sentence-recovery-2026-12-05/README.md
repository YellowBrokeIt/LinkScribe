# Sentence coverage during isolated duration recovery — 2026-12-05

Parent: ecdd93331af6e8c3611165f7bf471f4c2f61acb5; draft PR #2. Source archive artifact 15923473630, outer SHA256 a34e8ced26fde2e517653ddc00eaed28143abfa1b045dfe19ff9c122926a67c6; inner ZIP SHA256 93add2bcb5804a80a14a27d01861555345b1f1c0f8e47a70019eb33df3bf5415; manifest exact head verified.

## Actual independent QA

[Run 47499191691](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47499191691): Python 3.11/3.13 API, fresh Linux installation and real upload/PyAV/Whisper/SQLite/exports passed; translation and summary failed. Separate platform, browser and archive runs 47499191683, 47499191695, 47499191690 passed. Translation completed all 12 cases (7 automatic pass, 4 review, 1 error). Actual isolated raw retry of “Transcription took 12 minutes. Translation into Greek has not started yet.” returned only “Η αποδοχή έγραψε 12 λεπτά.” The existing elapsed-duration guard rejected this, but a counterfactual reply correcting the elapsed clause while omitting the pending action was accepted on the parent. This is a pipeline coverage defect, not merely poor model output.

Translation artifact 15923858842 ZIP SHA256 1f36e66377ec1134294f2afc74fc667b6b64f6f2e6f7e17477f18ad75a53f3d4; evaluation JSON SHA256 eba08ac6a4082d94def334679f0b8229f18b34348847ea3111e01a50ec2c6ce7. Summary artifact 15925196227 ZIP SHA256 22211c401a4f3a6057d5120fc61de81f30f6a08ed79f51737065d408626c0406; evaluation JSON SHA256 ae68598db2905b81ce6fff06e31a694fcb313757c921ee0655bea6ea4429bebb.

Five of six summary cases passed structurally. Long Greek failed after 1235.062 seconds, with final synthesis timeout. The earlier 1241-byte reduction retained accessibility notes but discarded two confirmed vs three interested volunteers and the corrected November 3 at 17:30 appointment vs October 26. The first reduction also lost permission/check facts. This remains unresolved, not a gate pass.

## Implementation and verification

For a single whole-entry duration-only retry, conservatively recognize multiple complete declarative sentences. Send the original raw text, require one strict array element per sentence, and individually apply existing translation and duration guards before rejoining the original separators. Quotes, questions, paragraphs, abbreviations, unsupported shapes and excess byte/item counts keep the existing retry. Preserve metadata, original transcript, retry count, provider/model, limits and release criteria.

Local: 45 focused duration tests including 21 new controls; 975 selected translation/summary tests passed. Initial reproduction confirmed that the parent accepted a corrected duration with a missing second sentence. Full local collection blocked by missing yt_dlp; a broader attempt excluding the provider-runtime test timed out with other unclassified failures, so no complete local suite pass is claimed.

Exact actual transport replay across all 12 translation cases: parent 42/42 matched; candidate 41/42 matched (only targeted retry message/schema differs, raw user input unchanged). Actual bad reply and synthetic omission rejected; synthetic two-sentence correction accepted with unchanged metadata and original neighbor. This is offline replay, not fresh model inference or semantic approval.

Tested blobs: enhancements.py 70c6983ad83036f91ec92883570bbe487b601853; tests/test_translation_duration_isolation.py 44685c0f45693b2efac0073639df275ad02aae84; tests/test_translation_duration_sentence_recovery.py 40bfc16448594369f42961a11e1843a2ae38425e.

## Limitations and next work

Sentence framing may reject legitimate merges, and per-sentence validation still cannot certify meaning. The retained neighboring Greek sentence has awkward grammar. Fresh candidate inference is required. Long Greek source-fact retention, runtime, broader permitted model alternatives, provider access and whole-machine resource fit remain open. No redundant manual hosted run, version change, gate weakening or release approval.
