# 11 December 2026 — real summary structural milestone and monetary-donation integrity

## Exact-parent verification

Feature head `64b6c847b22386a3288f84fb625e728c0f020bbf`, version 0.3.0, draft PR #2. The latest normal
[Independent QA run 48720432732](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48720432732)
completed successfully, including both independent Python APIs, fresh Linux install,
real file upload/PyAV/Whisper/SQLite/exports, translation execution, both summary
shards and combined corpus coverage. Separately, the exact-head platform, browser
and candidate artifact workflows completed successfully (48720438598, 48720432724,
48720432705). The path-scoped count-aware experiment 48720432703 failed one of its
two direct Greek cases; do not promote it.

Recovered ZIPs and independently computed SHA-256, matching hosted logs/metadata:

| Artifact | SHA-256 |
| --- | --- |
| 16490178656 (five summary cases) | 35ef6de559b61c95ebfef52fec41448e81a365c920ed5afddeaa5ca2ec48586b |
| 16490789718 (long Greek summary) | 307ea70b8ae5c4af70b56106e12505a735852de4315268f917636067ff4d0662 |
| 16489534914 (translation) | 7af5ca49c4052cad45bd601e15c93708372ae93dc3172b97b415ffa08635ebae |
| 16490147849 (failed direct-budget trial) | 0d192259d74b7f8b934b814d48dcd369be060cb744c59a991308ff4d6dd1b292 |
| 16489089208 (source archive wrapper) | b70749d5604242d61398606abc19075d5c5d7c65ba490f61bdc85b19f98ec161 |

Nested source archive SHA-256 6290fb40ba194a368b23b195c604a499b32ae6a6c46071e7d87c3f69183f8793,
matching manifest. Parent enhancements.py SHA-256 44fda462ef95ae8d09f8e3cb2d0126163bf4f74eeabaf347e3c0abbbbcd7428e,
matching both model artifacts and local source, git blob c8a893633cdf33973e47d57f6ce76c17dfa6b2e0.
Both summary artifacts report clean exact-head source before and after and all
per-case structural checks true. The same six original cases were covered:

| Case | Structural | Inference workflow elapsed seconds |
| --- | --- | ---: |
| English consent and roles | PASS | 38.381 |
| Greek workshop counts | PASS | 131.878 |
| English quoted command | PASS | 39.391 |
| Greek quotation and correction | PASS | 119.284 |
| Long English board-game day | PASS | 186.980 |
| Long Greek photo archive | PASS | 1111.283 |

These are six actual native model structural passes, not semantic approval. All
six preserve original source segments, source coverage, chapter starts, input
bounds, SQLite reload, fresh interpreter and canonical exports. Output inspection:
English consent omits return of recorder and private-only wording could be clearer;
English quoted-command retains uncertainty and limited reminder, with a redundant
instruction-like final sentence. Greek workshop preserves conditional delivery
but uses malformed wording for awaiting the quote and omits the whole-event
non-cancellation. Greek quotation retains room B and pending meeting, but omits
the explicit prior room-A correction. Long English omits the unaccepted €146.20
estimate, separate permission and no donation collection; its volunteer excerpt
is correctly labelled verbatim. Long Greek omits 24 duplicates, volunteer counts,
explicit no-payment condition and earlier provisional date; contains malformed
prose and a truncated chapter title. Closing excerpt does retain source speaker,
permission scope and assigned future actions. Do not equate any structural pass
with adequate language quality. Long Greek still takes 18m31s.

Translation: 10 automatic passes, two review flags (Nikos/Nick and Bitcoin
spelling), no execution errors, meaning unreviewed. Long English-to-Greek has
serious errors despite automatic pass: storage box, charge, donation, other
wording and grammar. The actual archive request index 3 returned a clipped
English copy; index 4 used existing bounded recovery and returned Greek with
the correct 3000/30000 sat amounts but rendered donation as πρόσθετο twice,
which means add-on. Prior equipment fixes are reflected in this particular
reply (recorder and batteries), but do not approve the rest.

## Candidate

Add request-local guidance distinguishing explicit monetary donations from
add-ons/charges. A narrow final guard rejects that explicit substitution in
complete entries or aligned paragraphs, when the source binds a donation
directly to an explicit currency/sat amount, contains no competing add-on
term, and target lacks plausible donation wording. No silent replacement,
new retry, model/default, request budget, source mutation or gate change.
Ambiguous and unrecognized paraphrases are intentionally not rejected by this
guard. This is not a general financial or translation meaning validator.

Local verification on recovered exact parent source: new actual-reply test
failed on the parent (DID NOT RAISE), passes on candidate. All 19 new controls
passed, 36 including prior equipment controls, 944 selected translation tests.
The complete actual long archive output from artifact 16489534914 was separately
passed to candidate final admission and rejected with the new diagnostic.
Two real recorded response texts were exercised in the existing copy-then-
retry path; a corrected response is synthetic, not evidence of fresh inference.
Candidate production git blob d7fdab64f42dfe73da6bd735542baa1c7917eb23,
test blob 47780acb021ab3712b88e04f28365533345eca1d.

Staged separately to avoid automatically rerunning the expensive full native
summary corpus for a translation-only change. Local GitHub DNS was unavailable;
source archive and GitHub connector provide verified source and publication.
Fresh candidate native translation, larger semantic validation, wider ASR/speaker,
provider access, and whole-machine resource qualification remain unresolved.
No v1.0 gate closed. Integrate with expected-head protection when the next
production checkpoint is ready; avoid discarding this review branch.
