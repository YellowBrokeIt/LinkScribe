"""Diagnostic-only native ASR omission isolation on exposed paired speech."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


RATE = 16000
VARIANTS = ('baseline', 'context_on', 'fixed_windows')


def windows(spec):
    """Partition ALL samples at known fixture gaps; never a production oracle."""
    clips = spec['clips']
    edges = [0]
    for left, right in zip(clips, clips[1:]):
        assert 0 < left['end_sample'] <= right['start_sample'] < spec['samples']
        edges.append((left['end_sample'] + right['start_sample']) // 2)
    edges.append(spec['samples'])
    assert all(0 < b - a <= 30 * RATE for a, b in zip(edges, edges[1:]))
    return ','.join(f'{sample / RATE:.6f}' for pair in zip(edges, edges[1:]) for sample in pair)


def fixed_windows(samples):
    """Cover the full input with deterministic 15-second windows; no fixture labels."""
    assert isinstance(samples, int) and samples > 0
    edges = list(range(0, samples, 15 * RATE)) + [samples]
    return ','.join(f'{sample / RATE:.6f}' for pair in zip(edges, edges[1:]) for sample in pair)


def variant_options(variant, samples, original):
    options = dict(original)
    assert options['vad_filter'] is False
    assert options['condition_on_previous_text'] is False
    if variant == 'context_on':
        options['condition_on_previous_text'] = True
    elif variant == 'fixed_windows':
        options['clip_timestamps'] = fixed_windows(samples)
    else:
        assert variant == 'baseline'
    return options


def summarize(reports):
    assert set(reports) == set(VARIANTS)
    base = reports['baseline']
    result = {}
    for name in VARIANTS:
        report = reports[name]
        assert report['experiment'] == name
        assert report['seed'] == base['seed'] and report['app_sha256'] == base['app_sha256']
        assert set(report['cases']) == set(base['cases']) == {'en', 'el'}
        assert set(report['controls']) == {'silence', 'noise'}
        result[name] = {'controls': report['controls'], 'cases': {}}
        for lang, case in report['cases'].items():
            original = base['cases'][lang]
            assert case['source_sha256'] == original['source_sha256'] and case['decoded'] == original['decoded']
            assert case['language'] == lang and case['bounded'] == original['bounded']
            result[name]['cases'][lang] = {k: case['word_edits'][k] for k in ('word_errors', 'deletions', 'insertions', 'substitutions')}
            result[name]['cases'][lang]['elapsed_seconds'] = case['elapsed_seconds']
    return {'diagnostic_only': True, 'variants': result}


def run(work, output, variant):
    import sys
    import wave
    import numpy as np
    import ctranslate2
    # Standalone scripts start with tests/, not the repository root, on sys.path.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import app
    from qa_bounded_mel_speech import run as paired_run, digest, SEED
    from smoke_real_asr_quality import checkpoint

    engine = app._whisper_model('small')
    native = engine.transcribe
    calls = []

    def observed(audio, **kwargs):
        key = digest(audio)
        kwargs = variant_options(variant, int(audio.shape[-1]), kwargs)
        segments, info = native(audio, **kwargs)
        event = {'audio_sha256': key, 'no_speech_threshold': kwargs['no_speech_threshold'],
                 'clip_timestamps': kwargs.get('clip_timestamps'),
                 'condition_on_previous_text': kwargs['condition_on_previous_text'], 'segments': []}
        calls.append(event)

        def observe_segments():
            try:
                for s in segments:
                    event['segments'].append({'start': s.start, 'end': s.end, 'seek': s.seek,
                        'no_speech_prob': s.no_speech_prob, 'avg_logprob': s.avg_logprob,
                        'text': s.text})
                    yield s
            finally:
                segments.close()
        return observe_segments(), info

    engine.transcribe = observed
    output.mkdir(parents=True, exist_ok=True)
    path = output / (variant + '.json')
    # All variants use the exact same bounded frontend and same paired inputs.
    paired_run(work, path, 'candidate')
    report = json.loads(path.read_text(encoding='utf-8'))
    report['experiment'] = variant
    report['controls'] = {}
    for name, pcm in [('silence', np.zeros(8 * RATE, dtype='<i2')),
                      ('noise', np.rint(np.random.default_rng(42).normal(0, 400, 8 * RATE)).astype('<i2'))]:
        wav = work / (name + '-' + variant + '.wav')
        with wave.open(str(wav), 'wb') as writer:
            writer.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            writer.writeframes(pcm.tobytes())
        ctranslate2.set_random_seed(SEED)
        try:
            outcome = app._recognize(wav, 'en', 'small')
            report['controls'][name] = {'segments': outcome.segments, 'warnings': outcome.warnings}
        except app.ReadableError as exc:
            report['controls'][name] = {'error': str(exc)}
    report['native_calls'] = calls
    checkpoint(path, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant', choices=(*VARIANTS, 'compare'))
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.variant == 'compare':
        from smoke_real_asr_quality import checkpoint
        reports = {v: json.loads((args.output / (v + '.json')).read_text(encoding='utf-8')) for v in VARIANTS}
        checkpoint(args.output / 'diagnostic.json', summarize(reports))
    else:
        run(args.work, args.output, args.variant)


if __name__ == '__main__':
    main()
