"""Restored library edits and deletions must not rewrite a removed batch item."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

import batch_store
import library
import library_backup


BATCH, REMOVED, PEER = 'a' * 32, 'b' * 32, 'c' * 32
SOURCE = [{'start': 0, 'end': 1, 'text': 'Καλημέρα.'}]
TRANSLATIONS = {'en': [{**SOURCE[0], 'text': 'Good morning.'}]}
CHANGED = [{**SOURCE[0], 'text': 'Καλησπέρα.'}]


def journal():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute(
            'SELECT * FROM batch_queue_items ORDER BY position')]


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def restored(tmp_path, monkeypatch, request):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
        db.execute('CREATE TABLE encoding_probe (value TEXT)')
    for identifier, source, title in ((REMOVED, 'https://vimeo.com/12345671', 'Original title'),
                                      (PEER, 'https://vimeo.com/12345672', 'Peer title')):
        library.save(identifier, source, title, 'el', 'local_audio_ai', SOURCE, TRANSLATIONS)
    batch_store.create(BATCH, [dict(id=REMOVED, source='https://vimeo.com/12345671', title='Original title'),
                               dict(id=PEER, source='https://vimeo.com/12345672', title='Peer title')], {})
    for identifier in (REMOVED, PEER):
        batch_store.mark_item(identifier, 'done', library_id=identifier)
    batch_store.mark_batch(BATCH, 'done')
    payload, count = library_backup.make_backup()
    assert count == 2
    assert batch_store.delete_library_record(REMOVED)
    receipt = journal()
    assert batch_store.get(BATCH)['jobs'][0]['error'] == batch_store.REMOVED_ERROR
    assert library_backup.restore_backup(payload) == {'total': 2, 'imported': 1, 'already_present': 1}
    assert journal() == receipt
    return receipt


def fresh_process():
    """Read the actual on-disk database in a new interpreter, not a cleared cache."""
    code = ('import json, sys, pathlib, library, batch_store; '
            'library.DB_FILE = pathlib.Path(sys.argv[1]); '
            'print(json.dumps({"batch": batch_store.get(sys.argv[2]), '
            '"record": library.get(sys.argv[3]), "peer": library.get(sys.argv[4])}))')
    output = subprocess.run([sys.executable, '-c', code, str(library.DB_FILE), BATCH, REMOVED, PEER],
                            cwd=Path(library.__file__).parent, check=True, capture_output=True,
                            text=True, encoding='utf-8', timeout=20)
    return json.loads(output.stdout)


@pytest.mark.parametrize('segments', [SOURCE, CHANGED], ids=['rename', 'edit-source'])
def test_restored_edit_does_not_change_old_batch_receipt(restored, segments):
    before = library.get(REMOVED)
    peer = library.get(PEER)
    rev = library.update_revision(REMOVED, 'Νέος τίτλος', segments,
                                  expected_updated_at=before['updated_at'])
    assert rev > before['updated_at']
    saved = library.get(REMOVED)
    assert saved['title'] == 'Νέος τίτλος' and saved['segments'] == segments
    assert saved['translations'] == (TRANSLATIONS if segments == SOURCE else {})
    assert journal() == restored
    assert library.get(PEER) == peer
    reopened = fresh_process()
    assert reopened == {'batch': batch_store.get(BATCH), 'record': saved, 'peer': peer}
    assert reopened['batch']['jobs'][0]['title'] == 'Original title'
    assert reopened['batch']['jobs'][0]['library_id'] == ''
    assert reopened['batch']['jobs'][0]['error'] == batch_store.REMOVED_ERROR
    assert batch_store.mark_item(REMOVED, 'done', library_id=REMOVED) == 'error'
    assert journal() == restored


def test_repeated_delete_preserves_original_removal_receipt(restored):
    peer = library.get(PEER)
    assert batch_store.delete_library_record(REMOVED)
    assert journal() == restored
    assert not batch_store.delete_library_record(REMOVED)
    reopened = fresh_process()
    assert reopened == {'batch': batch_store.get(BATCH), 'record': None, 'peer': peer}
    assert reopened['batch']['jobs'][0]['error'] == batch_store.REMOVED_ERROR


def test_ordinary_linked_edit_still_mirrors_title(restored):
    record = library.get(PEER)
    rev = library.update_revision(PEER, 'Edited peer', SOURCE, expected_updated_at=record['updated_at'])
    current = journal()
    assert current[0] == restored[0]
    assert current[1][4] == 'Edited peer' and current[1][-1] == rev
    assert batch_store.get(BATCH)['jobs'][1]['library_id'] == PEER
