"""Conservative advisory review of digital pauses and native ASR cues.

This is not speech detection, a quality score, a new decoder, or proof that a
transcript is complete. It never removes, edits, or retries recognized text.
"""
from bisect import bisect_left, bisect_right
import math
from numbers import Real

import numpy as np

RATE = 16000
FRAME = RATE // 50
MIN_PAUSE = 30  # 600 ms, exact digital zero only
MIN_ISLAND = 2 * RATE
TOLERANCE = RATE // 4
SCAN_FRAMES = 1500
MAX_REGIONS = 3


def _finite_timestamp(value):
    if not isinstance(value, Real) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, ValueError, TypeError):
        # An arbitrary Real may fail conversion even before the physical
        # interval check. Invalid evidence is not an advisory result.
        return False


def _islands(audio):
    """Return nonzero groups separated by long zero runs; bounded block scans."""
    count = len(audio) // FRAME
    active_start = last_active = None
    islands = []
    for first in range(0, count, SCAN_FRAMES):
        block = audio[first*FRAME:min(count, first+SCAN_FRAMES)*FRAME]
        if not np.isfinite(block).all():
            return None
        flags = np.any(block.reshape(-1, FRAME), axis=1)
        active = np.flatnonzero(flags)
        if not active.size:
            continue
        # Only visit island boundaries in Python, not every nonzero frame.
        # The previous block's final active frame remains authoritative.
        initial = first + int(active[0])
        if last_active is None or initial-last_active-1 >= MIN_PAUSE:
            if last_active is not None:
                islands.append((active_start*FRAME, (last_active+1)*FRAME))
            active_start = initial
        for split in np.flatnonzero(np.diff(active) > MIN_PAUSE):
            end = first + int(active[split]) + 1
            islands.append((active_start*FRAME, end*FRAME))
            active_start = first + int(active[split+1])
        last_active = first + int(active[-1])
    tail = audio[count*FRAME:]
    if not np.isfinite(tail).all():
        return None
    if tail.any():
        if last_active is None or count-last_active-1 >= MIN_PAUSE:
            if last_active is not None:
                islands.append((active_start*FRAME, (last_active+1)*FRAME))
            active_start = count
        islands.append((active_start*FRAME, len(audio)))
    elif last_active is not None:
        islands.append((active_start*FRAME, (last_active+1)*FRAME))
    return islands


def _stretch_candidates(intervals):
    """Yield long intervals with an eligible, temporally disjoint short cue.

    Sweep by duration. As the long duration grows, the set of eligible shorter
    intervals only grows. Its earliest end and latest start suffice to prove
    disjointness, avoiding a quadratic pairwise comparison of repeated text.
    """
    ordered = sorted(intervals, key=lambda row: row[1]-row[0])
    cursor = 0
    earliest_end = latest_start = None
    for a, b in ordered:
        while cursor < len(ordered):
            c, d = ordered[cursor]
            short = d-c
            if b-a < max(short*2.5, short+5*RATE):
                break
            earliest_end = d if earliest_end is None else min(earliest_end, d)
            latest_start = c if latest_start is None else max(latest_start, c)
            cursor += 1
        if earliest_end is not None and (earliest_end <= a or latest_start >= b):
            yield a, b


def _all_review_regions(audio, segments):
    """Collect chronological (start_sample, end_sample, reason) hints.

    A missing island must be almost entirely outside all recognized intervals.
    A stretched repeat must be much longer than the exact same recognized text
    in a disjoint interval and contain substantial parts of multiple separated sound groups.
    Continuous background audio and unsupported inputs are not assessed.
    """
    if (not isinstance(audio, np.ndarray) or audio.ndim != 1 or
            audio.dtype != np.float32 or not 10*RATE <= len(audio) <= 7200*RATE or
            not isinstance(segments, list) or not 0 < len(segments) <= 30000):
        return []
    repeats, merged = {}, []
    previous = -1
    for s in segments:
        if not isinstance(s, dict):
            return []
        a, b, text = s.get('start'), s.get('end'), s.get('text')
        if (not all(_finite_timestamp(v) for v in (a, b)) or not 0 <= a < b <= len(audio)/RATE or a < previous or
                not isinstance(text, str) or not text.strip()):
            return []
        previous = a
        a, b = math.floor(a*RATE), min(len(audio), math.ceil(b*RATE))
        # Only exact case/space-normalized text, no fuzzy or language assumptions.
        key = ' '.join(text.casefold().split()) if len(text) <= 1024 else ''
        if len(key.split()) >= 5:
            repeats.setdefault(key, []).append((a, b))
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    islands = _islands(audio)
    if not islands:
        return []
    if len(islands) == 1:
        # A single isolated sound surrounded by full digital pauses is not
        # continuous background. Apply the same coverage rule to it, but
        # retain the conservative exclusion of a lone edge/continuous group.
        a, b = islands[0]
        if a < MIN_PAUSE * FRAME or len(audio) - b < MIN_PAUSE * FRAME:
            return []
    islands = [(a, b) for a,b in islands if b-a >= MIN_ISLAND]
    if not islands:
        return []
    starts, ends = zip(*islands)
    hints = []
    # Measure actual overlap with the union of cues, regardless of where it
    # falls in the island. A tiny interior cue must not hide an uncovered
    # island, and separate edge overlaps share one tolerance budget.
    j = 0
    for a, b in islands:
        while j < len(merged) and merged[j][1] <= a:
            j += 1
        covered = 0
        k = j
        while k < len(merged) and merged[k][0] < b:
            c, d = merged[k]
            left, right = max(a, c), min(b, d)
            # An island may contain digital pauses shorter than MIN_PAUSE.
            # Count only intersections with sound-bearing frame slices: a
            # few nonzero samples must not credit an entire internal pause.
            # Keep full slice duration for sparse waveforms, not just their
            # nonzero sample count. Stop as soon as the shared budget is met.
            while left < right and covered <= TOLERANCE:
                frame_end = min(right, (left//FRAME + 1)*FRAME)
                if audio[left:frame_end].any():
                    covered += frame_end - left
                left = frame_end
            if covered > TOLERANCE:
                break
            k += 1
        if covered <= TOLERANCE:
            hints.append((a, b, 'uncovered_sound'))
    for intervals in repeats.values():
        if len(intervals) < 2:
            continue
        for a, b in _stretch_candidates(intervals):
            # For disjoint qualifying islands only the first and last may be
            # partial. These bounds count intersections of at least MIN_ISLAND.
            lo = bisect_left(ends, a+MIN_ISLAND)
            hi = bisect_right(starts, b-MIN_ISLAND)
            if hi-lo >= 2:
                hints.append((a, b, 'stretched_repeat'))
    return sorted(hints)


def _four_independent_cues(intervals):
    """Find four disjoint cue cores, allowing only small boundary jitter.

    Trim at most half the existing timing tolerance from each edge, and
    never more than a quarter of that cue's duration. Earliest-finish
    interval scheduling finds the maximum number of disjoint cores.
    """
    if len(intervals) < 4:
        return False
    cores = []
    for a, b in intervals:
        trim = min(TOLERANCE // 2, (b-a)//4)
        cores.append((b-trim, a+trim))
    last_end = -1
    count = 0
    for end, start in sorted(cores):
        if start >= last_end:
            count += 1
            if count == 4:
                return True
            last_end = end
    return False


def _repeat_review_regions(audio, segments, no_speech_scores):
    """Flag consecutive exact repeats with strong native non-speech scores.

    This is advisory, not a calibrated speech detector. Keep every cue, even
    punctuation-only cues. Gaps, low/unknown scores and different text break a
    run; require four independently timed cue cores in a run spanning at least
    six seconds. Overlapping variants are not independent timing evidence.
    """
    if (not isinstance(audio, np.ndarray) or audio.ndim != 1 or
            audio.dtype != np.float32 or not 0 < len(audio) <= 7200*RATE or
            not isinstance(segments, list) or not 0 < len(segments) <= 30000 or
            not isinstance(no_speech_scores, list) or len(no_speech_scores) != len(segments)):
        return []
    hints = []
    key, start, end = '', 0, 0
    seen = set()
    previous_start = -1

    def finish():
        if end-start >= 6*RATE and _four_independent_cues(seen):
            hints.append((start, end, 'high_no_speech_repeat'))

    for row, score in zip(segments, no_speech_scores):
        if not isinstance(row, dict):
            return []
        a, b, text = row.get('start'), row.get('end'), row.get('text')
        if (not all(_finite_timestamp(v) for v in (a, b)) or not 0 <= a < b <= len(audio)/RATE or a < previous_start or
                not isinstance(text, str) or not text.strip()):
            return []
        previous_start = a
        a, b = math.floor(a*RATE), min(len(audio), math.ceil(b*RATE))
        # Do not let an invalid score or unbounded text establish a repeat.
        candidate = (' '.join(text.casefold().split()) if len(text) <= 1024 and
                     type(score) in (int, float) and 0.8 <= score <= 1 else '')
        if not candidate or candidate != key or a > end + RATE//2:
            finish()
            key, start, end = candidate, a, b
            seen = {(a, b)} if candidate else set()
        else:
            # Keep all native cues unchanged. A set bounds redundant evidence;
            # the core scheduler also rejects near-duplicate timing variants.
            seen.add((a, b))
            end = max(end, b)
    finish()
    # Native probability evidence is advisory only for a valid waveform.
    # The repeat path also handles recordings shorter than the island scan
    # minimum, and an empty island result does not prove finite PCM. Validate
    # only when a repeat would be reported, in the same bounded scan blocks.
    if hints:
        block_size = SCAN_FRAMES * FRAME
        for first in range(0, len(audio), block_size):
            if not np.isfinite(audio[first:first + block_size]).all():
                return []
    return hints


def review_regions(audio, segments):
    """Return up to three chronological hints for bounded consumers."""
    return _all_review_regions(audio, segments)[:MAX_REGIONS]


def _navigation_regions(regions):
    """Coalesce overlapping displayed ranges before applying the UI cap.

    Keep raw sample-level diagnostic evidence separate. Navigation uses whole
    seconds, so deduplicate at that precision; merely touching ranges remain
    distinct. The union covers every original displayed interval.
    """
    merged = []
    for a, b, _ in sorted(regions):
        start, end = a//RATE, (b+RATE-1)//RATE
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def review_warning(audio, segments, *, no_speech_scores=None):
    regions = _all_review_regions(audio, segments)
    if no_speech_scores is not None:
        regions += _repeat_review_regions(audio, segments, no_speech_scores)
    regions = _navigation_regions(regions)
    if not regions:
        return None
    def clock(seconds):
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f'{hours:02}:{minutes:02}:{seconds:02}'
    times = ', '.join(f'{clock(a)}–{clock(b)}' for a,b in regions[:MAX_REGIONS])
    extra = ' More possible review areas are not listed.' if len(regions) > MAX_REGIONS else ''
    return (f'Review audio at {times}: sound may be missing from the transcript or may be non-speech. '
            'Original recognized text retained.' + extra)
