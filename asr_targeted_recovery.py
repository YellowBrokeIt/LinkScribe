"""Experimental review-only re-recognition of suspicious source regions.

A proposal is not an accepted correction. The original transcript is never
mutated or persisted by this module. Only explicit English/Greek, exact-pause
hints, whole sound groups and bounded independent native calls are admitted.
"""
from dataclasses import dataclass
import math
from numbers import Real

from asr_coverage_review import RATE, _islands, review_regions

MAX_WINDOW = 30 * RATE
MAX_TOTAL = 45 * RATE


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    replace: tuple[int, ...]
    reason: str


def plan(audio, segments, language):
    if language not in ('en', 'el'):
        return []
    hints = review_regions(audio, segments)
    if not hints:
        return []
    islands = _islands(audio)
    cues = [(math.floor(s['start']*RATE), min(len(audio), math.ceil(s['end']*RATE)))
            for s in segments]
    result, total = [], 0
    for a, b, reason in hints:
        groups = [(x,y) for x,y in islands if x < b and y > a]
        if not groups:
            continue
        start, end = min(a, groups[0][0]), max(b, groups[-1][1])
        overlaps = tuple(i for i,(x,y) in enumerate(cues) if x < end and y > start)
        if reason == 'uncovered_sound':
            if overlaps:
                continue
        elif reason == 'stretched_repeat':
            if len(overlaps) != 1 or cues[overlaps[0]] != (a,b):
                continue
        else:
            continue
        if (end-start > MAX_WINDOW or total+end-start > MAX_TOTAL or
                any(w.start < end and w.end > start for w in result)):
            continue
        result.append(Window(start,end,overlaps,reason))
        total += end-start
    return result


def proposals(audio, segments, language, recognize):
    """Return alternatives, not merged results; callback receives copied PCM.

    Callback returns already-admitted local public cues (e.g. _recognize on a
    losslessly cropped WAV). Invalid or failed calls keep the original intact.
    No retry of a failed crop and no cross-window context or speaker guesses.
    """
    result = []
    for w in plan(audio, segments, language):
        try:
            rows = recognize(audio[w.start:w.end].copy(), language)
            if not isinstance(rows, list) or not 0 < len(rows) <= 300:
                raise ValueError('missing or oversized crop transcript')
            projected, previous = [], -1
            for row in rows:
                a,b,t = row['start'],row['end'],row['text']
                if (not all(isinstance(v,Real) and not isinstance(v,bool) and math.isfinite(v)
                            for v in (a,b)) or not 0 <= a < b <= (w.end-w.start)/RATE or
                        a < previous or not isinstance(t,str) or not t.strip() or len(t)>25000):
                    raise ValueError('invalid crop cue')
                t.encode('utf-8')
                previous = a
                x,y = w.start/RATE+a, min(w.end/RATE,w.start/RATE+b)
                if not x < y:
                    raise ValueError('invalid projected cue')
                projected.append(dict(start=x,end=y,text=t))
            result.append(dict(window=w,segments=projected,error=None))
        except Exception as exc:
            result.append(dict(window=w,segments=[],error=type(exc).__name__))
    return result


def hypothetical(segments, alternatives):
    """For offline quality comparison ONLY; not an application save path."""
    replaced = {i for p in alternatives if not p['error'] for i in p['window'].replace}
    rows = [dict(s) for i,s in enumerate(segments) if i not in replaced]
    rows.extend(dict(s) for p in alternatives if not p['error'] for s in p['segments'])
    return sorted(rows,key=lambda s:s['start'])
