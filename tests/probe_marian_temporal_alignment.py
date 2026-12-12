"""Isolated projection of a joint native translation at explicit temporal anchors."""
from collections import Counter
import re
import unicodedata

import enhancements as e
import marian_translation as mt
from probe_marian_context_pair import paired_source

ERROR = 'Joint translation has no unique source-supported temporal boundary.'


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text).casefold()
                   if not unicodedata.combining(c))


DAYS = {normalized(key): value for key, value in {'χθες': 'yesterday', 'εχθές': 'yesterday',
                                                 'σήμερα': 'today', 'αύριο': 'tomorrow'}.items()}


def words(text):
    return Counter(re.findall(r'[^\W\d_]+', normalized(text)))


def temporal_pair(segments, joint):
    """Project both translated segments, never copy a known incorrect baseline.

    This is stricter than guessing by punctuation alone: distinct source days
    must straddle the original boundary, and corresponding English day words
    must occur once each, adjacent across a single target punctuation boundary.
    Only that punctuation and the following initial capitalization are changed.
    No general assertion of word alignment or semantic quality is made.
    """
    source = paired_source(segments)
    a, b = [normalized(s['text'].strip()) for s in segments]
    if (re.search(r"['‘’]", source) or not isinstance(joint, str)
            or not joint.strip() or len(joint.encode('utf-8')) > mt.MAX_OUTPUT_BYTES
            or re.search(r'[\r\n«»“”"]|(?<!\w)\'|\'(?!\w)', joint)):
        raise ValueError(ERROR)
    end = re.search(r'\b(\w+)\.$', a)
    start = re.match(r'(\w+)\s+', b)
    if not end or not start:
        raise ValueError(ERROR)
    previous, following = DAYS.get(end.group(1)), DAYS.get(start.group(1))
    if not previous or not following or previous == following:
        raise ValueError(ERROR)
    source_counts = words(source)
    for day in (previous, following):
        if sum(source_counts[key] for key, value in DAYS.items() if value == day) != 1:
            raise ValueError(ERROR)
    target_counts = words(joint)
    if any(target_counts[day] != 1 for day in (previous, following)):
        raise ValueError(ERROR)
    pattern = rf'\b({previous})([.,;])([ \t]+)({following})\b'
    matches = list(re.finditer(pattern, joint, re.I))
    if len(matches) != 1:
        raise ValueError(ERROR)
    match = matches[0]
    first = joint[:match.end(1)].strip() + '.'
    second = joint[match.start(4):].strip()
    if (not joint[:match.start(1)].strip() or not joint[match.end(4):].strip()
            or second[-1] not in '.!?;'):
        raise ValueError(ERROR)
    second = second[0].upper() + second[1:]
    results = []
    for item, text in zip(segments, (first, second)):
        original = item['text']
        leading = original[:len(original)-len(original.lstrip())]
        trailing = original[len(original.rstrip()):]
        results.append({**item, 'text': leading + text + trailing})
    return e._translation_result(segments, results, 'el', 'en')
