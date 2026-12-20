"""Requalify best_of=3 against the retained longer fanout=1 failure; QA only."""
from __future__ import annotations

import collections
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import unicodedata
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RATE = 16000
SEED = 173
CAP = 7838314496
RSS_CAP = 6144 * 1024**2
PREFIX_SHA = '5fb0a192d7a1afa42efac06704d9a162b8fd914f2b797813f8da45de15dd2304'
BLOCK_SHA = '70465b92e978f5100ea49947ceb8263ffb32d8dabde8bfd786603b78ea4f0927'
FIRST = 'The next archive topic is harbor lighthouse.'
FILLER = ('The community archive records ordinary conversations. People describe their work, '
          'remember their families, and explain how their neighborhood has changed over time.')
LIMITS = {'errors': 3, 'substitutions': 2, 'deletions': 1, 'insertions': 0}


def words(text):
    text = unicodedata.normalize('NFKC', text).casefold()
    return ''.join(c for c in text if unicodedata.category(c)[0] not in {'P', 'S'}).split()


def word_errors(reference, observed):
    # Same deterministic alignment and tie-breaking as the original prefix screen.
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
    return dict(errors=cost, substitutions=sub, deletions=delete, insertions=insert,
                reference_words=len(reference))


def prefix_plan(marker_samples, filler_samples):
    if marker_samples <= 0 or filler_samples <= 0:
        raise ValueError('Invalid generated speech lengths')
    repeats = (180 * RATE - 3 * RATE - marker_samples) // filler_samples
    if repeats < 1:
        raise ValueError('No complete filler')
    return repeats, 3 * RATE + marker_samples + repeats * filler_samples


def prepare(work, evidence):
    import numpy as np
    from qa_asr_retry_pressure import spoken
    from smoke_real_asr_quality import sha256, checkpoint
    work.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    # Reconstruct the old first 600-second block, then use its exact FLAC/WAV trim.
    filler = spoken(FILLER, work).astype('<i2').tobytes() + bytes(RATE * 2)
    marker = spoken(FIRST, work).astype('<i2').tobytes()
    repeats, samples = prefix_plan(len(marker)//2, len(filler)//2)
    full = work / 'full.wav'
    block, prefix = work / 'fixture.flac', work / 'prefix.wav'
    with full.open('xb') as stream, wave.open(stream, 'wb') as audio:
        audio.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        audio.writeframesraw(bytes(3 * RATE * 2))
        audio.writeframesraw(marker)
        position = 3 * RATE + len(marker)//2
        while position + len(filler)//2 <= 588 * RATE:
            audio.writeframesraw(filler)
            position += len(filler)//2
        audio.writeframesraw(bytes((588 * RATE - position) * 2))
        audio.writeframesraw(marker)
        tail = 600 * RATE - 588 * RATE - len(marker)//2
        if tail < 0:
            raise ValueError('Marker crosses block boundary')
        audio.writeframesraw(bytes(tail * 2))
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-n', '-i', str(full),
                    '-c:a', 'flac', str(block)], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-n', '-i', str(block),
                    '-af', f'atrim=end_sample={samples}', '-c:a', 'pcm_s16le', str(prefix)], check=True)
    with wave.open(str(prefix), 'rb') as audio:
        assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate(), audio.getnframes()) == (1, 2, RATE, samples)
        pcm = np.frombuffer(audio.readframes(samples), dtype='<i2').astype(np.float32) / 32768
    from qa_bounded_mel_speech import digest
    manifest = dict(seconds=samples/RATE, samples=samples, sha256=sha256(prefix),
                    decoded_sha256=digest(pcm), block_sha256=sha256(block), repeats=repeats,
                    reference=words(' '.join([FIRST] + [FILLER] * repeats)), marker=['harbor', 'lighthouse'])
    manifest['historical_input_match'] = manifest['sha256'] == PREFIX_SHA
    manifest['historical_block_match'] = manifest['block_sha256'] == BLOCK_SHA
    checkpoint(evidence / 'prefix.json', manifest)
    return manifest


def scope(root=Path('/sys/fs/cgroup'), membership=Path('/proc/self/cgroup')):
    lines = [line[3:] for line in membership.read_text().splitlines() if line.startswith('0::')]
    if len(lines) != 1 or not lines[0].startswith('/') or '..' in lines[0].split('/'):
        raise ValueError('Expected safe unified cgroup membership')
    leaf = root / lines[0].lstrip('/')
    entries = [line.split() for line in (leaf / 'memory.events').read_text().splitlines()]
    events = dict(entries)
    if len(entries) != len(events) or not {'max', 'oom', 'oom_kill'} <= events.keys():
        raise ValueError('Missing memory event counters')
    quota, period = map(int, (leaf / 'cpu.max').read_text().split())
    return dict(group=lines[0], limit=int((leaf / 'memory.max').read_text()),
                swap_limit=int((leaf / 'memory.swap.max').read_text()),
                peak=int((leaf / 'memory.peak').read_text()),
                events={k: int(v) for k,v in events.items()}, quota=quota, period=period)


def scope_pass(a, b):
    return (a['group'] == b['group'] and a['limit'] == b['limit'] == CAP
            and a['swap_limit'] == b['swap_limit'] == 0
            and a['period'] > 0 and b['period'] > 0
            and a['quota'] == 4*a['period'] and b['quota'] == 4*b['period']
            and 0 < a['peak'] <= b['peak'] <= CAP
            and a['events'].keys() == b['events'].keys()
            and all(b['events'][k] >= v >= 0 for k,v in a['events'].items())
            and all(b['events'][k] == a['events'][k] == 0 for k in ('max','oom','oom_kill')))


def summarize(segments, manifest):
    previous = 0.0
    for s in segments:
        start, end = s['start'], s['end']
        if not (math.isfinite(start) and math.isfinite(end) and previous <= start < end <= manifest['seconds'] + 0.000001
                and isinstance(s['text'], str) and s['text'].strip()):
            raise ValueError('Invalid native segment')
        previous = end
    if not segments:
        raise ValueError('Missing speech output')
    early = words(' '.join(s['text'] for s in segments if s['start'] < 10 and s['end'] > 0))
    marker = manifest['marker']
    return (word_errors(manifest['reference'], words(' '.join(s['text'] for s in segments))),
            any(early[i:i+len(marker)] == marker for i in range(len(early))))


def compare(a, b, m):
    errors = []
    if not (m['sha256'] == PREFIX_SHA and m['historical_input_match'] is True
            and m['samples'] == 2729273 and m['seconds'] == m['samples']/RATE
            and m['repeats'] == 14 and m['reference'] == words(' '.join([FIRST] + [FILLER]*14))
            and m['marker'] == ['harbor','lighthouse']):
        errors.append('Historical prefix not reproduced exactly')
    if not (a['variant'] == 'baseline' and b['variant'] == 'fanout3'
            and a['seed'] == b['seed'] == SEED and a['source_sha256'] == b['source_sha256'] == m['sha256']
            and a['decoded'] == b['decoded'] == [{'samples': m['samples'], 'sha256': m['decoded_sha256']}]
            and a['production_calls'] == b['production_calls'] and len(a['production_calls']) == 1
            and 'best_of' not in a['production_calls'][0] and a['calls'] == a['production_calls']
            and b['calls'] == [dict(a['production_calls'][0], best_of=3)]):
        raise ValueError('Not a controlled pair')
    for r in (a,b):
        measured, marker = summarize(r['segments'],m)
        if r['word_errors'] != measured or r['marker_ok'] != marker:
            raise ValueError('Recorded metrics do not match native segments')
        if not (marker and r['language'] == 'en' and not r['warnings']):
            errors.append(r['variant'] + ': marker, language or warnings')
        if not (scope_pass(r['scope_before'],r['scope_after']) and 0 < r['peak_rss_bytes'] <= RSS_CAP):
            errors.append(r['variant'] + ': resource scope')
        if not math.isfinite(r['elapsed_seconds']) or r['elapsed_seconds'] <= 0:
            raise ValueError('Invalid elapsed time')
    if a['scope_before']['group'] == b['scope_before']['group']:
        errors.append('Workers not in separate scopes')
    for k,v in LIMITS.items():
        if b['word_errors'][k] > min(v,a['word_errors'][k]):
            errors.append(k + ': fidelity regression')
    speedup = 1 - b['elapsed_seconds']/a['elapsed_seconds']
    if speedup < .15 or a['compression_failures'] <= 0:
        errors.append('Original fallback pressure or speed criterion failed')
    return dict(screen_pass=not errors, failures=errors, speedup_fraction=speedup,
                errors={r['variant']:r['word_errors'] for r in (a,b)},
                semantic_quality='unreviewed', release_approval=False)


def run(work, evidence, variant):
    from qa_asr_retry_pressure import worker_imports, profile
    resource, ct, app, digest, sha256, checkpoint, _ = worker_imports()
    assert variant in ('baseline','fanout3')
    assert os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('LINKSCRIBE_DEVICE') == 'cpu'
    m = json.loads((evidence/'prefix.json').read_text(encoding='utf-8'))
    path = work/'prefix.wav'
    assert sha256(path) == m['sha256']
    before = scope()
    engine = app._whisper_model('small')
    original, decode = engine.transcribe, app._decode_bounded_audio
    import inspect
    assert inspect.signature(original).parameters['best_of'].default == 5
    calls, production, decoded, messages = [], [], [], []
    class Capture(logging.Handler):
        def emit(self, record):
            messages.append(record.getMessage())
    logger = logging.getLogger('faster_whisper')
    handler = Capture()
    logger.setLevel(logging.DEBUG)
    logger.addHandler(handler)
    def observed(audio, **kwargs):
        if 'best_of' in kwargs:
            raise ValueError('Production changed sampling options')
        production.append(dict(kwargs))
        options = dict(kwargs, best_of=3) if variant == 'fanout3' else dict(kwargs)
        calls.append(options)
        return original(audio, **options)
    def observed_decode(*args, **kwargs):
        audio = decode(*args, **kwargs)
        decoded.append(dict(samples=len(audio), sha256=digest(audio)))
        return audio
    engine.transcribe, app._decode_bounded_audio = observed, observed_decode
    ct.set_random_seed(SEED)
    start = time.monotonic()
    try:
        result = app._recognize(path, 'en', 'small')
        elapsed = time.monotonic() - start
    finally:
        engine.transcribe, app._decode_bounded_audio = original, decode
        logger.removeHandler(handler)
    after = scope()
    edits, marker = summarize(result.segments,m)
    checkpoint(evidence/(variant+'.json'), dict(variant=variant, seed=SEED, source_sha256=m['sha256'],
        decoded=decoded, production_calls=production, calls=calls, segments=result.segments,
        warnings=result.warnings, language=result.language, elapsed_seconds=elapsed, word_errors=edits,
        marker_ok=marker, scope_before=before, scope_after=after,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        compression_failures=sum(v for k,v in profile(messages)['threshold_failure_messages'].items() if k.startswith('Compression ratio:')),
        native_messages=messages))


def main(argv):
    if argv == ['preflight']:
        from qa_asr_retry_pressure import worker_imports
        worker_imports()
        return 0
    phase, work, evidence = argv
    work, evidence = Path(work), Path(evidence)
    if phase == 'prepare':
        prepare(work,evidence)
    elif phase == 'compare':
        from smoke_real_asr_quality import checkpoint
        load = lambda name: json.loads((evidence/(name+'.json')).read_text(encoding='utf-8'))
        result = compare(load('baseline'),load('fanout3'),load('prefix'))
        checkpoint(evidence/'comparison.json',result)
        print(json.dumps(result))
        return int(not result['screen_pass'])
    else:
        run(work,evidence,phase)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
