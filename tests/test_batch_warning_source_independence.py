"""Damaged provenance must not hide current subtitle availability after restart."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library


@pytest.mark.parametrize('metadata', ['{', '{"warnings":1}', '{"warnings":["history"],"audio":1}'])
@pytest.mark.parametrize('affected', ['source', 'translation'])
def test_damaged_history_does_not_hide_unavailable_subtitles(tmp_path, monkeypatch, metadata, affected):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))

    def captions(identifier, language):
        text = 'Original\x00text' if identifier.endswith('01') and affected == 'source' else 'Original text'
        return [{'start': 0, 'end': 2, 'text': text}], 'en'

    def translate(segments, target, **kwargs):
        return [{**segment, 'text': 'Ελληνικό κείμενο'} for segment in segments]

    monkeypatch.setattr(app, '_captions', captions)
    monkeypatch.setattr(app, 'translate_segments', translate)
    with TestClient(app.app) as client:
        response = client.post('/api/batch', data={'urls': '\n'.join(
            f'https://www.youtube.com/watch?v=WarnSrc{i:04d}' for i in (1, 2)),
            'mode': 'captions', 'consent': 'true', 'target_language': 'el'})
        assert response.status_code == 200, response.text
        bid = response.json()['id']
        first, second = client.get('/api/batches/' + bid).json()['jobs']
        assert first['status'] == second['status'] == 'done'
        identifier = first['library_id']
        if affected == 'translation':
            record = library.get(identifier)
            translation = record['translations']
            translation['el'][0]['text'] = 'Ελληνικό\x00κείμενο'
            with library._transaction() as db:
                db.execute('UPDATE transcripts SET translations=? WHERE id=?', (json.dumps(translation), identifier))
        with library._transaction() as db:
            db.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?', (metadata, identifier))
        app.jobs.clear(); app.batches.clear()
        prefix = 'transcript' if affected == 'source' else 'translation_el'
        note = f'{prefix}.srt / {prefix}.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}'
        record = client.get('/api/library/' + identifier).json()
        assert note in record['processing_metadata']['warnings']
        assert 'Saved processing metadata' in ' '.join(record['processing_metadata']['warnings'])
        detail = client.get('/api/batches/' + bid).json()
        assert note in detail['jobs'][0]['warnings']
        assert 'Saved processing warnings' in ' '.join(detail['jobs'][0]['warnings'])
        assert detail['jobs'][1]['warnings'] == []
        with zipfile.ZipFile(io.BytesIO(client.get('/api/batches/' + bid + '/download').content)) as archive:
            report = json.loads(archive.read('batch-report.json'))
            assert note in report['items'][0]['warnings']
            assert report['items'][1]['warnings'] == []
            assert any(n.endswith('/transcript.json') for n in archive.namelist())
        with library._transaction() as db:
            assert db.execute('SELECT processing_metadata FROM transcripts WHERE id=?', (identifier,)).fetchone()[0] == metadata
