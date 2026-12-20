"""Conservative physical-window admission; no decoder or model changes.

Return None to retain the complete-array recognizer. Never force a cut in
nonzero PCM, and do not use this route for automatic language or speaker timing.
"""
import numpy as np

RATE = 16000
FRAME = RATE // 50
MIN_SILENCE = 30  # 600 ms of exact digital zero
MIN_SPAN = 3 * RATE
MAX_SPAN = 30 * RATE
SCAN_FRAMES = 1500


def safe_windows(audio, language, *, speaker_timing=False, timestamp_retry=False):
    if language not in ('en', 'el') or speaker_timing or timestamp_retry:
        return None
    if not isinstance(audio, np.ndarray) or audio.ndim != 1 or audio.dtype != np.float32:
        return None
    n = len(audio)
    if n <= MAX_SPAN or n > 7200 * RATE:
        return None
    edges = [0]
    silent_start = None
    has_speech_candidate = False

    def finish_silence(end):
        if end - silent_start < MIN_SILENCE:
            return True
        cut = ((silent_start + end) * FRAME) // 2
        if cut - edges[-1] < MIN_SPAN or n - cut < MIN_SPAN:
            return True
        if cut - edges[-1] > MAX_SPAN:
            return False
        edges.append(cut)
        return True

    frames = n // FRAME
    for base in range(0, frames, SCAN_FRAMES):
        stop = min(frames, base + SCAN_FRAMES)
        block = audio[base * FRAME:stop * FRAME]
        if not np.isfinite(block).all():
            return None
        flags = ~np.any(block.reshape(-1, FRAME), axis=1)
        has_speech_candidate |= bool((~flags).any())
        for i, silent in enumerate(flags, base):
            if silent:
                if silent_start is None:
                    silent_start = i
            elif silent_start is not None:
                if not finish_silence(i):
                    return None
                silent_start = None
    tail = audio[frames * FRAME:]
    if not np.isfinite(tail).all():
        return None
    has_speech_candidate |= bool(tail.any())
    if silent_start is not None and not finish_silence(frames):
        return None
    if not has_speech_candidate or len(edges) == 1 or n - edges[-1] > MAX_SPAN:
        return None
    edges.append(n)
    return list(zip(edges, edges[1:]))
