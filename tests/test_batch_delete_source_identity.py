"""A library-only same-ID record is not proof of the batch's source identity."""
import sqlite3

import pytest
import batch_store
import library

BID = 'a' * 32
JID = 'b' * 32
OTHER = 'c' * 32
SOURCE = 'https://vimeo.com/12345671'
DIFFERENT = 'https://vimeo.com/12345672'
SEGMENTS = [{'start': 0, 'end': 1, 'text': 'Καλημέρα. Good morning.'}]
UNREADABLE = 'Deleted library record had unreadable source identity; the batch transcript could not be verified.'


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def journal(request, tmp_path, monkeypatch):
    path = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(path) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', path)
    batch_store.create(BID, [dict(id=JID, source=SOURCE, title='Original'),
                             dict(id=OTHER, source=DIFFERENT, title='Sibling')], {})
    library.save(OTHER, DIFFERENT, 'Sibling', 'el', 'local_audio_ai', SEGMENTS)
    batch_store.mark_item(OTHER, 'done', library_id=OTHER)
    return request.param


def raw_item():
    with library._transaction() as db:
        return tuple(db.execute('SELECT * FROM batch_queue_items WHERE job_id=?', (JID,)).fetchone())


@pytest.mark.parametrize('state', ['queued', 'working', 'done'])
@pytest.mark.parametrize('source_kind', ['matching', 'different', 'equal-blob'])
def test_delete_classifies_source_before_discarding_it(journal, state, source_kind):
    library.save(JID, SOURCE, 'Original', 'el', 'local_audio_ai', SEGMENTS)
    if state != 'queued':
        batch_store.mark_item(JID, state, library_id=JID if state == 'done' else '')
    # Model a same-ID library-only restoration or damaged source storage.
    if source_kind != 'matching':
        with library._transaction() as db:
            db.execute('UPDATE transcripts SET source=? WHERE id=?',
                       (DIFFERENT if source_kind == 'different' else SOURCE.encode(journal), JID))
    sibling = library.get(OTHER)
    assert batch_store.delete_library_record(JID)
    assert library.get(JID) is None
    assert library.get(OTHER) == sibling
    first, second = batch_store.get(BID)['jobs']
    expected = {'matching': batch_store.REMOVED_ERROR,
                'different': batch_store.SOURCE_MISMATCH_ERROR,
                'equal-blob': UNREADABLE}[source_kind]
    assert (first['status'], first['error'], first['library_id']) == ('error', expected, '')
    assert second['status'] == 'done' and second['library_id'] == OTHER
    assert not batch_store.delete_library_record(JID)
    assert batch_store.claim_item(JID) == {'status': 'error', 'error': expected}
    # Reintroducing a valid library-only record must not resurrect the receipt.
    before = raw_item()
    library.save(JID, SOURCE, 'Restored', 'el', 'local_audio_ai', SEGMENTS)
    assert batch_store.mark_item(JID, 'done', library_id=JID) == 'error'
    assert library.update_revision(JID, 'Edited restored record', SEGMENTS) is not None
    assert raw_item() == before


@pytest.mark.parametrize('prior', ['removed', 'mismatch', 'provider failure'])
def test_delete_unrelated_restoration_preserves_terminal_receipt(journal, prior):
    error = {'removed': batch_store.REMOVED_ERROR,
             'mismatch': batch_store.SOURCE_MISMATCH_ERROR,
             'provider failure': 'Provider refused access.'}[prior]
    batch_store.mark_item(JID, 'error', error=error)
    library.save(JID, DIFFERENT, 'Restored unrelated recording', 'el', 'local_audio_ai', SEGMENTS)
    before = raw_item()
    assert batch_store.delete_library_record(JID)
    assert library.get(JID) is None
    assert raw_item() == before
    assert batch_store.claim_item(JID) == {'status': 'error', 'error': error}
    if prior != 'provider failure':
        assert batch_store.mark_item(JID, 'done', library_id=JID) == 'error'
        assert raw_item() == before


def test_actual_backup_restore_different_source(journal, tmp_path, monkeypatch):
    import library_backup
    import subprocess
    import sys
    original_db = library.DB_FILE
    with monkeypatch.context() as isolated:
        isolated.setattr(library, 'DB_FILE', tmp_path / 'other.sqlite3')
        library.save(JID, DIFFERENT, 'Ανεξάρτητη εγγραφή', 'el', 'local_audio_ai', SEGMENTS)
        archive, count = library_backup.make_backup()
        assert count == 1
    assert library_backup.restore_backup(archive)['imported'] == 1
    assert batch_store.get(BID)['jobs'][0]['error'] == batch_store.SOURCE_MISMATCH_ERROR
    assert batch_store.delete_library_record(JID)
    code = '''import sys, json
from pathlib import Path
import library, batch_store
library.DB_FILE = Path(sys.argv[1])
print(json.dumps(batch_store.get(sys.argv[2])))
'''
    import json
    observed = json.loads(subprocess.check_output([sys.executable, '-c', code, str(original_db), BID]))
    assert observed == batch_store.get(BID)
    assert observed['jobs'][0]['error'] == batch_store.SOURCE_MISMATCH_ERROR
    assert observed['jobs'][1]['library_id'] == OTHER


def test_journal_write_failure_rolls_back_library_delete(journal):
    library.save(JID, DIFFERENT, 'Restored unrelated recording', 'el', 'local_audio_ai', SEGMENTS)
    before = raw_item(), library.get(JID)
    with library._transaction() as db:
        db.execute("""CREATE TRIGGER reject_batch_receipt BEFORE UPDATE ON batch_queue_items
                    BEGIN SELECT RAISE(ABORT, 'controlled receipt failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match='controlled receipt failure'):
        batch_store.delete_library_record(JID)
    assert (raw_item(), library.get(JID)) == before
