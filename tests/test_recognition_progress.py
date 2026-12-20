"""Real job status/persistence with controlled native recognition boundaries."""
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app
import library
from sources import parse_source


@pytest.fixture
def job(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    result = app._new_job('uploaded:owned.wav')
    (result.workdir / 'input.wav').write_bytes(b'controlled audio boundary')
    return result


def cue(start, end, text='Spoken words'):
    return SimpleNamespace(start=start, end=end, text=text, no_speech_prob=.1)


def setup(monkeypatch, job, attempts, duration=120):
    snapshots, requests = [], []
    client = TestClient(app.app)
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **k: np.ones(duration * 16000, dtype=np.float32))
    monkeypatch.setattr(app, '_check_uploaded_duration', lambda path: None)
    def transcribe(audio, **kwargs):
        requests.append(kwargs)
        index = len(requests) - 1
        def generate():
            for item in attempts[index]:
                yield item
                status = client.get('/api/jobs/' + job.id).json()
                snapshots.append((index, status['status'], status['stage'], status['segments']))
                assert library.get(job.id) is None
        return generate(), SimpleNamespace(language='en')
    monkeypatch.setattr(app, '_whisper_model', lambda _: SimpleNamespace(transcribe=transcribe))
    return snapshots, requests


@pytest.mark.parametrize('kind', ['upload', 'link'])
def test_progress_from_accepted_segments_not_completion(monkeypatch, job, kind):
    source = [cue(0, 5), cue(6, 8), cue(9, 25), cue(15, 20), cue(31, 45), cue(90, 100)]
    snapshots, requests = setup(monkeypatch, job, [source])
    media = job.workdir / 'input.wav'
    if kind == 'upload':
        app._guarded_worker(job.id, app._process_upload, media, 'en', 'small')
    else:
        monkeypatch.setattr(app, '_download_source_audio', lambda *a: (media, 'Owned fixture'))
        app._guarded_worker(job.id, app._process_link, parse_source('https://vimeo.com/123456789'), 'audio', 'en', 'small')
    assert len(requests) == 1 and requests[0]['vad_filter'] is False
    assert [s[2].split(': ', 1)[-1] for s in snapshots] == [
        '00:00:05 / 00:02:00 (not final)', '00:00:05 / 00:02:00 (not final)',
        '00:00:25 / 00:02:00 (not final)', '00:00:25 / 00:02:00 (not final)',
        '00:00:45 / 00:02:00 (not final)', '00:01:40 / 00:02:00 (not final)']
    assert all(s[1] == 'working' and s[3] == 0 for s in snapshots)
    assert job.status == 'done' and not media.exists() and not job.warnings
    assert library.get(job.id)['segments'] == [{'start': s.start, 'end': s.end, 'text': s.text} for s in source]


def test_retry_progress_is_labeled_and_never_saves_rejected_prefix(monkeypatch, job):
    snapshots, requests = setup(monkeypatch, job, [[cue(0, 20, 'Rejected'), cue(120, 121)], [cue(0, 2, 'Accepted')]])
    app._guarded_worker(job.id, app._process_upload, job.workdir / 'input.wav', 'en', 'small')
    assert len(requests) == 2 and requests[0] == requests[1]
    assert snapshots[0][2] == 'Recognizing speech locally... latest recognized timestamp: 00:00:20 / 00:02:00 (not final)'
    assert snapshots[1][2] == 'Retrying speech recognition... latest recognized timestamp: 00:00:02 / 00:02:00 (not final)'
    assert job.status == 'done' and library.get(job.id)['segments'] == [{'start': 0, 'end': 2, 'text': 'Accepted'}]


def test_blank_segments_do_not_report_and_optional_alignment_has_own_stage(monkeypatch, job):
    snapshots, _ = setup(monkeypatch, job, [[cue(0, 30, ' '), cue(50, 55)]])
    observed = []
    def align(*args, **kwargs):
        observed.append(app.job_status(job.id)['stage'])
        return app.asr_timing.unavailable(args[3])
    monkeypatch.setattr(app.asr_timing, 'align_fixed_segments', align)
    result = app._recognize_job_audio(job.id, job.workdir / 'input.wav', 'en', 'small', speaker_timing=True)
    assert snapshots[0][2] == 'Waiting for processing...'
    assert snapshots[1][2].endswith('00:00:55 / 00:02:00 (not final)')
    assert observed == ['Aligning word timings for speaker labels...']
    assert result.segments == [{'start': 50, 'end': 55, 'text': 'Spoken words'}]


@pytest.mark.parametrize('status', ['done', 'error'])
def test_terminal_jobs_are_not_overwritten(job, status):
    app._set(job.id, status=status, stage='Terminal')
    app._recognition_progress(job.id, 'Late update')
    app._recognition_progress('missing', 'Late update')
    assert job.stage == 'Terminal'


def test_batch_child_reports_stage_without_advancing_durable_completion(monkeypatch, job):
    import batch_store
    # The fixture job is unrelated to the batch and must not be updated.
    client = TestClient(app.app)
    observed = []
    def download(identifier, source):
        path = app.jobs[identifier].workdir / 'audio.wav'
        path.write_bytes(b'controlled media boundary')
        return path, 'Owned fixture'
    def transcribe(audio, **kwargs):
        def generate():
            yield cue(1, 21)
            batch_id = next(iter(app.batches))
            state = client.get('/api/batches/' + batch_id).json()
            active = next(item for item in state['jobs'] if item['status'] == 'working')
            observed.append((active['stage'], state['completed']))
            assert library.get(active['id']) is None
        return generate(), SimpleNamespace(language='en')
    monkeypatch.setattr(app, '_download_source_audio', download)
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **k: np.ones(120 * 16000, dtype=np.float32))
    monkeypatch.setattr(app, '_whisper_model', lambda _: SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    response = client.post('/api/batch', data={'urls': 'https://vimeo.com/12345671\nhttps://vimeo.com/12345672',
                                              'consent': 'true', 'mode': 'audio'})
    assert response.status_code == 200
    stored = batch_store.get(response.json()['id'])
    assert stored['status'] == 'done'
    stage = 'Recognizing speech locally... latest recognized timestamp: 00:00:21 / 00:02:00 (not final)'
    assert observed == [(stage, 0), (stage, 1)]
    assert all(library.get(item['id']) for item in stored['jobs'])
    assert job.stage == 'Waiting for processing...'


def test_short_recording_retains_existing_status(monkeypatch, job):
    snapshots, _ = setup(monkeypatch, job, [[cue(0, 5)]], duration=59)
    app._guarded_worker(job.id, app._process_upload, job.workdir / 'input.wav', 'en', 'small')
    assert snapshots[0][2] == 'Recognizing speech locally...' and job.status == 'done'
