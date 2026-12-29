# Bounded Marian tokenization probes — 2026-12-29

Parent 9c880f2b87b23b082dc5df3d964bd79db68a7ee3; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and continuation comment 8198776406 first. Recovered exact parent marian_translation.py from the retained candidate ZIP (artifact 17728649153, inner archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc), using the four recorded splices. Verified Git blob f7a605fa04f9ea2178ec4763f61e9bdddbaffeab.

The previous fragmenter tokenized the entire remaining suffix before each fragment and again during binary search. Three dense 25k-character tests reproduced repeated oversized tokenizer probes. The change probes a local prefix, grows only when it fits, then searches the bracket; the actual tokenizer still checks every emitted piece. Sentence/word-boundary preference, token ceiling 128, model, inference settings and output limits remain unchanged. No source characters are dropped. Segmentation may differ for non-monotone token counts, so real translation meaning still needs qualification.

Local regression: exact parent 8/11, candidate 11/11; selected historical Marian suite plus new tests 193 passed in 9.51 seconds, with exact current production Marian module but historical surrounding application/test sources.

Actual SentencePiece (locally trained small bilingual fixture tokenizer, NOT production OPUS weights) median of three runs each:

| 25k characters | Parent seconds | Candidate seconds | Parent chars encoded | Candidate chars encoded | Max probe parent/candidate | Fragments |
|---|---:|---:|---:|---:|---:|---:|
| Dense Greek | 0.7774 | 0.0554 | 3831081 | 256674 | 25000/256 | 145 |
| Bilingual words | 0.6270 | 0.0492 | 3964019 | 262831 | 25000/256 | 151 |

Identical cuts and exact character roundtrip for these two and a short bilingual control, every emitted part verified <=128 tokens. This measures tokenizer preparation only, not end-to-end inference or whole-machine resource fit. Direct clone still fails DNS; CTranslate2, PyAV and Faster Whisper absent in the local environment. Latest listed hosted artifacts remain historical; no new hosted run started. Full current runtime and model qualification remain pending. No release gate closed; version 0.3.0 unchanged.
