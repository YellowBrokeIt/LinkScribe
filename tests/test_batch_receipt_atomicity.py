"""Batch journal and receipt atomicity with real SQLite, no worker/model access."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import threading
import pytest
import library
import batch_store


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / 'library.sqlite3'
    monkeypatch.setattr(library, 'DB_FILE', path)
    return path


def items(*ids):
    return [{'id': i, 'source': 'https://vimeo.com/123456789', 'title': 'Owned fixture'} for i in ids]


def submit(key, identifier, children, options=None):
    batch_store.create(identifier, children, options or {}, key)


def counts(db):
    with sqlite3.connect(db) as conn:
        return tuple(conn.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                     for table in ('batch_queue', 'batch_queue_items'))


def test_item_conflict_rolls_back_receipt(db):
    batch_store.create('original', items('existing'), {})
    with pytest.raises(sqlite3.IntegrityError):
        submit('a'*32, 'failed', items('new', 'existing'))
    assert library.get_submission('a'*32) is None
    assert counts(db) == (1, 1)
    submit('a'*32, 'retry', items('new'))
    assert library.get_submission('a'*32) == {'kind':'batch','id':'retry'}
    assert counts(db) == (2, 2)


def test_parent_insert_failure_rolls_back_receipt(db):
    batch_store.create('original', items('existing'), {})
    with pytest.raises(sqlite3.IntegrityError):
        submit('b'*32, 'original', items('new'))
    assert library.get_submission('b'*32) is None
    assert counts(db) == (1, 1)


def test_invalid_options_no_orphan(db):
    with pytest.raises(ValueError):
        submit('c'*32, 'invalid', items('child'), {'bad': float('nan')})
    assert library.get_submission('c'*32) is None


def test_success_and_cross_kind_duplicate(db):
    submit('d'*32, 'batch', items('one','two'))
    assert library.get_submission('d'*32) == {'kind':'batch','id':'batch'}
    assert not library.reserve_submission('d'*32, 'link', 'other')
    assert library.reserve_submission('e'*32, 'upload', 'upload-id')
    with pytest.raises(batch_store.SubmissionReceiptConflict):
        submit('e'*32, 'rejected', items('three'))
    assert library.get_submission('e'*32) == {'kind':'upload','id':'upload-id'}
    assert counts(db) == (1,2)


def test_concurrent_batch_claims(db):
    batch_store.create('legacy', items('legacy-child'), {})
    library.get_submission('f'*32)
    barrier = threading.Barrier(8)
    def claim(n):
        barrier.wait(timeout=10)
        try:
            submit('f'*32, f'batch-{n}', items(f'child-{n}'))
        except batch_store.SubmissionReceiptConflict:
            return None
        return f'batch-{n}'
    with ThreadPoolExecutor(max_workers=8) as pool:
        winners = [v for v in pool.map(claim,range(8)) if v is not None]
    assert len(winners)==1
    assert library.get_submission('f'*32)=={'kind':'batch','id':winners[0]}
    assert counts(db)==(2,2)


def test_no_key_legacy(db):
    submit(None,'legacy',items('child'))
    assert counts(db)==(1,1)
    assert library.get_submission('a'*32) is None
