"""Offline replay of the exact 11e3365 speaker artifact. No model or network."""
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import qa_speaker_integration as qa
from smoke_real_speakers import score
import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(archive):
    assert sha(archive.read_bytes()) == '700c5562d5ec95ccd27d75b3018bc451b48caebec8781e33c9c39f363180154b'
    plan_data = (ROOT / 'docs/asr-speaker-constructor-followup-2026-11-28/hosted-plan.json').read_bytes()
    plan = json.loads(plan_data)
    with zipfile.ZipFile(archive) as z:
        load = lambda name: json.loads(z.read(name))
        report, execution, prep, pre = map(load, ('speaker-app-report.json', 'execution.json', 'preparation.json', 'preflight.json'))
        assert sha(plan_data) == execution['plan_sha256'] == pre['plan_sha256']
        assert execution['github_sha'] == pre['github_sha'] == '11e336577c7980f8da9dd817f265472596347a48'
        assert execution['passed'] and execution['returncode'] == 0 and execution['stop_reason'] is None
        assert not execution['broader_speaker_or_word_timing_accuracy_approved']
        assert execution['elapsed_seconds'] <= plan['total_worker_seconds']
        assert len(execution['cpu_affinity']) <= plan['maximum_cpus']
        assert execution['cleanup']['leader_exited'] and not execution['cleanup']['live_group_members_after_cleanup']
        for item in plan['source_files']:
            if item['path'] in ('tests/qa_speaker_integration.py', 'tests/smoke_real_speakers.py'):
                assert sha((ROOT / item['path']).read_bytes()) == item['sha256']
        qa.completed_contract(plan, report)
        case = {'id': 'two_speakers_returning', 'kind': 'clean', 'expected_speakers': 2,
                'reference_intervals': plan['fixture']['reference_intervals']}
        acoustic = score(case, report['acoustic_analysis_calls'][0]['result'])
        assert acoustic == execution['controlled_fixture_acoustic_assessment'] and acoustic['status'] == 'passed'
        for src in plan['fixture']['sources']:
            assert sha(z.read('inputs/' + src['id'] + '.flac')) == src['sha256']
        audio = z.read('inputs/two_speakers_returning.wav')
        assert sha(audio) == plan['fixture']['sha256'] == report['audio']['sha256']
        with wave.open(io.BytesIO(audio), 'rb') as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (1, 2, 16000, 554160)
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype('float32') / 32768.0
        assert sha(pcm.tobytes()) == prep['fixture']['decoded_pcm_sha256'] == report['actual_transcribe_calls'][0]['waveform']['sha256'] == report['speaker_decode_calls'][0]['waveform']['sha256']
        samples = z.read('resource-samples.jsonl')
        assert sha(samples) == execution['resource_samples_sha256']
        rows = [json.loads(line) for line in samples.splitlines()]
        assert len(rows) == execution['sample_count'] and execution['all_resource_samples_complete']
        assert all(row['complete'] and not row['read_errors'] and sum(m['rss_bytes'] for m in row['members']) == row['rss_bytes'] for row in rows)
        peak = max(row['rss_bytes'] for row in rows)
        assert peak == execution['sampled_group_peak_rss_bytes'] <= plan['rss_limit_bytes']
        record = report['record']
        assert record == report['separate_process_sqlite']['record'] and report['separate_process_sqlite']['matches_saved_record']
        assert report['recognized_words_preserved'] and report['durable_download_after_job_eviction']

        def member(suffix, job=False):
            matches = [n for n in z.namelist() if n.endswith('/' + suffix) and ('/jobs/' in n) == job]
            assert len(matches) == 1, (suffix, matches)
            return z.read(matches[0])

        for fmt, info in report['exports'].items():
            data = member('transcript.' + fmt)
            assert sha(data) == info['sha256'] and data == member('transcript.' + fmt, job=True)
        with zipfile.ZipFile(io.BytesIO(member('transcript.zip'))) as exports:
            assert set(exports.namelist()) == {'transcript.' + fmt for fmt in ('txt', 'json', 'srt', 'vtt')}
            assert all(exports.read(n) == member(n) for n in exports.namelist())
        with zipfile.ZipFile(io.BytesIO(member('library-backup.zip'))) as backup:
            manifest = json.loads(backup.read('manifest.json'))
            payload = backup.read('transcripts.json')
            assert manifest['sha256'] == sha(payload) and manifest['records'] == 1
            assert json.loads(payload)['records'] == [record]
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / 'db.sqlite'
            db.write_bytes(member('library.sqlite3'))
            con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
            try:
                assert con.execute('pragma integrity_check').fetchall() == [('ok',)]
                assert con.execute('select count(*) from transcripts').fetchone() == (1,)
                segments, plain = con.execute('select segments, plain_text from transcripts where id=?', (record['id'],)).fetchone()
                assert json.loads(segments) == record['segments'] and plain == record['plain_text']
            finally:
                con.close()
        return {'result': 'PASS', 'historical_commit': execution['github_sha'], 'acoustic': acoustic,
                'seconds': execution['elapsed_seconds'], 'peak_owned_rss_bytes': peak, 'resource_samples': len(rows),
                'saved_groups': len(record['segments']), 'unknown_groups': sum(s['speaker'] == 'Unknown speaker' for s in record['segments']),
                'exports': sorted(report['exports']), 'backup_exact_record': True, 'sqlite_integrity': 'ok',
                'scope': 'Previously exposed English two-reader fixture only; no new inference or broader quality approval.'}


if __name__ == '__main__':
    print(json.dumps(replay(Path(sys.argv[1])), indent=2, ensure_ascii=False))
