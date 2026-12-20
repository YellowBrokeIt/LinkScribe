"""Paired native frontend screen on retained licensed English/Greek speech."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import wave

import numpy as np

from smoke_real_asr_quality import checkpoint, sha256, word_edits

ROOT = Path(__file__).resolve().parents[1]
RETAINED = ROOT / 'docs/large-v3-hosted-results-2026-11-28/artifact'
FIXTURES = ROOT / 'docs/asr-2026-11-26/fixtures.json'
RATE, SEED, BLOCK_FRAMES = 16000, 173, 4096
LIMIT = 6144 * 1024**2


def digest(samples):
    return hashlib.sha256(samples.tobytes()).hexdigest()


def prepare(work):
    work.mkdir(parents=True, exist_ok=True)
    fixtures = json.loads(FIXTURES.read_text(encoding='utf-8'))
    retained = json.loads((RETAINED / 'input-preparation.json').read_text(encoding='utf-8'))
    cases = {entry['id']: entry for entry in retained['cases']}
    assert len(cases) == len(fixtures['cases']) == 8
    report = {}
    for language in ('en', 'el'):
        selected = [entry for entry in fixtures['cases'] if entry['language'] == language]
        pieces, references, clips = [], [], []
        offset = 0
        for scale in (1.0, 0.1):
            for entry in selected:
                case = cases[entry['id']]
                path = RETAINED / 'inputs' / (entry['id'] + '.npy')
                assert sha256(path) == case['array_sha256']
                audio = np.load(path, allow_pickle=False)
                assert audio.dtype == np.float32 and audio.shape == (case['sample_count'],)
                assert digest(audio) == case['pcm_sha256'] and np.isfinite(audio).all()
                pcm = np.clip(np.rint(audio * (32768 * scale)), -32768, 32767).astype('<i2')
                pieces.extend((pcm, np.zeros(2 * RATE, dtype='<i2')))
                references.append(entry['reference'])
                clips.append({'id': entry['id'], 'scale': scale, 'start_sample': offset,
                              'end_sample': offset + len(pcm), 'pcm_sha256': digest(pcm)})
                offset += len(pcm) + 2 * RATE
        pcm = np.concatenate(pieces)
        assert len(pcm) > BLOCK_FRAMES * 160 and len(pcm) == offset
        path = work / (language + '.wav')
        with path.open('xb') as stream, wave.open(stream, 'wb') as writer:
            writer.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            writer.writeframes(pcm.tobytes())
        report[language] = {'sha256': sha256(path), 'samples': len(pcm),
                            'decoded_sha256': digest(pcm.astype(np.float32) / 32768),
                            'clips': clips, 'reference': ' '.join(references)}
    checkpoint(work / 'inputs.json', report)
    return report


def run(work, output, variant):
    import os
    import resource
    import ctranslate2
    import app
    assert os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('LINKSCRIBE_DEVICE') == 'cpu'
    manifest = json.loads((work / 'inputs.json').read_text(encoding='utf-8'))
    model = app._whisper_model('small')
    assert isinstance(model.feature_extractor, app._BoundedWhisperFrontend)
    if variant == 'baseline':
        model.feature_extractor = model.feature_extractor._base
    else:
        # Exercise the production block size and full waveform on modest inputs;
        # only this isolated test lowers the production activation threshold.
        app._BOUNDED_MEL_MIN_SAMPLES = 1
    decode, mel = app._decode_bounded_audio, app._bounded_whisper_mel
    decoded, bounded = [], []

    def observed_decode(*args, **kwargs):
        audio = decode(*args, **kwargs)
        decoded.append({'samples': len(audio), 'sha256': digest(audio)})
        return audio

    def observed_mel(extractor, audio, padding=160, **kwargs):
        result = mel(extractor, audio, padding, **kwargs)
        bounded.append({'input_sha256': digest(audio), 'frames': result.shape[1]})
        return result

    app._decode_bounded_audio, app._bounded_whisper_mel = observed_decode, observed_mel
    report = {'variant': variant, 'seed': SEED, 'app_sha256': sha256(ROOT / 'app.py'), 'cases': {}}
    for language, spec in manifest.items():
        path = work / (language + '.wav')
        assert sha256(path) == spec['sha256']
        decoded.clear(); bounded.clear()
        ctranslate2.set_random_seed(SEED)
        start = time.monotonic()
        result = app._recognize(path, 'auto', 'small')
        elapsed = time.monotonic() - start
        assert decoded == [{'samples': spec['samples'], 'sha256': spec['decoded_sha256']}]
        assert (not bounded if variant == 'baseline' else
                len(bounded) == 1 and bounded[0]['input_sha256'] == spec['decoded_sha256']
                and bounded[0]['frames'] > BLOCK_FRAMES)
        report['cases'][language] = {'source_sha256': spec['sha256'], 'decoded': decoded[:],
            'bounded': bounded[:], 'elapsed_seconds': elapsed, 'language': result.language,
            'segments': result.segments, 'warnings': result.warnings, 'provenance': result.asr_provenance,
            'word_edits': word_edits(spec['reference'], ' '.join(s['text'] for s in result.segments))}
        report['peak_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        checkpoint(output, report)


def compare(a, b):
    passed = (a['variant'] == 'baseline' and b['variant'] == 'candidate' and
              a['seed'] == b['seed'] == SEED and a['app_sha256'] == b['app_sha256'] and
              set(a['cases']) == set(b['cases']) == {'en', 'el'} and
              all(0 < x['peak_rss_bytes'] <= LIMIT for x in (a, b)))
    details = {}
    for language in ('en', 'el'):
        x, y = a['cases'].get(language, {}), b['cases'].get(language, {})
        same = bool(x.get('segments')) and all(x.get(k) == y.get(k) for k in
            ('source_sha256', 'decoded', 'segments', 'warnings', 'provenance', 'word_edits'))
        good = (same and x.get('language') == y.get('language') == language and
                x.get('warnings') == [] and x.get('bounded') == [] and len(y.get('bounded', [])) == 1 and
                y['bounded'][0]['frames'] > BLOCK_FRAMES and
                y['bounded'][0]['input_sha256'] == y['decoded'][0]['sha256'])
        details[language] = {'identical_public_segments_and_diagnostics': same, 'passed': good}
        passed = passed and good
    return {'screen_pass': bool(passed), 'cases': details,
            'scope': 'exposed read-speech frontend parity, not accuracy or long-recording qualification'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'baseline', 'candidate', 'compare'))
    parser.add_argument('work', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.phase == 'prepare':
        prepare(args.work)
    elif args.phase == 'compare':
        a, b = [json.loads((args.output / (name + '.json')).read_text(encoding='utf-8')) for name in ('baseline', 'candidate')]
        result = compare(a, b)
        checkpoint(args.output / 'comparison.json', result)
        return 0 if result['screen_pass'] else 1
    else:
        run(args.work, args.output / (args.phase + '.json'), args.phase)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
