"""Isolated repetition-penalty screen; no change to production defaults."""
from __future__ import annotations

import collections
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# Direct execution from tests/ under systemd does not include the repository root.
sys.path.insert(0, str(ROOT))

RATE = 16000
SEED = 173
FILLER = ('The community archive records ordinary conversations. People describe their work, '
          'remember their families, and explain how their neighborhood has changed over time.')
FIRST = 'The next archive topic is harbor lighthouse.'
LAST = 'The next archive topic is winter garden.'


def profile(messages):
    retries = collections.Counter()
    seeks = []
    for message in messages:
        match = re.search(r'Processing segment at (\d+):([0-5]\d)\.(\d{3})', message)
        if match:
            seeks.append(int(match[1]) * 60 + int(match[2]) + int(match[3]) / 1000)
        match = re.search(r'(Compression ratio|Log probability) threshold is not met with temperature (\d+\.\d+)', message)
        if match:
            retries[match[1] + ':' + match[2]] += 1
    return {'native_window_starts_seconds': seeks, 'threshold_failure_messages': dict(retries)}


def trial_options(kwargs, variant):
    if variant not in ('baseline', 'penalty'):
        raise ValueError('Unknown variant')
    if 'repetition_penalty' in kwargs:
        raise ValueError('Production already sets repetition penalty; inspect before running')
    return dict(kwargs, repetition_penalty=1.1) if variant == 'penalty' else dict(kwargs)


def spoken(text, work):
    engine = shutil.which('espeak-ng') or shutil.which('espeak')
    if engine is None:
        raise RuntimeError('No speech synthesis tool')
    path = work / 'spoken.wav'
    subprocess.run([engine, '-v', 'en', '-s', '150', '-w', str(path), text], check=True)
    pcm = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1',
                                   '-ar', str(RATE), '-f', 's16le', '-'])
    return np.frombuffer(pcm, dtype='<i2').copy()


def stress_pcm(work):
    # Deliberately shortened development stress, not the two-hour gate.
    parts = [np.zeros(3 * RATE, dtype='<i2'), spoken(FIRST, work)]
    filler = spoken(FILLER, work)
    for _ in range(6):
        parts.extend((filler, np.zeros(RATE, dtype='<i2')))
    parts.extend((spoken(LAST, work), np.zeros(2 * RATE, dtype='<i2')))
    return np.concatenate(parts), ' '.join([FIRST] + [FILLER] * 6 + [LAST])


def prepare(work):
    from qa_bounded_mel_speech import prepare as bilingual, digest
    from smoke_real_asr_quality import sha256, checkpoint
    manifest = bilingual(work)
    stress, reference = stress_pcm(work)
    rng = np.random.default_rng(SEED)
    for name, pcm, ref in [('stress', stress, reference),
                           ('silence', np.zeros(8 * RATE, dtype='<i2'), None),
                           ('noise', rng.integers(-3276, 3277, 8 * RATE, dtype=np.int16), None)]:
        path = work / (name + '.wav')
        with path.open('xb') as stream, wave.open(stream, 'wb') as writer:
            writer.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            writer.writeframes(pcm.astype('<i2').tobytes())
        manifest[name] = {'sha256': sha256(path), 'samples': len(pcm),
                          'decoded_sha256': digest(pcm.astype(np.float32) / 32768), 'reference': ref}
    checkpoint(work / 'inputs.json', manifest)


def worker_imports():
    import resource
    import ctranslate2
    import app
    from qa_bounded_mel_speech import digest
    from smoke_real_asr_quality import sha256, checkpoint, word_edits
    if Path(app.__file__).resolve() != ROOT / 'app.py':
        raise RuntimeError('Worker imported an unexpected application module')
    for name in ('_whisper_model', '_decode_bounded_audio', '_recognize', 'ReadableError'):
        if not callable(getattr(app, name, None)):
            raise RuntimeError(f'Worker application is missing {name}')
    return resource, ctranslate2, app, digest, sha256, checkpoint, word_edits


def run(work, output, variant):
    resource, ctranslate2, app, digest, sha256, checkpoint, word_edits = worker_imports()
    assert os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('LINKSCRIBE_DEVICE') == 'cpu'
    manifest = json.loads((work / 'inputs.json').read_text(encoding='utf-8'))
    engine = app._whisper_model('small')
    transcribe, decode = engine.transcribe, app._decode_bounded_audio
    messages, decoded, calls = [], [], []

    class Capture(logging.Handler):
        def emit(self, record):
            messages.append(record.getMessage())

    logger = logging.getLogger('faster_whisper')
    logger.setLevel(logging.DEBUG)
    logger.addHandler(Capture())

    def observed_transcribe(audio, **kwargs):
        options = trial_options(kwargs, variant)
        calls.append(options)
        return transcribe(audio, **options)

    def observed_decode(*args, **kwargs):
        audio = decode(*args, **kwargs)
        decoded.append({'samples': len(audio), 'sha256': digest(audio)})
        return audio

    engine.transcribe, app._decode_bounded_audio = observed_transcribe, observed_decode
    report = {'variant': variant, 'seed': SEED, 'cases': {}, 'semantic_quality': 'unreviewed'}
    for name in ('stress', 'en', 'el', 'silence', 'noise'):
        spec = manifest[name]
        path = work / (name + '.wav')
        assert sha256(path) == spec['sha256']
        messages.clear(); decoded.clear(); calls.clear()
        ctranslate2.set_random_seed(SEED)
        start = time.monotonic()
        case = {'source_sha256': spec['sha256']}
        try:
            result = app._recognize(path, 'en' if name == 'stress' else 'auto', 'small')
            case.update(segments=result.segments, language=result.language, warnings=result.warnings)
            if spec['reference'] is not None:
                case['word_edits'] = word_edits(spec['reference'], ' '.join(s['text'] for s in result.segments))
        except app.ReadableError as exc:
            case['error'] = str(exc)
        assert decoded == [{'samples': spec['samples'], 'sha256': spec['decoded_sha256']}]
        case.update(decoded=decoded[:], calls=calls[:], elapsed_seconds=time.monotonic()-start,
                    profile=profile(messages), native_messages=messages[:])
        report['cases'][name] = case
        report['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        checkpoint(output, report)
    # Always retain actual output, but do not call failed speech/noise cases successful.
    return int(any('word_edits' not in report['cases'][k] for k in ('stress', 'en', 'el')) or
               any('No spoken words were detected' not in report['cases'][k].get('error', '') for k in ('silence', 'noise')))


if __name__ == '__main__':
    if sys.argv[1:] == ['preflight']:
        worker_imports()
        print('Native worker imports verified from checkout')
        raise SystemExit(0)
    phase, work, *rest = sys.argv[1:]
    if phase == 'prepare':
        prepare(Path(work))
    else:
        raise SystemExit(run(Path(work), Path(rest[0]), phase))
