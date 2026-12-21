"""Experimental ordinary ASR adapter; never enable implicitly in production."""
from dataclasses import replace

from asr_safe_windows import RATE, safe_windows

# Exactly the current ordinary recognition call contract. Context, alternate
# tasks and word alignment must use the unchanged complete-array path.
OPTIONS = frozenset(('language', 'beam_size', 'vad_filter', 'no_speech_threshold',
                     'condition_on_previous_text', 'word_timestamps'))


def recognition_windows(audio, options, *, speaker_timing=False, timestamp_retry=False):
    if set(options) != OPTIONS or any(options[k] is not False for k in
            ('vad_filter', 'condition_on_previous_text', 'word_timestamps')):
        return None
    return safe_windows(audio, options['language'], speaker_timing=speaker_timing,
                        timestamp_retry=timestamp_retry)


def transcribe_windows(native, audio, options, *, bound, speaker_timing=False,
                       timestamp_retry=False, window_transform=None):
    """Return a native iterator/info pair, using original PCM on fallback.

    Callers must consume or close the iterator, as with the native API. No
    per-window text filtering, retries, model setting changes or word alignment.
    A failure propagates through the application's original error path.
    """
    spans = recognition_windows(audio, options, speaker_timing=speaker_timing,
                                timestamp_retry=timestamp_retry)
    if spans is not None and window_transform is not None:
        spans = window_transform(spans)
    if spans is None:
        return native(audio, **options)

    first, info = native(audio[slice(*spans[0])], **options)

    def generate():
        current = first
        try:
            # Prime the cleanup scope without consuming a native hypothesis.
            yield None
            for i, (a, b) in enumerate(spans):
                if i:
                    current, later_info = native(audio[a:b], **options)
                    if later_info.language not in (None, '', options['language']):
                        raise ValueError('Native window returned a different language')
                elif info.language not in (None, '', options['language']):
                    raise ValueError('Native window returned a different language')
                for segment in current:
                    # Reject or clamp in the local physical clock first; never
                    # let a segment spill into the next window. The application
                    # still validates every projected segment in the full clock.
                    start, end = bound(segment.start, segment.end, (b-a)/RATE)
                    yield replace(segment, start=start+a/RATE, end=end+a/RATE)
                done, current = current, None
                close = getattr(done, 'close', None)
                if callable(close):
                    close()
        finally:
            close = getattr(current, 'close', None)
            if callable(close):
                try:
                    close()
                except Exception:
                    # Preserve the original native/validation failure.
                    pass

    projected = generate()
    next(projected)
    return projected, info
