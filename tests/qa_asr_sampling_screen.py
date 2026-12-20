"""Isolated native sampling-fanout screen; never modifies production defaults."""
from __future__ import annotations

import argparse
import collections
import json
import inspect
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PREFIX_SECONDS = 180
SEED = 173


def word_errors(reference, observed):
    """Levenshtein distance, with separate substitutions/deletions/insertions."""
    previous = [(i, 0, 0, i) for i in range(len(observed) + 1)]
    for i, expected in enumerate(reference, 1):
        current = [(i, 0, i, 0)]
        for j, actual in enumerate(observed, 1):
            cost, sub, delete, insert = previous[j - 1]
            mismatch = int(expected != actual)
            cost_d, sub_d, delete_d, insert_d = previous[j]
            cost_i, sub_i, delete_i, insert_i = current[-1]
            current.append(min((cost + mismatch, sub + mismatch, delete, insert),
                               (cost_d + 1, sub_d, delete_d + 1, insert_d),
                               (cost_i + 1, sub_i, delete_i, insert_i + 1)))
        previous = current
    cost, sub, delete, insert = previous[-1]
    return {'errors': cost, 'substitutions': sub, 'deletions': delete,
            'insertions': insert, 'reference_words': len(reference)}


def fallback_counts(log):
    counts = collections.Counter(re.findall(
        r'Compression ratio threshold is not met with temperature ([0-9.]+)', log))
    return {'windows_started': log.count('Processing segment at '),
            'compression_failures': sum(counts.values()),
            'compression_by_temperature': dict(sorted(counts.items())),
            'log_probability_failures': log.count('Log probability threshold is not met')}


def prefix_plan(rate, marker_samples, filler_samples):
    start = 3 * rate + marker_samples
    if rate <= 0 or marker_samples <= 0 or filler_samples <= 0 or start >= PREFIX_SECONDS * rate:
        raise ValueError('Invalid generated speech lengths')
    repeats = (PREFIX_SECONDS * rate - start) // filler_samples
    if repeats < 1:
        raise ValueError('Prefix has no complete filler')
    return repeats, start + repeats * filler_samples


def prepare(work, evidence):
    from qa_long_upload import ANCHORS, FILLER, RATE, prepare as prepare_long, speech
    from smoke_real_asr_quality import checkpoint, sha256, normalized_words
    work.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    prefix = work / 'prefix.wav'
    if prefix.exists():
        raise FileExistsError(prefix)
    # Reconstruct the exact first ten-minute block of the failed fixture.
    # Slice only at a complete utterance boundary; do not make a new easy corpus.
    original = prepare_long(work / 'block', evidence / 'block', anchors=ANCHORS[:1])
    marker = 'The next archive topic is ' + ANCHORS[0] + '.'
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        scratch = Path(temporary)
        marker_samples = len(speech(marker, scratch)) // 2
        filler_samples = len(speech(FILLER, scratch)) // 2 + RATE
    repeats, samples = prefix_plan(RATE, marker_samples, filler_samples)
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-n', '-i', str(work / 'block/fixture.flac'),
                    '-af', f'atrim=end_sample={samples}', '-c:a', 'pcm_s16le', str(prefix)], check=True)
    with wave.open(str(prefix), 'rb') as audio:
        assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate(), audio.getnframes()) == (1, 2, RATE, samples)
    reference = normalized_words(' '.join([marker] + [FILLER] * repeats))
    checkpoint(evidence / 'prefix.json', {'seconds': samples / RATE, 'sha256': sha256(prefix),
               'repeats': repeats, 'reference': reference, 'block_sha256': original['sha256'],
               'marker': ANCHORS[0].split(), 'source': 'reconstructed generated fixture prefix'})


class SamplingProxy:
    def __init__(self, engine, best_of):
        self.engine, self.best_of = engine, best_of
        self.calls = []

    def transcribe(self, audio, **kwargs):
        if 'best_of' in kwargs:
            raise ValueError('Production now explicitly chooses sampling fanout; review screen')
        self.calls.append(dict(kwargs))
        if self.best_of is not None:
            kwargs['best_of'] = self.best_of
        return self.engine.transcribe(audio, **kwargs)


def run(work, evidence, variant):
    import resource
    import app
    import ctranslate2
    from qa_long_upload import scope, scope_pass
    from smoke_real_asr_quality import checkpoint, sha256, normalized_words
    manifest = json.loads((evidence / 'prefix.json').read_text())
    assert os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('LINKSCRIBE_DEVICE') == 'cpu'
    prefix = work / 'prefix.wav'
    assert sha256(prefix) == manifest['sha256']
    before = scope()
    app.DATA_DIR = work / 'scratch'
    app.DATA_DIR.mkdir(exist_ok=True)
    loader = app._whisper_model
    engine = loader('small')
    assert inspect.signature(engine.transcribe).parameters['best_of'].default == 5
    proxy = SamplingProxy(engine, None if variant == 'baseline' else 1)
    native = logging.getLogger('faster_whisper')
    native.setLevel(logging.DEBUG)
    log_path = evidence / f'{variant}.log'
    handler = logging.FileHandler(log_path, mode='x', encoding='utf-8')
    native.addHandler(handler)
    ctranslate2.set_random_seed(SEED)
    app._whisper_model = lambda size: proxy if size == 'small' else loader(size)
    started = time.monotonic()
    try:
        result = app._recognize(prefix, 'en', 'small')
        elapsed = time.monotonic() - started
    finally:
        app._whisper_model = loader
        native.removeHandler(handler)
        handler.close()
    after = scope()
    words = normalized_words(' '.join(s['text'] for s in result.segments))
    marker = manifest['marker']
    early = normalized_words(' '.join(s['text'] for s in result.segments if s['start'] < 10 and s['end'] > 0))
    marker_ok = any(early[i:i+len(marker)] == marker for i in range(len(early)))
    checkpoint(evidence / f'{variant}.json', {'variant': variant, 'elapsed_seconds': elapsed,
               'seed': SEED, 'best_of_override': proxy.best_of, 'production_calls': proxy.calls,
               'segments': result.segments, 'warnings': result.warnings, 'language': result.language,
               'word_errors': word_errors(manifest['reference'], words), 'marker_ok': marker_ok,
               'source_sha256': manifest['sha256'], 'scope_before': before, 'scope_after': after,
               'scope_pass': scope_pass(before, after), 'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
               'fallbacks': fallback_counts(log_path.read_text(encoding='utf-8'))})


def comparison(a, b):
    same = (a['source_sha256'] == b['source_sha256'] and a['seed'] == b['seed'] == SEED
            and a['production_calls'] == b['production_calls'] and len(a['production_calls']) == 1
            and a['best_of_override'] is None and b['best_of_override'] == 1
            and a['word_errors']['reference_words'] == b['word_errors']['reference_words'] > 0)
    improvement = 1 - b['elapsed_seconds'] / a['elapsed_seconds']
    accepted = (same and a['scope_pass'] and b['scope_pass'] and a['marker_ok'] and b['marker_ok']
                and a['language'] == b['language'] == 'en' and not a['warnings'] and not b['warnings']
                and 0 < a['peak_rss_bytes'] <= 6144 * 1024**2 and 0 < b['peak_rss_bytes'] <= 6144 * 1024**2
                and a['fallbacks']['compression_failures'] > 0 and improvement >= .15
                and b['word_errors']['errors'] <= a['word_errors']['errors']
                and b['word_errors']['deletions'] <= a['word_errors']['deletions'])
    return {'same_controlled_inputs': same, 'speedup_fraction': improvement,
            'screen_pass': accepted, 'scope': 'one generated prefix; not release approval'}


def compare(evidence):
    from smoke_real_asr_quality import checkpoint
    a, b = [json.loads((evidence / f'{name}.json').read_text()) for name in ('baseline', 'candidate')]
    result = comparison(a, b)
    checkpoint(evidence / 'comparison.json', result)
    return 0 if result['screen_pass'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'baseline', 'candidate', 'compare'))
    parser.add_argument('work', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    if args.phase == 'prepare':
        prepare(args.work, args.evidence)
    elif args.phase == 'compare':
        return compare(args.evidence)
    else:
        run(args.work, args.evidence, args.phase)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
