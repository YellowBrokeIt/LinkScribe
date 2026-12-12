"""Renaming a recording must not destroy valid generated work."""
import io
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
from source_highlights import select_highlights

ID = 'a' * 32
URL = '/api/library/' + ID
SEGMENTS = [
    {'start': 0.0, 'end': 2.0, 'text': 'First paragraph.\nSecond paragraph.', 'speaker': 'Speaker 1'},
    {'start': 2.0, 'end': 4.0, 'text': 'No label here.'},
]


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    library.save(ID, 'uploaded:clip.wav', 'Original title', 'en', 'local_audio_ai', SEGMENTS,
                 {'el': [{'start': 0, 'end': 2, 'text': 'Πρώτη και δεύτερη παράγραφος.'},
                         {'start': 2, 'end': 4, 'text': 'Χωρίς ετικέτα.'}]},
                 {'summary': 'Two paragraphs and an unlabeled segment.', 'key_points': ['Two paragraphs.'],
                  'chapters': [{'start': 0, 'title': 'Introduction'}]},
                 {'warnings': ['Review speaker labels.']}, select_highlights(SEGMENTS, source_language='en'))
    application = FastAPI()
    application.put('/api/library/{item_id}')(app.edit_library_item)
    application.get('/api/library/{item_id}/download/{file_type}')(app.library_download)
    with TestClient(application) as client:
        yield client


def payload(record, title):
    return {'title': title, 'expected_updated_at': record['updated_at'],
            'segments': [{'text': s['text'], 'speaker': s.get('speaker', '')} for s in record['segments']]}


def test_rename_keeps_exact_source_and_all_generated_exports(site):
    original = library.get(ID)
    response = site.put(URL, json=payload(original, 'Renamed Ελληνικά'))
    assert response.status_code == 200, response.text
    saved = library.get(ID)
    assert saved == {**original, 'title': 'Renamed Ελληνικά', 'updated_at': response.json()['updated_at']}
    assert saved['updated_at'] > original['updated_at']
    assert response.json()['source_changed'] is False
    assert 'preserved' in response.json()['message']
    assert library.list_page('RENAMED')['items'][0]['id'] == ID
    for file_type in ('translation_txt', 'summary_md', 'highlights_md'):
        assert site.get(URL + '/download/' + file_type).status_code == 200
    archive = site.get(URL + '/download/zip')
    assert archive.status_code == 200
    with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
        assert {'translation_el.txt', 'summary.md', 'highlights.md'}.issubset(bundle.namelist())
    assert site.put(URL, json=payload(original, 'Stale')).status_code == 409
    assert library.get(ID) == saved


@pytest.mark.parametrize('change', ['text', 'speaker'])
def test_real_source_edit_still_invalidates_enhancements(site, change):
    original = library.get(ID)
    request = payload(original, 'Edited')
    request['segments'][1][change] = 'Changed'
    response = site.put(URL, json=request)
    assert response.status_code == 200, response.text
    saved = library.get(ID)
    assert saved['segments'][0] == SEGMENTS[0]
    assert saved['segments'][1][change] == 'Changed'
    assert saved['translations'] == {} and saved['summary'] is None and saved['highlights'] is None
    assert saved['processing_metadata']['user_edited'] is True
    assert response.json()['source_changed'] is True
    assert 'cleared' in response.json()['message']
    assert site.get(URL + '/download/summary_md').status_code == 404


def test_direct_rename_preserves_generated_data(site):
    original = library.get(ID)
    revision = library.update_revision(ID, 'Direct rename', original['segments'], expected_updated_at=original['updated_at'])
    assert library.get(ID) == {**original, 'title': 'Direct rename', 'updated_at': revision}
