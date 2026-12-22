"""Experimental joint timing projection: preserve both adjacent cue texts."""
from math import ceil
from sparse_word_evidence import project_word_evidence

RATE = 16000


def extend_windows(rows, windows, samples):
    """Keep the original ranking, count and bounded crop budget (85 seconds)."""
    out = [dict(w) for w in windows]
    for i, w in enumerate(out):
        n = w['index']
        if n + 1 >= len(rows):
            continue
        first, second = rows[n:n+2]
        if not (0 <= second['start'] - first['end'] <= .5 and
                0 < second['end'] - second['start'] <= 4 and
                first['text'] != second['text']):
            continue
        stop = max(w['stop'], min(samples, ceil(second['end'] * RATE) + 2 * RATE))
        if (stop - w['start'] > 28 * RATE + 1 or
                sum(x['stop'] - x['start'] for x in out) + stop - w['stop'] > 85 * RATE or
                any(w['start'] < x['stop'] and stop > x['start'] for j, x in enumerate(out) if i != j)):
            continue
        w.update(stop=stop, pair_index=n+1)
    return out


def propose_pair(rows, window, result, language):
    """A pair may move a shared boundary, never extend the original union.

    Require independent literal word evidence for BOTH cues, no collision with
    other native cues or untouched neighbors, and an actual contraction of the
    sparse first cue. No text is changed, and no evaluation anchor is consulted.
    """
    n = window['index']
    if (window.get('pair_index') != n + 1 or not 0 <= n < len(rows)-1 or
            result.get('language') != language or
            result.get('info', {}).get('transcription_options', {}).get('word_timestamps') is not True):
        return None
    first, second = rows[n:n+2]
    if (first['text'] == second['text'] or not 0 <= second['start'] - first['end'] <= .5 or
            not 0 < second['end'] - second['start'] <= 4):
        return None
    length = (window['stop'] - window['start']) / RATE
    offset = window['start'] / RATE
    bounds = []
    for source in (first, second):
        projected = project_word_evidence(result, source['text'], length)
        if projected is None:
            return None
        row = next(r for r in projected['segments'] if r['text'] == source['text'])
        if row['start'] < .2 or row['end'] > length - .2:
            return None
        bounds.append((round(offset + row['start'], 3), round(offset + row['end'], 3)))
    (a,b), (c,d) = bounds
    if not first['start'] <= a < first['end'] < b <= c < d <= second['end']:
        return None
    if first['end'] - first['start'] - (b-a) < .5:
        return None
    if (n and rows[n-1]['end'] > a) or (n+2 < len(rows) and rows[n+2]['start'] < d):
        return None
    return [{**first, 'start': a, 'end': b}, {**second, 'start': c, 'end': d}]
