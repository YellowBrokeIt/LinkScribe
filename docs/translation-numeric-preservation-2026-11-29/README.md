# Translation numeric-preservation guard — 2026-11-29

## Why this change exists

The retained English/Greek model review includes a concrete numeric corruption:
an English amount of \`5,000\` was rendered as Greek \`5,00.000\`. The broader
review still found nine major errors and only three acceptable outputs across
twelve exposed translations. This checkpoint does not change that result or
approve a model.

## Production behavior

- Known English and Greek inputs are parsed with their respective decimal and
  grouping conventions, so equivalent forms such as \`5,000\` (English) and
  \`5.000\` (Greek) remain valid.
- Changed, added, dropped, malformed, or locale-reinterpreted numeric values
  reject the translation before it can be marked complete. The original source
  segments are not mutated.
- Repeated values retain their occurrence counts. Values may move within a
  translated segment when clause order changes; the guard does not claim that
  the values remain attached to the correct actors or clauses.
- When the source language is unknown, the guard compares exact digit groups
  and deliberately does not guess a locale.
- The same numeric signature is used by the translation evaluation harness, so
  valid English/Greek separator changes are not reported as missing numbers.

## Regression coverage

The deterministic tests exercise localized decimal/grouping forms, the retained
\`5,000\` → \`5,00.000\` defect, changed and extra values, missing values, repeated
values, negative signs, times, ranges, technical identifiers, Unicode decimal
digits, multiple segments, source immutability, and evaluator behavior when the
adapter is bypassed.

No live model inference is part of these regression tests. They prove the
structural guard and its error path, not translation fluency or semantic
accuracy.

## Explicit limitations

The guard does not validate currency symbols, units, percentages expressed as
words, names, speaker attribution, negation, tense, role assignment, grammar, or
overall meaning. It may conservatively reject a valid translation that spells
out a number instead of retaining a numeric form. A passing numeric check is not
a passing translation-quality gate.

The original twelve-case meaning review, fresh held-out validation, summary
fidelity, provider acquisition, and whole-machine resource gates remain open.
The exact hosted verification results for the final checkpoint are recorded in
the LinkScribe PR #2 conversation alongside the commit that adds this record.
