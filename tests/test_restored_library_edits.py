"""Valid restored fields outside the editor's new-input limits stay editable."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
import library_backup

ID = 'b' * 32
URL = '/api/library/' + ID


@pytest.fixture
def restored(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    segments = [{'start': 0, 'end': 1, 'text': 'α' * 25000, 'speaker': 'β' * 120},
                {'start': 1, 'end': 2, 'text': ' \n '},
                {'start': 2, 'end': 3, 'text': 'Original text.'}]
    library.save(ID, 'uploaded:legacy.wav', 'Long title ' + 'γ' * 489, 'el', 'local_audio_ai', segments,
                 {'en': [{**s, 'text': 'Translated.'} for s in segments]},
                 {'summary': 'Summary.', 'key_points': [], 'chapters': [{'start': 0, 'title': 'First'}]})
    original = library.get(ID)
    archive, count = library_backup.make_backup()
    assert count == 1 and library.delete(ID)
    assert library_backup.restore_backup(archive)['imported'] == 1
    assert library.get(ID) == original
    application = FastAPI()
    application.put('/api/library/{item_id}')(app.edit_library_item)
    with TestClient(application) as client:
        yield client, original


def payload(record):
    return {'title': record['title'], 'expected_updated_at': record['updated_at'],
            'segments': [{'text': s['text'], 'speaker': s.get('speaker', '')} for s in record['segments']]}


def test_rename_restored_legacy_fields(restored):
    client, original = restored
    edit = payload(original)
    edit['title'] = 'Renamed'
    response = client.put(URL, json=edit)
    assert response.status_code == 200, response.text
    assert response.json()['source_changed'] is False
    assert library.get(ID) == {**original, 'title': 'Renamed', 'updated_at': response.json()['updated_at']}


def test_edit_other_segment_without_changing_legacy_fields(restored):
    client, original = restored
    edit = payload(original)
    edit['segments'][2]['text'] = 'Corrected text.'
    response = client.put(URL, json=edit)
    assert response.status_code == 200, response.text
    saved = library.get(ID)
    assert saved['title'] == original['title']
    assert saved['segments'][:2] == original['segments'][:2]
    assert saved['segments'][2]['text'] == 'Corrected text.'
    assert saved['translations'] == {} and saved['summary'] is None
    archive, count = library_backup.make_backup()
    assert count == 1 and library.delete(ID)
    assert library_backup.restore_backup(archive)['imported'] == 1
    assert library.get(ID) == saved


@pytest.mark.parametrize('field,value', [('title', 'x' * 181), ('title', ' '),
                                        ('text', 'x' * 5001), ('text', ' '),
                                        ('speaker', 'x' * 81)])
def test_new_inputs_still_respect_editor_limits(restored, field, value):
    client, original = restored
    edit = payload(original)
    # Use valid replacements for all legacy values so each new bad input is isolated.
    edit['title'] = 'Valid'
    edit['segments'][0] = {'text': 'Valid text', 'speaker': 'Valid speaker'}
    edit['segments'][1]['text'] = 'Valid text'
    (edit if field == 'title' else edit['segments'][2])[field] = value
    response = client.put(URL, json=edit)
    assert response.status_code == 400, response.text
    assert library.get(ID) == original
