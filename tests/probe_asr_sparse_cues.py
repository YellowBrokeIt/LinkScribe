"""Isolated bounded re-recognition of sparse cues; never edit a transcript."""
from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import tempfile

RATE = 16000
LIMIT = 3
CONTEXT = 2 * RATE
RECORD_SHA = '15488452b9c334acc7dde1e030fc9244e1ef595fd7875768dba937ef2047e3e5'
APP_SHA = '253e45f0258a5fcb14792f3a465bbfb1b4edcb05800dc35f63f2a76eaf981822'


def valid_rows(rows, duration):
    previous = -1
    if not isinstance(rows, list) or not 0 < len(rows) <= 30000:
        return False
    for row in rows:
        if not isinstance(row, dict):
            return False
        a, b, text = row.get('start'), row.get('end'), row.get('text')
        if (not all(type(v) in (float, int) and math.isfinite(v) for v in (a, b))
                or not 0 <= a < b <= duration or a < previous
                or not isinstance(text, str) or not text.strip() or len(text) > 25000):
            return False
        previous = a
    return True


def select_windows(rows, samples):
    """Use only admitted cue timing and token density, not evaluation anchors."""
    if type(samples) is not int or not 0 < samples <= 7200 * RATE or not valid_rows(rows, samples / RATE):
        raise ValueError('Invalid baseline')
    candidates = []
    for i, row in enumerate(rows):
        a, b = row['start'], row['end']
        duration = b - a
        words = len(row['text'].split())
        if 8 <= duration <= 24 and duration >= words:
            lo = max(0, math.floor(a * RATE) - CONTEXT)
            hi = min(samples, math.ceil(b * RATE) + CONTEXT)
            candidates.append((duration / words, i, lo, hi))
    windows = []
    for _, i, lo, hi in sorted(candidates, key=lambda x: (-x[0], x[1])):
        if any(lo < w['stop'] and hi > w['start'] for w in windows):
            continue
        windows.append(dict(index=i, start=lo, stop=hi))
        if len(windows) == LIMIT:
            break
    return windows


def propose(rows, window, result, language):
    """A timing-only proposal, requiring unique literal agreement and contraction."""
    original = rows[window['index']]
    local = result.get('segments')
    length = (window['stop'] - window['start']) / RATE
    offset = window['start'] / RATE
    if result.get('status') != 'accepted' or result.get('language') != language or not valid_rows(local, length):
        return None
    matching = [r for r in local if r['text'] == original['text']]
    if len(matching) != 1:
        return None
    match = matching[0]
    # Reject ambiguous overlapping native cues and crop-edge truncation.
    if (match['start'] < .2 or match['end'] > length - .2 or
            any(r is not match and r['start'] < match['end'] and r['end'] > match['start'] for r in local)):
        return None
    a, b = round(offset + match['start'], 3), round(offset + match['end'], 3)
    if not original['start'] <= a < b <= original['end']:
        return None
    if window['index'] + 1 < len(rows) and a > rows[window['index'] + 1]['start']:
        return None
    if original['end'] - original['start'] - (b - a) < .5:
        return None
    return {**original, 'start': a, 'end': b}


def anchors(rows, frozen):
    return {name: bool(re.search(pattern, frozen.normalize(' '.join(
        r['text'] for r in rows if lo <= r['start'] <= r['end'] <= hi))))
        for name, lo, hi, pattern in frozen.ANCHORS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--word-timestamps', action='store_true')
    parser.add_argument('--adjacent-pairs', action='store_true')
    args = parser.parse_args()
    if args.adjacent_pairs and not args.word_timestamps:
        parser.error('--adjacent-pairs requires --word-timestamps')
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=False)
    target = args.output / 'comparison.json'
    report = {'complete': False, 'semantic_quality': 'unreviewed', 'production_changed': False,
              'reference_supplied_to_decoder': False, 'crops': [], 'model_events': [],
              'word_timestamp_experiment': args.word_timestamps,
              'adjacent_pair_experiment': args.adjacent_pairs}

    def save():
        temp = target.with_suffix('.tmp')
        temp.write_text(json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False) + '\n')
        temp.replace(target)

    save()
    try:
        from sparse_word_evidence import project_word_evidence
        from sparse_pair_recovery import extend_windows, propose_pair
        import check_asr_dailymotion_tail_followup as frozen
        import smoke_real_links as observer
        from probe_asr_temperature_followup import run_arm, SEED, VERSIONS
        import resource
        import numpy as np
        import ctranslate2
        import app
        import library
        assert Path(app.__file__).resolve() == root / 'app.py'
        assert observer.digest(root / 'app.py') == APP_SHA
        assert observer.digest(args.record) == RECORD_SHA
        baseline = json.loads(args.record.read_text())
        assert baseline['source'] == frozen.URL and baseline['method'] == 'local_audio_ai'
        rows = baseline['segments']
        language = baseline['language']
        report['source_hashes'] = observer.source_hashes()
        report['versions'] = {key: importlib.metadata.version(key) for key in VERSIONS}
        assert report['versions'] == VERSIONS
        report['baseline_sha256'] = RECORD_SHA
        report['baseline_anchors'] = anchors(rows, frozen)
        report['qa_seed'] = SEED
        report['baseline_segments'] = rows
        report['license'] = observer.FIXTURES[frozen.FIXTURE]
        os.environ['LINKSCRIBE_DEVICE'] = 'cpu'
        observer.observe_model_resolution(importlib.import_module('faster_whisper.transcribe'),
            lambda kind, **fields: (report['model_events'].append({'kind': kind, **fields}), save()),
            lambda: 'sparse-cue-comparison')
        with tempfile.TemporaryDirectory(prefix='linkscr-sparse-') as temp:
            app.DATA_DIR = Path(temp) / 'jobs'
            library.DB_FILE = Path(temp) / 'library.sqlite3'
            source = app.parse_source(frozen.URL)
            job = app._new_job(source.url)
            media, _ = app._download_source_audio(job.id, source)
            audio = app._decode_bounded_audio(str(media), sampling_rate=RATE)
            identity = observer.array_evidence(audio)
            report['media_sha256'] = observer.digest(media)
            report['pcm'] = identity
            save()
            assert report['media_sha256'] == frozen.AUDIO_SHA256
            assert identity['pcm_sha256'] == frozen.PCM_SHA256 and len(audio) == 11746325
            assert audio.ndim == 1 and audio.dtype == np.float32
            windows = select_windows(rows, len(audio))
            if args.adjacent_pairs:
                windows = extend_windows(rows, windows, len(audio))
            report['windows'] = windows
            save()
            engine = app._whisper_model('small')
            assert any(e.get('identity_complete') and e.get('resolved_revision') == frozen.MODEL_REVISION
                and e.get('files', {}).get('model.bin', {}).get('sha256') == frozen.MODEL_SHA256
                for e in report['model_events'])
            proposals = [dict(r) for r in rows]
            for window in windows:
                crop = audio[window['start']:window['stop']].copy()
                before = observer.array_evidence(crop)
                entry = {'window': window, 'pcm': before}
                report['crops'].append(entry)
                def checkpoint(item):
                    entry['recognition'] = item
                    save()
                result = run_arm(app, engine, crop, media, language, 'baseline',
                                 ctranslate2.set_random_seed, observer.evidence_value, checkpoint,
                                 word_timestamps=args.word_timestamps)
                assert observer.array_evidence(crop) == before
                assert observer.array_evidence(audio) == identity
                timing_result = result
                if args.word_timestamps:
                    effective = result.get('info', {}).get('transcription_options', {})
                    timing_result = (project_word_evidence(result, rows[window['index']]['text'],
                        (window['stop'] - window['start']) / RATE)
                        if effective.get('word_timestamps') is True else None)
                    entry['word_evidence_projection'] = (timing_result['segments'] if timing_result else None)
                if args.word_timestamps:
                    entry['native_timing_types'] = sorted({type(x[k]).__module__ + '.' + type(x[k]).__name__
                        for raw in result.get('raw_segments', []) for x in [raw] + (raw.get('words') or [])
                        for k in ('start', 'end') if k in x})
                entry['proposal'] = propose(rows, window, timing_result, language) if timing_result else None
                if entry['proposal']:
                    proposals[window['index']] = entry['proposal']
                elif args.adjacent_pairs:
                    pair = propose_pair(rows, window, result, language)
                    entry['pair_proposal'] = pair
                    if pair:
                        proposals[window['index']:window['index']+2] = pair
                entry['process_peak_rss_kib_so_far'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                save()
            assert valid_rows(proposals, len(audio) / RATE)
            assert [r['text'] for r in proposals] == [r['text'] for r in rows]
            report['proposed_segments'] = proposals
            report['proposed_anchors'] = anchors(proposals, frozen)
        report['source_unchanged'] = observer.source_hashes() == report['source_hashes']
        report['complete'] = True
        report['candidate_screen_passed'] = (report['source_unchanged'] and bool(windows) and
            len(report['crops']) == len(windows) and all(report['proposed_anchors'].values()))
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        save()
    return 0 if report.get('candidate_screen_passed') else 1


if __name__ == '__main__':
    raise SystemExit(main())
