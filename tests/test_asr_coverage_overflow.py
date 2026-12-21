"""Bounded review notices must not imply all possible areas are listed."""
import json
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from asr_coverage_review import RATE, review_regions, review_warning


def fixture(count):
    audio = np.zeros(35*RATE, np.float32)
    audio[:3*RATE] = 0.001
    for i in range(count):
        start = (5 + 5*i)*RATE
        audio[start:start+3*RATE] = 0.001
    return audio, [dict(start=0, end=3, text='Original words remain exactly as spoken.')]


@pytest.mark.parametrize('count', [0, 1, 3, 4, 6])
def test_overflow_explicit_only_when_needed(count):
    audio, rows = fixture(count)
    before = audio.tobytes(), json.dumps(rows)
    hints = review_regions(audio, rows)
    assert len(hints) == min(count, 3)
    assert [a//RATE for a,_,_ in hints] == [5+5*i for i in range(min(count, 3))]
    warning = review_warning(audio, rows)
    if count:
        assert ('More possible review areas are not listed.' in warning) == (count > 3)
        assert len(warning.encode('utf-8')) <= 256
        for i in range(min(count, 3)):
            assert f'00:00:{5+5*i:02}–00:00:{8+5*i:02}' in warning
    else:
        assert warning is None
    assert (audio.tobytes(), json.dumps(rows)) == before


def test_overflow_survives_actual_upload_worker_storage_and_zip(monkeypatch, tmp_path):
    import app
    import library
    monkeypatch.setattr(library, 'DB_FILE', tmp_path/'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path/'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    audio, rows = fixture(5)
    job = app._new_job('uploaded:owned.wav')
    media = job.workdir/'input.wav'
    media.write_bytes(b'controlled PCM')
    calls = []
    def transcribe(value, **options):
        assert value is audio
        calls.append(options)
        return iter(SimpleNamespace(**s, no_speech_prob=0.1) for s in rows), SimpleNamespace(language='en')
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **k: audio)
    monkeypatch.setattr(app, '_whisper_model', lambda *_: SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app, '_check_uploaded_duration', lambda *_: None)
    app._guarded_worker(job.id, app._process_upload, media, 'en', 'small')
    assert len(calls) == 1 and calls[0]['vad_filter'] is False
    assert job.status == 'done' and not media.exists()
    saved = library.get(job.id)
    assert saved['segments'] == rows
    assert saved['processing_metadata']['warnings'] == job.warnings == [review_warning(audio, rows)]
    assert 'More possible review areas are not listed.' in job.warnings[0]
    with zipfile.ZipFile(job.workdir/'transcript.zip') as archive:
        assert archive.read('transcript.txt') == (rows[0]['text']+'\n').encode()
        assert json.loads(archive.read('transcript.json'))['processing_metadata'] == saved['processing_metadata']
