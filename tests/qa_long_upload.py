"""Opt-in real two-hour default-ASR upload under an isolated Linux memory cap.

Generated speech is a development stress fixture, not natural-speech accuracy
validation. No reference text reaches the model; no native output is replaced.
"""
from __future__ import annotations

import argparse
import inspect
import io
import json
import logging
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smoke_real_asr_quality import sha256, checkpoint, normalized_words, media_details, check_exports, checked_response

RATE = 16000
BLOCK_SECONDS = 600
ANCHORS = ('harbor lighthouse', 'mountain valley', 'winter garden', 'silver bicycle',
           'orange basket', 'library shelves', 'railway station', 'forest river',
           'coffee market', 'music festival', 'island village', 'morning sunrise')
FILLER = 'The community archive records ordinary conversations. People describe their work, remember their families, and explain how their neighborhood has changed over time.'
CAP = 7838314496  # 7.3 GiB rounded down to a 4 KiB page; includes charged cache
RSS_CAP = 6144 * 1024**2
SOURCES = ('app.py', 'asr_timing.py', 'library.py', 'library_backup.py', 'batch_store.py',
           'enhancements.py', 'source_highlights.py', 'tests/smoke_real_asr_quality.py',
           'tests/qa_long_upload.py', 'tests/test_long_upload_qa.py', 'tests/test_bounded_whisper_frontend.py', 'requirements.txt',
           'docs/speaker-current-head-2026-12-11/hosted-plan.json', '.github/workflows/long-upload-qa.yml')


def hashes():
    return {name: sha256(ROOT / name) for name in SOURCES}


def speech(text, scratch):
    engine = shutil.which('espeak-ng') or shutil.which('espeak')
    if not engine:
        raise RuntimeError('No local speech synthesis tool')
    path = scratch / 'spoken.wav'
    subprocess.run([engine, '-v', 'en', '-s', '150', '-w', str(path), text], check=True)
    pcm = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1',
                                   '-ar', str(RATE), '-f', 's16le', '-'])
    if not pcm or len(pcm) % 2:
        raise ValueError('Invalid generated PCM')
    return pcm


def prepare(work, evidence, *, anchors=ANCHORS, block_seconds=BLOCK_SECONDS):
    """Stream exact-duration blocks, with two independently located markers each."""
    work.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    target = work / 'fixture.flac'
    if target.exists() or (evidence / 'fixture.json').exists():
        raise FileExistsError('Refusing to overwrite fixture evidence')
    windows = []
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        scratch = Path(temporary)
        filler = speech(FILLER, scratch) + bytes(RATE * 2)
        with wave.open(str(scratch / 'full.wav'), 'wb') as audio:
            audio.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            position = 0
            def pad_until(second):
                nonlocal position
                remaining = second * RATE - position
                if remaining < 0:
                    raise ValueError('Fixture speech crosses planned boundary')
                while remaining:
                    count = min(remaining, RATE)
                    audio.writeframesraw(bytes(count * 2))
                    remaining -= count
                    position += count
            for i, marker in enumerate(anchors):
                marker_pcm = speech('The next archive topic is ' + marker + '.', scratch)
                base = i * block_seconds
                first, last = base + 3, base + block_seconds - 12
                for offset in (first, last):
                    if offset == last:
                        while position + len(filler)//2 <= offset * RATE:
                            audio.writeframesraw(filler)
                            position += len(filler)//2
                    pad_until(offset)
                    audio.writeframesraw(marker_pcm)
                    position += len(marker_pcm)//2
                    windows.append({'words': marker.split(), 'start': offset,
                                    'end': position / RATE})
                pad_until(base + block_seconds)
        subprocess.run(['ffmpeg', '-v', 'error', '-nostdin', '-n', '-i', str(scratch / 'full.wav'),
                        '-c:a', 'flac', str(target)], check=True)
    duration = len(anchors) * block_seconds
    if not 0 < target.stat().st_size <= 150 * 1024**2:
        raise ValueError('Fixture exceeds actual upload byte limit')
    details = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams',
                                                  '-select_streams', 'a:0', '-of', 'json', str(target)]))['streams'][0]
    if int(details['sample_rate']) != RATE or int(details['channels']) != 1 or float(details['duration']) != duration:
        raise ValueError('Encoded fixture does not have the exact planned duration')
    manifest = {'duration_seconds': duration, 'bytes': target.stat().st_size, 'sha256': sha256(target),
                'windows': windows, 'filler': FILLER, 'source': 'locally generated English speech',
                'semantic_quality': 'unreviewed', 'source_hashes': hashes()}
    checkpoint(evidence / 'fixture.json', manifest)
    return manifest


def check_windows(segments, windows, duration):
    previous = -1
    for s in segments:
        start, end = s['start'], s['end']
        if (type(start) not in (int, float) or type(end) not in (int, float)
                or not math.isfinite(start) or not math.isfinite(end)
                or not 0 <= start < end <= duration or start < previous
                or not isinstance(s['text'], str) or not s['text'].strip()):
            raise ValueError('Invalid stored ASR segment or chronology')
        previous = start
    results = []
    for w in windows:
        # Allow native boundary estimates, but never borrow evidence from the
        # neighboring ten-minute block or another instance of this marker.
        text = ' '.join(s['text'] for s in segments if s['end'] > w['start'] - 3 and s['start'] < w['end'] + 3
                        and s['end'] - s['start'] <= 30)
        words = normalized_words(text)
        expected = w['words']
        found = any(words[i:i+len(expected)] == expected for i in range(len(words)))
        results.append({**w, 'observed': text, 'pass': found})
    return results


def scope(root=Path('/sys/fs/cgroup'), membership=Path('/proc/self/cgroup')):
    lines = [line[3:] for line in membership.read_text().splitlines() if line.startswith('0::')]
    if len(lines) != 1 or not lines[0].startswith('/') or '..' in lines[0].split('/'):
        raise ValueError('Expected safe unified cgroup membership')
    leaf = root / lines[0].lstrip('/')
    entries = [line.split() for line in (leaf / 'memory.events').read_text().splitlines()]
    counters = dict(entries)
    if (len(entries) != len(counters) or any(not v.isascii() or not v.isdecimal() for v in counters.values())
            or not {'max', 'oom', 'oom_kill'} <= counters.keys()):
        raise ValueError('Missing memory event counters')
    return {'group': lines[0], 'limit': int((leaf / 'memory.max').read_text()),
            'swap_limit': int((leaf / 'memory.swap.max').read_text()),
            'peak': int((leaf / 'memory.peak').read_text()),
            'events': {key: int(value) for key, value in counters.items()}}


def scope_pass(before, after):
    return (before['group'] == after['group'] and before['limit'] == after['limit'] == CAP
            and before['swap_limit'] == after['swap_limit'] == 0
            and 0 < after['peak'] <= CAP and after['peak'] >= before['peak']
            and before['events'].keys() == after['events'].keys()
            and all(after['events'][key] >= value for key, value in before['events'].items())
            and all(after['events'][key] == before['events'][key] for key in ('max', 'oom', 'oom_kill')))


def same_export(fmt, before, after):
    if fmt != 'zip':
        return before == after
    # ZIP headers carry creation timestamps; compare exact member names and bytes.
    with zipfile.ZipFile(io.BytesIO(before)) as first, zipfile.ZipFile(io.BytesIO(after)) as second:
        names = first.namelist()
        return (len(names) == len(set(names)) and sorted(names) == sorted(second.namelist())
                and all(first.read(name) == second.read(name) for name in names))


def app_phase(work, evidence, restart=False):
    from fastapi.testclient import TestClient
    import app
    import library
    # Actual native seek logs distinguish frontend allocation from inference.
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
    logging.getLogger('faster_whisper').setLevel(logging.DEBUG)
    app.DATA_DIR = work / 'jobs'
    app.DATA_DIR.mkdir(exist_ok=True)
    library.DB_FILE = work / 'library.sqlite3'
    manifest = json.loads((evidence / 'fixture.json').read_text())
    assert manifest['source_hashes'] == hashes()
    assert os.environ.get('HF_HUB_OFFLINE') == '1' and os.environ.get('LINKSCRIBE_DEVICE') == 'cpu'
    assert inspect.signature(app.submit_upload).parameters['model'].default.default == 'small'
    with TestClient(app.app) as client:
        if restart:
            original = json.loads((evidence / 'record.json').read_text())
            identifier = original['id']
            assert client.get('/api/jobs/' + identifier).status_code == 404
            assert checked_response(client.get('/api/library/' + identifier)).json() == original
            for fmt in ('txt', 'srt', 'vtt', 'json', 'zip'):
                current = checked_response(client.get(f'/api/library/{identifier}/download/{fmt}')).content
                assert same_export(fmt, (evidence / 'exports' / f'transcript.{fmt}').read_bytes(), current), fmt
            return {'fresh_process_record_and_exports_match': True}
        fixture = work / 'fixture.flac'
        assert sha256(fixture) == manifest['sha256'] and fixture.stat().st_size == manifest['bytes']
        assert media_details(fixture)['duration_seconds'] == manifest['duration_seconds'] == 7200
        with fixture.open('rb') as stream:
            submitted = checked_response(client.post('/api/upload', files={'file': ('owned.flac', stream, 'audio/flac')},
                                                     data={'consent': 'true', 'language': 'en'})).json()
        identifier = submitted['id']
        started = time.monotonic()
        deadline = started + 1500
        last_snapshot = started - 30
        while True:
            job = checked_response(client.get('/api/jobs/' + identifier)).json()
            if job['status'] in {'done', 'error'}:
                break
            now = time.monotonic()
            if now - last_snapshot >= 30 or now >= deadline:
                checkpoint(evidence / 'last-job.json', {'elapsed_seconds': now - started,
                           'status': job['status'], 'stage': job['stage']})
                last_snapshot = now
            if now >= deadline:
                raise TimeoutError('Long native recognition did not complete within 1500 seconds')
            time.sleep(1)
        checkpoint(evidence / 'job.json', job)
        assert job['status'] == 'done' and not job['warnings'], job
        record = checked_response(client.get('/api/library/' + identifier)).json()
        checkpoint(evidence / 'record.json', record)
        assert record['language'] == 'en' and record['method'] == 'local_audio_ai'
        assert record['processing_metadata']['asr']['model'] == 'small'
        assert not list((app.DATA_DIR / identifier).glob('input.*'))
        checks = check_windows(record['segments'], manifest['windows'], 7200)
        checkpoint(evidence / 'anchors.json', {'checks': checks})
        exports = check_exports(client, identifier, record, 7200, evidence / 'exports')
        return {'anchors_pass': sum(c['pass'] for c in checks), 'anchors_total': len(checks),
                'all_anchors_pass': len(checks) == 24 and all(c['pass'] for c in checks), 'exports': exports}


def child(work, evidence, phase):
    report = {'phase': phase, 'scope': scope(), 'status': 'failed'}
    started = time.monotonic()
    try:
        report.update(app_phase(work, evidence, restart=phase == 'restart'))
        report['status'] = 'pass'
    except Exception as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
        raise
    finally:
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report.update(elapsed_seconds=time.monotonic() - started, peak_rss_bytes=usage.ru_maxrss * 1024,
                      cpu_user_seconds=usage.ru_utime, cpu_system_seconds=usage.ru_stime)
        checkpoint(evidence / (phase + '.json'), report)
    return 0 if report['status'] == 'pass' else 1


def run(work, evidence):
    import psutil
    before = scope()
    report = {'status': 'failed', 'scope_before': before, 'cpu_affinity': sorted(os.sched_getaffinity(0)),
              'whole_machine_fit_approved': False, 'semantic_quality': 'unreviewed', 'phases': {}}
    report['source_hashes_before'] = hashes()
    checkpoint(evidence / 'resource.json', report)
    if before['limit'] != CAP or before['swap_limit'] != 0:
        raise ValueError('Required isolated memory/swap limits are not active')
    host = psutil.virtual_memory()
    report['host_total_bytes'] = host.total
    report['host_min_available_sampled_bytes'] = host.available
    report['host_peak_swap_sampled_bytes'] = psutil.swap_memory().used
    try:
        for phase in ('worker', 'restart'):
            with (evidence / (phase + '.log')).open('wb') as log:
                command = [sys.executable, __file__, phase, str(work), str(evidence)]
                with subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT) as proc:
                    deadline = time.monotonic() + (1560 if phase == 'worker' else 90)
                    while proc.poll() is None:
                        if time.monotonic() >= deadline:
                            proc.kill()
                            proc.wait()
                            report['phase_timeout'] = phase
                            retained = evidence / (phase + '.json')
                            if retained.is_file():
                                report['phases'][phase] = json.loads(retained.read_text())
                            raise TimeoutError(phase)
                        report['host_min_available_sampled_bytes'] = min(report['host_min_available_sampled_bytes'], psutil.virtual_memory().available)
                        report['host_peak_swap_sampled_bytes'] = max(report['host_peak_swap_sampled_bytes'], psutil.swap_memory().used)
                        time.sleep(0.5)
                    result = json.loads((evidence / (phase + '.json')).read_text())
                    report['phases'][phase] = result
                    assert proc.returncode == 0 and result['status'] == 'pass', result
                    assert result['scope']['group'] == before['group'] and result['peak_rss_bytes'] <= RSS_CAP
        report['status'] = 'pass' if report['phases']['worker']['all_anchors_pass'] and scope_pass(before, scope()) else 'failed'
    finally:
        report['scope_after'] = scope()
        report['source_hashes_after'] = hashes()
        if report['source_hashes_before'] != report['source_hashes_after'] or not scope_pass(before, report['scope_after']):
            report['status'] = 'failed'
        checkpoint(evidence / 'resource.json', report)
    return 0 if report['status'] == 'pass' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('prepare', 'run', 'worker', 'restart'))
    parser.add_argument('work', type=Path)
    parser.add_argument('evidence', type=Path)
    args = parser.parse_args()
    if args.phase == 'prepare':
        prepare(args.work.resolve(), args.evidence.resolve())
        return 0
    if args.phase == 'run':
        return run(args.work.resolve(), args.evidence.resolve())
    return child(args.work.resolve(), args.evidence.resolve(), args.phase)


if __name__ == '__main__':
    raise SystemExit(main())
