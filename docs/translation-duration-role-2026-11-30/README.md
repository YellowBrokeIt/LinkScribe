# Translation duration-role guard — 30 November 2026

Parent: \`f1283836c92a3454ed1b7f0a820ac71c17c78456\` on
\`feature/linkscribe-v03-reliability\`, draft PR #2.

## Exact observed failure

The exact-head independent QA run [46323141939](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46323141939)
completed the real Ollama 0.40.12 / \`qwen3:4b\` evaluation but failed its
language integration. Its retained artifact is
\`15335267402\` (ZIP SHA-256
\`09f3a2a36486609887cc995536d48febc782d9c0c64a757acdadef3bb9af1467\`);
the extracted \`translation-evaluation.json\` SHA-256 is
\`49f8cce483214aa294ed325a5b5b98532d362b0e98b60aabed10b7773f0914f5\`.

The complete 12-case run reported 7 automatic passes, 3 review flags and
2 errors. The exact transcript-terminology development case was automatically
marked pass, but its second segment changed:

- Source: \`Transcription took 12 minutes.\`
- Output: \`Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά.\`

This changes an elapsed duration into a future start delay. The existing
numeric guard sees the unchanged number 12 and therefore cannot detect this
relationship error. The case's lexical indicators also do not detect it.
The other actual failures remain: the Bitcoin amount was changed to
\`5,00.000 sats\` and correctly rejected; the long English-to-Greek output
contained material terminology and completeness errors; the long Greek-to-English
case was rejected for changed numeric values.

The smoke integration in the same job also failed closed because the summary
instruction echo was rejected. The artifact contains an empty integration JSON
from that early assertion; no successful summary/export integration is claimed.

## Production correction

The candidate adds a conditional duration note only when the English/Greek
source explicitly describes elapsed time (for example, "took 12 minutes" or
\`διήρκεσε 12 λεπτά\`). It distinguishes elapsed duration from a future start
delay and tells the model to preserve any separate start-time clause.

A narrow post-translation guard compares explicit duration and start-delay
number/unit pairs. It rejects the observed inversion in either language
direction, but does not reject a source that itself contains both relations
with the same value. It does not claim general temporal or semantic validation.

No model, decoding options, source text, batching, numeric/script guards,
provider access, output schema, or acceptance threshold is changed. The
original transcript remains available when this new guard rejects an output.

## Verification scope

Six focused tests cover both directions, the exact observed inversion, correct
duration translations, a future start time that must remain a start time, and
a source containing both relations. The repository test suite and exact-head
hosted workflow must pass before this candidate is counted as a verified
checkpoint. A new actual default-model run is required to assess prompt effect;
even a successful automatic status is not semantic approval.

Version remains 0.3.0. All v1.0 release gates remain open.
