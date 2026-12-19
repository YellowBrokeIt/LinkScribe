"""Chronological chapter navigation is required even for authentic source times."""
from copy import deepcopy
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
import library_backup as backup
from test_backup_temporal_alignment import archive, record


@pytest.mark.parametrize('version', [1, 2])
def test_backwards_chapters_rejected_before_restore_opens_database(monkeypatch, tmp_path, version):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    good, bad = record('a' * 32), record('b' * 32)
    bad['summary']['chapters'].reverse()
    incoming = archive([good, bad], version)
    with monkeypatch.context() as patch:
        patch.setattr(library, '_connect', lambda: pytest.fail('Invalid chapter order reached the database'))
        with pytest.raises(backup.BackupError, match='chapter.*chronological'):
            backup.restore_backup(incoming)
    assert not library.DB_FILE.exists()
    assert backup.restore_backup(archive([good], version))['imported'] == 1
    assert library.get(good['id'])['summary'] == good['summary']
    assert library.get(bad['id']) is None


def test_corrupt_chapter_order_isolated_from_saved_source_and_translation(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    original = record('a' * 32)
    assert backup.restore_backup(archive([original], 2))['imported'] == 1
    damaged = deepcopy(original['summary'])
    damaged['chapters'].reverse()
    raw = json.dumps(damaged, ensure_ascii=False)
    with library._transaction() as conn:
        conn.execute('UPDATE transcripts SET summary=? WHERE id=?', (raw, original['id']))
    saved = library.get(original['id'])
    assert saved['segments'] == original['segments']
    assert saved['translations'] == original['translations']
    assert saved['summary'] is None
    assert any('Saved summary' in warning for warning in saved['processing_metadata']['warnings'])
    site = FastAPI()
    site.get('/api/library/backup')(app.export_library_backup)
    with TestClient(site) as client:
        response = client.get('/api/library/backup')
    assert response.status_code == 409, response.text
    assert 'chapter' in response.json()['detail'] and 'chronological' in response.json()['detail']
    with library._transaction() as conn:
        assert conn.execute('SELECT summary FROM transcripts WHERE id=?', (original['id'],)).fetchone()[0] == raw


@pytest.mark.parametrize('version', [1, 2])
def test_legacy_same_time_chapters_preserved_without_reordering(monkeypatch, tmp_path, version):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    original = record('a' * 32)
    original['summary']['chapters'].insert(1, {'start': 3.125, 'title': 'Same source time'})
    assert backup.restore_backup(archive([original], version))['imported'] == 1
    assert library.get(original['id'])['summary'] == original['summary']
    exported, count = backup.make_backup()
    assert count == 1 and library.delete(original['id'])
    assert backup.restore_backup(exported)['imported'] == 1
    assert library.get(original['id'])['summary'] == original['summary']
