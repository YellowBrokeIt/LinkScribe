"""Saved-generation warnings must describe the actual available exports."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import io
import json
import sqlite3
import threading
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup

ID = 'a' * 32
SOURCE = [{'start': 0, 'end': 2, 'text': 'Original text.', 'speaker': 'Speaker 1'}]
TARGET = [{'start': 0, 'end': 2, 'text': 'Ελληνικό κείμενο.', 'speaker': 'Speaker 1'}]
NOTE = 'translation_el.srt / translation_el.vtt unavailable: ' + library.SUBTITLE_NUL_MESSAGE


@pytest.mark.parametrize('field', ['text', 'speaker'])
@pytest.mark.parametrize('full', [False, True])
def test_saved_generation_export_warning_and_backup(tmp_path, monkeypatch, field, full):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'saved.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_saved_generation_slot', threading.BoundedSemaphore(1))
    monkeypatch.setattr(app, '_release_audio_models', lambda: None)
    history = [f'Historical note {i}' for i in range(100 if full else 1)]
    metadata = {'warnings': history}
    target = deepcopy(TARGET)
    target[0][field] += '\x00'
    monkeypatch.setattr(app, 'translate_segments', lambda *args, **kw: deepcopy(target))
    library.save(ID, 'uploaded:owned.wav', 'Owned recording', 'en', 'saved', SOURCE, processing_metadata=metadata)
    prefix = f'/api/library/{ID}'
    with ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(app, 'pool', pool)
        client = TestClient(app.app)
        response = client.post(prefix + '/generate/el', params={'expected_updated_at': library.get(ID)['updated_at']})
        assert response.status_code == 200, response.text
        saved = response.json()
        assert saved['translations'] == {'el': target}
        assert saved['processing_metadata']['warnings'] == history + [NOTE]
        assert library.get_processing_warnings([ID]) == {ID: history + [NOTE]}
        assert client.get(prefix + '/download/translation_el_srt').status_code == 422
        assert client.get(prefix + '/download/translation_el_vtt').status_code == 422
        assert client.get(prefix + '/download/translation_el_json').json()['segments'] == target
        assert client.get(prefix + '/download/srt').status_code == 200
        with zipfile.ZipFile(io.BytesIO(client.get(prefix + '/download/zip').content)) as z:
            assert NOTE in z.read('export-notes.txt').decode()
            assert 'translation_el.vtt' not in z.namelist()
            assert 'transcript.vtt' in z.namelist()
        with library._transaction() as conn:
            raw = json.loads(conn.execute('SELECT processing_metadata FROM transcripts WHERE id=?', (ID,)).fetchone()[0])
        assert raw == metadata  # derived notice must not exceed the stored cap
        backup, count = library_backup.make_backup()
        assert count == 1
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        assert library_backup.restore_backup(backup)['imported'] == 1
        assert library.get(ID) == saved
        assert library.get_processing_warnings([ID]) == {ID: history + [NOTE]}
        change = [{'text': 'Corrected source.', 'speaker': 'Speaker 1'}]
        response = client.put(prefix, json={'title': saved['title'], 'segments': change,
                                          'expected_updated_at': saved['updated_at']})
        assert response.status_code == 200
        assert library.get(ID)['translations'] == {}
        assert library.get_processing_warnings([ID]) == {ID: history}


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('storage', ['text', 'blob'])
@pytest.mark.parametrize('kind', ['nul', 'literal', 'damaged'])
def test_batch_candidate_prefilter_validates_target(tmp_path, monkeypatch, encoding, storage, kind):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    target = deepcopy(TARGET)
    target[0]['text'] += r'\u0000' if kind == 'literal' else '\x00'
    if kind == 'damaged':
        target[0]['start'] = 1
    library.save(ID, 'uploaded:owned.wav', 'Owned recording', 'en', 'saved', SOURCE)
    raw = json.dumps({'el': target}, ensure_ascii=False)
    if storage == 'blob':
        raw = raw.encode('utf-16')
    with library._transaction() as conn:
        conn.execute('UPDATE transcripts SET translations=? WHERE id=?', (raw, ID))
    expected = [NOTE] if kind == 'nul' else []
    assert library.get_processing_warnings([ID]) == {ID: expected}
    assert (NOTE in library.get(ID)['processing_metadata'].get('warnings', [])) == bool(expected)
