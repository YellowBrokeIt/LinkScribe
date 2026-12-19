"""Backups must not attach translations or chapter jumps to unrelated audio times."""
from copy import deepcopy
import hashlib
import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
import library_backup as backup


def record(identifier):
    return {
        'id': identifier, 'source': 'uploaded:meeting.wav', 'title': 'Συνάντηση',
        'language': 'el', 'method': 'local_audio_ai',
        'segments': [{'start': 3.125, 'end': 5.5, 'text': 'Πρώτο', 'speaker': 'Ομιλητής 1'},
                     {'start': 7.25, 'end': 9, 'text': 'Δεύτερο', 'speaker': 'Ομιλητής 2'}],
        # Legacy imports sometimes contain translated or absent speaker labels.
        'translations': {'en': [{'start': 3.125, 'end': 5.5, 'text': 'First', 'speaker': 'Speaker 1'},
                                {'start': 7.25, 'end': 9, 'text': 'Second'}]},
        'summary': {'summary': 'Two statements.', 'key_points': ['Two statements.'],
                    'chapters': [{'start': 3.125, 'title': 'First'}, {'start': 7.25, 'title': 'Second'}]},
        'created_at': 1700000000, 'updated_at': 1700000001,
    }


def archive(records, version):
    payload = json.dumps({'format': backup.FORMAT, 'version': version, 'records': records}).encode()
    manifest = {'format': backup.FORMAT, 'version': version, 'records': len(records),
                'sha256': hashlib.sha256(payload).hexdigest()}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr('manifest.json', json.dumps(manifest))
        zipped.writestr('transcripts.json', payload)
    return output.getvalue()


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    return library.DB_FILE


def damage(row, defect):
    translated = row['translations']['en']
    if defect == 'missing':
        translated.pop()
    elif defect == 'extra':
        translated.append(deepcopy(translated[-1]))
    elif defect == 'reordered':
        translated.reverse()
    elif defect == 'shifted':
        translated[0]['start'] += 0.125
    elif defect == 'changed-end':
        translated[1]['end'] += 0.25
    elif defect == 'chapter-in-gap':
        row['summary']['chapters'][1]['start'] = 6
    elif defect == 'chapter-beyond':
        row['summary']['chapters'][1]['start'] = 100


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('defect', ['missing', 'extra', 'reordered', 'shifted', 'changed-end',
                                   'chapter-in-gap', 'chapter-beyond'])
def test_invalid_alignment_rejected_before_any_database_access(isolated, monkeypatch, version, defect):
    valid, bad = record('a' * 32), record('b' * 32)
    damage(bad, defect)
    incoming = archive([valid, bad], version)
    with monkeypatch.context() as patch:
        def unexpected_connection():
            pytest.fail('A temporally inconsistent backup reached the write phase')
        patch.setattr(library, '_connect', unexpected_connection)
        with pytest.raises(backup.BackupError, match='(translation.*source|chapter.*source)'):
            backup.restore_backup(incoming)
    assert not isolated.exists()
    assert backup.restore_backup(archive([valid], version))['imported'] == 1
    assert library.get(valid['id'])['translations'] == valid['translations']
    assert library.get(bad['id']) is None


@pytest.mark.parametrize('version', [1, 2])
def test_valid_legacy_and_current_backup_roundtrip(isolated, version):
    original = record('a' * 32)
    assert backup.restore_backup(archive([original], version))['imported'] == 1
    saved = library.get(original['id'])
    exported, count = backup.make_backup()
    assert count == 1
    assert library.delete(original['id'])
    assert backup.restore_backup(exported)['imported'] == 1
    assert library.get(original['id']) == saved


@pytest.mark.parametrize('defect', ['shifted', 'chapter-in-gap'])
def test_inconsistent_saved_record_cannot_be_offered_as_restorable_backup(isolated, defect):
    original = record('a' * 32)
    damage(original, defect)
    library.save(original['id'], original['source'], original['title'], original['language'],
                 original['method'], original['segments'], original['translations'], original['summary'])
    before = library.get(original['id'])
    site = FastAPI()
    site.get('/api/library/backup')(app.export_library_backup)
    with TestClient(site) as client:
        response = client.get('/api/library/backup')
    assert response.status_code == 409, response.text
    assert 'SQLite backup' in response.json()['detail']
    assert library.get(original['id']) == before


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('with_enhancements', [False, True])
def test_backwards_source_order_rejected_atomically(isolated, monkeypatch, version, with_enhancements):
    good, bad = record('a' * 32), record('b' * 32)
    bad['segments'].reverse()
    if with_enhancements:
        bad['translations']['en'].reverse()
        bad['summary']['chapters'].reverse()
    else:
        bad['translations'] = {}
        bad['summary'] = None
    # Even internally matching translations/chapters cannot make a backwards
    # transcript usable for chronological highlights.
    with monkeypatch.context() as patch:
        def unexpected_connection():
            pytest.fail('A backwards source reached database access')
        patch.setattr(library, '_connect', unexpected_connection)
        with pytest.raises(backup.BackupError, match='chronological order'):
            backup.restore_backup(archive([good, bad], version))
    assert not isolated.exists()


def test_legacy_backwards_record_not_advertised_as_valid_backup(isolated):
    original = record('a' * 32)
    original['segments'].reverse()
    original['translations']['en'].reverse()
    library.save(original['id'], original['source'], original['title'], original['language'],
                 original['method'], original['segments'], original['translations'], original['summary'])
    before = library.get(original['id'])
    site = FastAPI()
    site.get('/api/library/backup')(app.export_library_backup)
    with TestClient(site) as client:
        response = client.get('/api/library/backup')
    assert response.status_code == 409, response.text
    assert 'chronological order' in response.json()['detail']
    assert 'SQLite backup' in response.json()['detail']
    assert library.get(original['id']) == before


@pytest.mark.parametrize('version', [1, 2])
def test_ordered_overlaps_equal_starts_and_native_precision_roundtrip(isolated, version):
    from source_highlights import select_highlights, validate_highlights

    original = record('a' * 32)
    original['segments'] = [
        {'start': 1.0006, 'end': 5.5, 'text': 'Πρώτο.'},
        {'start': 1.0006, 'end': 2.0, 'text': 'Δεύτερο.'},
        {'start': 1.0007, 'end': 1.0008, 'text': 'Τρίτο.'},
    ]
    original['translations'] = {'en': [dict(segment, text=text) for segment, text in
                                         zip(original['segments'], ['First.', 'Second.', 'Third.'])]}
    original['summary']['chapters'] = [{'start': 1.0006, 'title': 'First'},
                                       {'start': 1.0007, 'title': 'Third'}]
    assert backup.restore_backup(archive([original], version))['imported'] == 1
    saved = library.get(original['id'])
    assert saved['segments'] == original['segments']
    assert saved['translations'] == original['translations']
    validate_highlights(select_highlights(saved['segments']), saved['segments'])
    exported, count = backup.make_backup()
    assert count == 1 and library.delete(original['id'])
    assert backup.restore_backup(exported)['imported'] == 1
    assert library.get(original['id']) == saved
