"""Edited source warnings follow actual subtitle availability, not edit history."""
import json
import sqlite3

import pytest

import library

ID = 'a' * 32
NOTE = f'transcript.srt / transcript.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}'
SOURCE = [{'start': 0., 'end': 2., 'text': 'Hello κόσμε', 'speaker': 'Αλίκη'}]


def raw_metadata():
    with sqlite3.connect(library.DB_FILE) as db:
        return json.loads(db.execute('SELECT processing_metadata FROM transcripts WHERE id=?', (ID,)).fetchone()[0])


@pytest.mark.parametrize('field', ['text', 'speaker'])
def test_new_subtitle_warning_is_durable(tmp_path, monkeypatch, field):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    history = ['Earlier recognition needs review.']
    library.save(ID, 'uploaded:clip.wav', 'Clip', 'el', 'saved', SOURCE,
                 processing_metadata={'warnings': history})
    damaged = [{**SOURCE[0], field: SOURCE[0][field] + '\x00'}]
    library.update_revision(ID, 'Edited', damaged)
    assert library.get(ID)['segments'] == damaged
    assert raw_metadata()['warnings'] == history + [NOTE]
    assert library.get_processing_warnings([ID]) == {ID: history + [NOTE]}
    # Repeated edits, rename and reopening do not duplicate or erase the note.
    changed = [{**damaged[0], 'text': damaged[0]['text'] + ' extra'}]
    library.update_revision(ID, 'Again', changed)
    library.update_revision(ID, 'Renamed', changed)
    assert library.get(ID)['processing_metadata']['warnings'] == history + [NOTE]
    library.update_revision(ID, 'Fixed', SOURCE)
    assert raw_metadata()['warnings'] == history
    assert library.get(ID)['processing_metadata']['warnings'] == history


def test_warning_does_not_make_full_valid_provenance_uneditable(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    history = [f'Existing warning {i}' for i in range(100)]
    metadata = {'warnings': history}
    library.save(ID, 'uploaded:clip.wav', 'Clip', 'el', 'saved', SOURCE,
                 processing_metadata=metadata)
    damaged = [{**SOURCE[0], 'text': 'Hello\x00 κόσμε'}]
    assert library.update_revision(ID, 'Edited', damaged) is not None
    assert library.get(ID)['segments'] == damaged
    # The durable 100-entry provenance cap remains unchanged. The individual
    # record read view can still report current export availability.
    assert raw_metadata() == {**metadata, 'user_edited': True}
    assert library.get(ID)['processing_metadata']['warnings'] == history + [NOTE]
    library.update_revision(ID, 'Fixed', SOURCE)
    assert library.get(ID)['processing_metadata']['warnings'] == history


def test_clean_edit_does_not_invent_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    library.save(ID, 'uploaded:clip.wav', 'Clip', 'el', 'saved', SOURCE)
    library.update_revision(ID, 'Edited', [{**SOURCE[0], 'text': 'Γεια σου κόσμε'}])
    assert not library.get(ID)['processing_metadata'].get('warnings')
    assert library.get_processing_warnings([ID]) == {ID: []}


def test_edited_subtitle_warning_in_api_and_exports(tmp_path, monkeypatch):
    import io
    import zipfile

    from fastapi.testclient import TestClient

    import app

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    job = app._new_job('uploaded:clip.wav', 'Clip')
    app._write_exports(job.id, SOURCE, 'el', 'saved')
    client = TestClient(app.app)
    path = f'/api/library/{job.id}'
    saved = client.get(path).json()
    damaged = [{**SOURCE[0], 'text': 'Hello\x00 κόσμε'}]
    result = client.put(path, json={'title': 'Edited', 'segments': damaged,
                                  'expected_updated_at': saved['updated_at']})
    assert result.status_code == 200, result.text
    saved = client.get(path).json()
    assert saved['segments'] == damaged
    assert saved['processing_metadata']['warnings'] == [NOTE]
    assert client.get(f'/api/jobs/{job.id}').json()['warnings'] == [NOTE]
    assert client.get(path + '/download/srt').status_code == 422
    assert client.get(path + '/download/vtt').status_code == 422
    assert 'Hello\x00 κόσμε' in client.get(path + '/download/txt').text
    assert client.get(path + '/download/json').json()['segments'] == damaged
    with zipfile.ZipFile(io.BytesIO(client.get(path + '/download/zip').content)) as archive:
        assert 'transcript.srt' not in archive.namelist()
        assert 'transcript.vtt' not in archive.namelist()
        assert NOTE in archive.read('export-notes.txt').decode('utf-8')
        assert json.loads(archive.read('transcript.json'))['segments'] == damaged
    result = client.put(path, json={'title': 'Fixed', 'segments': SOURCE,
                                  'expected_updated_at': saved['updated_at']})
    assert result.status_code == 200, result.text
    assert client.get(path).json()['processing_metadata']['warnings'] == []
    assert client.get(f'/api/jobs/{job.id}').json()['warnings'] == []
    assert client.get(path + '/download/vtt').status_code == 200
