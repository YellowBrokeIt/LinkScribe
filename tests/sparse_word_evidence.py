"""Strict native word evidence for an isolated sparse-cue experiment."""
from math import isfinite

import numpy as np


def _native_finite(value):
    # The native aligner can return NumPy binary64 scalars; JSON erases
    # that type distinction. Do not admit bools, strings or coercible objects.
    return type(value) in (int, float, np.float64) and isfinite(value)


def word_interval(result, text, length):
    """Return literal, unique, ordered word bounds, never inferred text or time."""
    if result.get('status') != 'accepted' or not isinstance(text, str) or not text:
        return None
    if type(length) not in (int, float) or not isfinite(length) or length <= 0:
        return None
    raw, admitted = result.get('raw_segments'), result.get('segments')
    if not isinstance(raw, list) or not isinstance(admitted, list):
        return None
    if any(not isinstance(r, dict) for r in raw + admitted):
        return None
    matches = [r for r in raw if isinstance(r.get('text'), str) and r['text'].strip() == text]
    public = [r for r in admitted if r.get('text') == text]
    if len(matches) != 1 or len(public) != 1:
        return None
    words = matches[0].get('words')
    if not isinstance(words, list) or not 1 <= len(words) <= 1000:
        return None
    parts = []
    start = end = None
    for word in words:
        if not isinstance(word, dict) or not isinstance(word.get('word'), str) or not word['word'].strip():
            return None
        a, b = word.get('start'), word.get('end')
        if (not all(_native_finite(v) for v in (a, b))
                or not 0 <= a < b <= length or (end is not None and a < end)):
            return None
        if start is None:
            start = a
        end = b
        parts.append(word['word'])
    if ''.join(parts).strip() != text:
        return None
    for row in (matches[0], public[0]):
        a, b = row.get('start'), row.get('end')
        if (not all(_native_finite(v) for v in (a, b))
                or not 0 <= a <= start < end <= b <= length):
            return None
    return float(start), float(end)


def project_word_evidence(result, text, length):
    """Narrow only the uniquely matched cue; retain all other admitted cues."""
    interval = word_interval(result, text, length)
    if interval is None:
        return None
    a, b = interval
    rows = result['segments']
    # Reject malformed or competing admitted cues before projection.
    for r in rows:
        lo, hi = r.get('start'), r.get('end')
        if (not isinstance(r.get('text'), str) or
                not all(_native_finite(v) for v in (lo, hi))
                or not 0 <= lo < hi <= length
                or (r['text'] != text and lo < b and hi > a)):
            return None
    return {**result, 'segments': [{**r, 'start': a, 'end': b} if r['text'] == text else dict(r) for r in rows]}
