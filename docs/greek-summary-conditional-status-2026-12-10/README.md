# Greek conditional postponement status — 10 December 2026

Parent `f9587a8abdf3ed204255a85965010278a91abd91`. Version 0.3.0; no release gate closed.

## Actual evidence

[Exact-parent independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48579867242) passed both Python API suites, fresh Linux install and actual upload. Translation executed with 10 automatic passes and two review flags; the long archive's previous exclusivity-for-silence substitution was corrected to "τη σιωπή ως συμφωνία", but other material errors remain. Artifact 16424150273. This is not semantic approval.

Actual summary evaluation artifact 16424052318 (ZIP SHA256 dffa13c4a1e786fb2e742adc2f87130934498197e21331ba1acbe3e4fd8411b0, extracted evaluation SHA256 d3e23ade17284716106a36c6a3cb870fbf673a7c1e957f0cee9df9517b42dab8) passed four of six structurally. Greek quotation still failed the direct length ceiling; long Greek failed bounded synthesis after 1236.389 seconds and 20 inference requests.

The Greek workshop response was automatically accepted but converted “Αν ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα, η παράδοση των δύο ποδηλάτων θα αναβληθεί” (conditional future delay) into “η παράδοση αναβλήθηκε αν ο προμηθευτής δεν επιβεβαιώσει τη διαθεσιμότητα” (completed delay). It also omitted the owner notification/recheck condition. Actual response content SHA256 a5d4e29c9f5cb5ee0590d72d63d7962db5142081f3f15f7f7fecffe14881c232.

## Change and scope

For explicitly stated, unquoted Greek conditional postponements in direct sources, the indexed prompt substitutes a same-byte-length status instruction emphasizing future tense; all existing limits, model, input, decoding, schema and validation remain. Reject an affirmative past postponement only when the explicit subject or its article/noun head and condition match; ignore questions, quotations, source with mixed past status, and different conditions or subjects. Check summary and key points; independently check persisted indexed projections in the QA evaluator. No extra inference, silent rewrite or alternative summary type. This is a conservative narrow status guard; it cannot detect all tense changes, paraphrases, omitted actions or semantic errors and may miss ambiguous cases.

## Verification

Recovered exact parent source archive artifact 16421257827, inner source ZIP SHA256 1ede8bc8fecab0a77a893bd20bdfbb2a60bfc7536c8d6a07868a9f067d1d67c9. All seven report source hashes matched. Actual workshop transport replay: parent 2/2 exact requests and exact persisted summary reproduced; candidate 1/2 exact (only system message changed for inference), identical captured reply rejected, same control/unload and timeouts. Source preserved. Counterfactual future-tense response passes this narrow check only, not a new inference or semantic approval. 18 new focused tests pass; 76 combined direct-summary tests pass; 631 unique selected summary/Greek tests pass locally. Native ASR/translation models and full app suite were not rerun locally (missing PyAV, Faster Whisper and yt-dlp). Prior exact-parent platform/browser/archive workflows passed. Fresh candidate model and integrated verification are still needed.

Remaining gates include faithful English/Greek summaries and translation, speech/speaker quality, provider access and whole-machine resource verification. No gate weakened or closed.
