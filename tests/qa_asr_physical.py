"""Diagnostic: physically isolate PCM windows without using reference boundaries."""
from dataclasses import replace
import argparse
import json
from pathlib import Path
import sys
import time
import wave

import numpy as np

RATE = 16000
FRAME = RATE // 50
MIN_GAP = RATE * 3 // 5
MIN_WINDOW = 3 * RATE
MAX_WINDOW = 30 * RATE


def partition(audio):
    """Split at sustained digital silence or 30 s; cover every sample exactly."""
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Expected finite mono PCM')
    n = len(audio)
    frames = n // FRAME
    silent = ~np.any(audio[:frames * FRAME].reshape(frames, FRAME), axis=1)
    changes = (np.flatnonzero(np.diff(np.r_[False, silent, False])) * FRAME).tolist()
    candidates = [(a + b) // 2 for a, b in zip(changes[::2], changes[1::2])
                  if b - a >= MIN_GAP]
    edges = [0]
    for target in [*candidates, n]:
        if target != n and (target - edges[-1] < MIN_WINDOW or n - target < MIN_WINDOW):
            continue
        while target - edges[-1] > MAX_WINDOW:
            edges.append(edges[-1] + MAX_WINDOW)
        if target > edges[-1]:
            edges.append(target)
    return list(zip(edges, edges[1:]))


def split_native(native, audio, kwargs, events, bound, digest):
    """One native call per physical slice; retain every slice and raw hypothesis."""
    spans = partition(audio)
    first_a, first_b = spans[0]
    first, info = native(audio[first_a:first_b], **kwargs)

    def generate():
        for i, (a, b) in enumerate(spans):
            options = dict(kwargs)
            if options.get('language') is None:
                options['language'] = info.language
            segments = first if i == 0 else native(audio[a:b], **options)[0]
            event = {'start_sample': a, 'end_sample': b,
                     'sha256': digest(audio[a:b]), 'segments': []}
            events.append(event)
            try:
                for segment in segments:
                    event['segments'].append({'start': float(segment.start), 'end': float(segment.end),
                                              'seek': int(segment.seek), 'text': segment.text})
                    start, end = bound(segment.start, segment.end, (b-a)/RATE)
                    yield replace(segment, start=start+a/RATE, end=end+a/RATE)
            finally:
                segments.close()
    return generate(), info


def run(work, output, variant, model_size='small'):
    import resource
    import ctranslate2
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import app
    from qa_bounded_mel_speech import digest, SEED
    from smoke_real_asr_quality import checkpoint, sha256, word_edits

    model = app._whisper_model(model_size)
    original = model.transcribe
    original_decode = app._decode_bounded_audio
    events, decoded = [], []

    def observed_decode(*args, **kwargs):
        audio = original_decode(*args, **kwargs)
        decoded.append({'samples': len(audio), 'sha256': digest(audio)})
        return audio

    def observed(audio, **kwargs):
        assert kwargs['vad_filter'] is False and kwargs['condition_on_previous_text'] is False
        if variant == 'physical':
            return split_native(original, audio, kwargs, events, app._bounded_asr_interval, digest)
        return original(audio, **kwargs)

    app._decode_bounded_audio = observed_decode
    model.transcribe = observed
    report = {'variant': variant, 'model_size': model_size, 'seed': SEED, 'cases': {}, 'controls': {}}
    path = output / (variant + '.json')
    for lang, spec in json.loads((work / 'inputs.json').read_text()).items():
        wav = work / (lang + '.wav')
        assert sha256(wav) == spec['sha256']
        decoded.clear(); events.clear()
        ctranslate2.set_random_seed(SEED)
        start = time.monotonic()
        try:
            outcome = app._recognize(wav, 'auto', model_size)
        except Exception as exc:
            report['cases'][lang] = {'error': str(exc), 'decoded': decoded[:],
                'source_sha256': spec['sha256'], 'native_windows': events[:]}
            checkpoint(path, report)
            continue
        assert decoded == [{'samples': spec['samples'], 'sha256': spec['decoded_sha256']}]
        if variant == 'physical':
            assert events and events[0]['start_sample'] == 0 and events[-1]['end_sample'] == spec['samples']
            assert all(x['end_sample'] == y['start_sample'] for x, y in zip(events, events[1:]))
        report['cases'][lang] = {'decoded': decoded[:], 'source_sha256': spec['sha256'],
            'elapsed_seconds': time.monotonic()-start, 'language': outcome.language,
            'segments': outcome.segments, 'native_windows': events[:],
            'word_edits': word_edits(spec['reference'], ' '.join(s['text'] for s in outcome.segments))}
        report['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        checkpoint(path, report)
    for name, pcm in [('silence', np.zeros(8*RATE, dtype='<i2')),
                      ('noise', np.rint(np.random.default_rng(42).normal(0, 400, 8*RATE)).astype('<i2'))]:
        wav = work / (name + '-' + variant + '.wav')
        with wave.open(str(wav), 'wb') as writer:
            writer.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            writer.writeframes(pcm.tobytes())
        decoded.clear(); events.clear()
        ctranslate2.set_random_seed(SEED)
        try:
            result = app._recognize(wav, 'en', model_size)
            report['controls'][name] = {'segments': result.segments}
        except app.ReadableError as exc:
            report['controls'][name] = {'error': str(exc)}
        report['controls'][name]['native_windows'] = events[:]
        report['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        checkpoint(path, report)
    if any('error' in case for case in report['cases'].values()):
        raise SystemExit(1)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('variant', choices=('baseline', 'physical'))
    p.add_argument('work', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--model', choices=('small', 'large-v3'), default='small')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run(args.work, args.output, args.variant, args.model)
