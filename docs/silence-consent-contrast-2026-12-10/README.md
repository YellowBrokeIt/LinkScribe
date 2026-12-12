# Active silence-consent contrast — 10 December 2026

Parent `679042c89c15c4eed6e9e2eeb5b904e13cb98888`. Version 0.3.0; no release gate closed.

## Actual evidence

Exact-parent [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48566048750) completed all 12 translations (10 automatic passes, two review flags, zero errors). The long English-to-Greek archive translation was automatically passing but rendered “interpret silence as agreement” as “ερμηνεύσει την αποκλειστικότητα ως συμφωνία” (interpret exclusivity as agreement). It also contains other major semantic errors. The earlier conditional nonresponse clause was retained, so the existing presence check could not establish the correct consent relation. Translation artifact 16416514627 ZIP SHA256 `bc7a2a4d378a6c4c45316bf042c058fe1a6eb616fc169f607fc5b0ff693d542a`.

The production summary report (artifact 16418030386) passed three of six structural cases, all English; all Greek cases failed, with long Greek taking 895.114 seconds. The isolated [soft-slot experiment](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48566049987) failed both cases after 161.398 and 152.009 seconds: all four workshop slots and three of four quotation slots exceeded their existing caps or saturated them (see report); the workshop also changed no cancellation decision to no actual cancellation. The experiment is not promoted. Artifact 16414593520 ZIP SHA256 `fa94b5d188eec20cb0db552e5ed8969786ca22d936ae73df335022af4ba1eda1`.

## Change

Reuse the existing request-local silence/consent hint for explicit active “rather than interpret silence as agreement” constructions and reject an explicit target substitution of exclusivity for silence in that relation when the original has no exclusivity terminology. Both English and Greek directions are covered. Other target paraphrases are not judged by this narrow guard. No silent rewrite; existing shared bounded retry and final admission paths are retained. The original source is unchanged on failure.

## Verification

Recovered the exact parent archive from artifact 16414886758; inner ZIP SHA256 `9913c8249bb2331fc7c87055e74bb235b33800ae62ed52115819663fa47f0dc4`; original enhancements.py SHA256 `d7b6921ec7d874f6c98554843ed5b196148e405da51e9d4317748b0f9361a193` agrees with the actual experiment report. Exact archived translation transport replay: parent 14/14 exact requests and exact stored translation accepted; candidate 13/14 exact, only request 12 system hint changed, identical old replies correctly rejected, final unload preserved and source unmodified. No fresh model call. New synthetic corrected retry succeeds; repeated bad reply fails within existing retry limit. Local translation suite: 899 passed, including 14 new controls. The original narrow silence-consent controls remain passing.

The guard detects a particular explicit substitution, not arbitrary omissions, consent/negation, fluency or semantic fidelity. It may miss synonyms and ambiguous mixed subjects; future fresh inference and independent semantic evaluation remain required. No model, source corpus, resource cap, provider policy or acceptance criterion changed. Provider availability, Greek summary/translation, broader speech and whole-machine resource gates remain open.
