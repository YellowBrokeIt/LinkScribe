"""Experimental bounded reconciliation of contextual and sentence-wise outputs."""
import re


def reconcile_subject(first: str, second: str, paired: str, coverage: str) -> tuple[str, str]:
    """Keep a contextual subject pronoun only under exact surface agreement.

    This is not a semantic validator. Two contextual decodes must agree exactly;
    apart from a single second-sentence he/she substitution and the joining
    punctuation, the sentence-wise outputs must match the contextual output.
    Never copy new words, remove clauses, or change the fallback punctuation.
    """
    if paired != coverage or not first.endswith('.') or not second:
        return first, second
    if any(c in value for value in (first, second, paired) for c in '\n\r"«»“”‘’'):
        return first, second
    # Bound this experiment to lower-case subject forms inside the second
    # sentence. Capitalized or ambiguous occurrences remain unchanged.
    matches = list(re.finditer(r'\b(?:he|she)\b', second))
    if len(matches) != 1:
        return first, second
    match = matches[0]
    replacement = 'she' if match.group() == 'he' else 'he'
    revised = second[:match.start()] + replacement + second[match.end():]
    # The paired model may join complete sentences with a comma/semicolon.
    # Accept only an exact match including every other character. Preserve
    # the independently decoded original sentence boundary in the result.
    if any(paired == first[:-1] + separator + revised
           for separator in (', ', '; ')):
        return first, revised
    return first, second
