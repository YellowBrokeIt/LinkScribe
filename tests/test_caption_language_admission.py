"""Caption language metadata must fit the persisted transcript contract."""
import io
import json
import sys
import zipfile
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
import library_backup
from test_caption_admission import Track, cue, install


@pytest.mark.parametrize('bad_code', [None, 42, '', '  ', 'en-\ud800', 'en-' + 'x'*30])
def test_invalid_caption_language_rejected_before_fetch(monkeypatch, bad_code):
    bad = Track(bad_code, [cue('Unusable language metadata')])
    alternate = Track('en', [cue('Do not silently switch tracks')], generated=True)
    install(monkeypatch, bad, alternate)
    with pytest.raises(app.ReadableError, match='invalid language'):
        app._captions('example', 'auto')
    assert bad.calls == alternate.calls == 0


@pytest.mark.parametrize('code, requested', [('el-GR', 'el'), ('en_US', 'en'), ('zh-Hans', 'auto'), ('en-' + 'x'*29, 'en')])
def test_valid_caption_language_preserved(monkeypatch, code, requested):
    track = Track(code, [cue('Source text')])
    install(monkeypatch, track)
    assert app._captions('example', requested) == ([{'start': 0.0, 'end': 1.0, 'text': 'Source text'}], code)
    assert track.calls == 1


def test_bad_language_does_not_poison_caption_batch_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    queued = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: queued.append((fn, args)))
    bad = Track('en-' + 'x'*30, [cue('Bad metadata')])
    good = Track('el-GR', [cue('Καλημέρα')])
    tracks = {'abcdefghijk': [bad], 'lmnopqrstuv': [good]}
    monkeypatch.setitem(sys.modules, 'youtube_transcript_api', SimpleNamespace(
        YouTubeTranscriptApi=lambda: SimpleNamespace(list=lambda identifier: tracks[identifier])))
    def no_audio(*args, **kwargs):
        pytest.fail('Captions-only mode must not download audio')
    monkeypatch.setattr(app, '_download_source_audio', no_audio)
    with TestClient(app.app) as client:
        response = client.post('/api/batch', data={'urls': 'https://www.youtube.com/watch?v=abcdefghijk\nhttps://www.youtube.com/watch?v=lmnopqrstuv', 'mode': 'captions', 'consent': 'true'})
        assert response.status_code == 200
        bid = response.json()['id']
        fn, args = queued.pop()
        fn(*args)
        stored = batch_store.get(bid)
        assert stored['status'] == 'done'
        assert [j['status'] for j in stored['jobs']] == ['error', 'done']
        assert bad.calls == 0 and good.calls == 1
        failed_id, good_id = [j['id'] for j in stored['jobs']]
        assert library.get(failed_id) is None
        record = library.get(good_id)
        assert record['language'] == 'el-GR'
        assert record['segments'] == [{'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα'}]
        archive = client.get(f'/api/batches/{bid}/download')
        assert archive.status_code == 200
        with zipfile.ZipFile(io.BytesIO(archive.content)) as z:
            manifest = json.loads(z.read('batch-report.json'))
            assert manifest['failed'] == 1 and manifest['completed'] == 2
        backup, count = library_backup.make_backup()
        assert count == 1
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        assert library_backup.restore_backup(backup)['imported'] == 1
        assert library.get(good_id) == record
