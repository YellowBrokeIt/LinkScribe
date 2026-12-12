"""Unreadable child display metadata must not hide intact transcripts or stop startup."""
import io
import json
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BAD, GOOD = 'a' * 32, 'b' * 32
IDS = ['1' * 32, '2' * 32, '3' * 32]
OPTIONS = dict(mode='audio', language='el', model='small', speakers=False,
               target='none', summary=False, highlights=False)
SEG = {'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα', 'speaker': 'Speaker 1'}


def setup_journal(monkeypatch, tmp_path, encoding):
    db = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
    monkeypatch.setattr(library, 'DB_FILE', db)
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    items = [dict(id=i, source=f'https://vimeo.com/{12345671+n}', title='Ελληνικά 🙂')
             for n, i in enumerate(IDS)]
    batch_store.create(BAD, items[:2], OPTIONS)
    batch_store.create(GOOD, items[2:], OPTIONS)
    for item in items[:2]:
        library.save(item['id'], item['source'], item['title'], 'el', 'local_audio_ai', [SEG])
        batch_store.mark_item(item['id'], 'done', library_id=item['id'])
    return items


def raw_children():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute('''SELECT job_id, typeof(source), hex(source), typeof(title), hex(title),
            typeof(error), hex(error), status, library_id, updated_at FROM batch_queue_items ORDER BY job_id''')]


def archive_contents():
    with zipfile.ZipFile(io.BytesIO(app._batch_archive(BAD))) as z:
        assert z.testzip() is None
        return {name: z.read(name) for name in z.namelist()}


@pytest.mark.parametrize('column', ['source', 'title', 'error'])
@pytest.mark.parametrize('encoding,storage', [('UTF-8','text'), ('UTF-8','blob'),
    ('UTF-16le','blob'), ('UTF-16be','blob')])
def test_damaged_child_metadata_is_explicit_non_destructive_and_other_work_survives(monkeypatch, tmp_path, encoding, storage, column):
    setup_journal(monkeypatch, tmp_path, encoding)
    baseline = archive_contents()
    healthy = batch_store.get(GOOD)
    bad = batch_store.get(BAD)
    with library._transaction() as conn:
        expression = 'CAST(? AS TEXT)' if storage == 'text' else '?'
        conn.execute(f'UPDATE batch_queue_items SET {column}={expression} WHERE job_id=?', (b'\xff', IDS[0]))
    before = raw_children()
    expected_notice = 'Saved batch item source, title, error or status could not be read; stored item data was not changed.'
    # The previously unhandled sqlite3 decoding error aborted the entire read.
    projected = batch_store.get(BAD)
    assert projected['jobs'][0]['journal_warning'] == expected_notice
    assert projected['jobs'][0]['id'] == IDS[0]
    assert projected['jobs'][0]['status'] == 'done'
    assert projected['jobs'][0]['library_id'] == IDS[0]
    assert projected['jobs'][1] == bad['jobs'][1]
    assert batch_store.get(GOOD) == healthy
    for read in (batch_store.recent, batch_store.unfinished):
        assert {b['id']: b for b in read()} == {BAD: projected, GOOD: healthy}
    assert raw_children() == before
    submitted = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: submitted.append(args))
    app._restore_pending_batches()
    assert [args[0] for args in submitted] == [GOOD]
    assert batch_store.get(BAD)['status'] == 'error'
    assert raw_children() == before
    # No lifespan invocation: recovery was exercised explicitly above.
    client = TestClient(app.app)
    detail = client.get(f'/api/batches/{BAD}')
    assert detail.status_code == 200
    assert expected_notice in detail.json()['jobs'][0]['warnings']
    assert detail.json()['jobs'][1]['warnings'] == []
    history = client.get('/api/batches').json()['items']
    assert next(item for item in history if item['id'] == BAD)['with_warnings'] == 1
    exported = archive_contents()
    manifest = json.loads(exported.pop('batch-report.json'))
    assert manifest['items'][0]['status'] == 'done'
    assert expected_notice in manifest['items'][0]['warnings']
    baseline.pop('batch-report.json')
    assert exported == baseline
    assert raw_children() == before


def test_failed_and_pending_items_are_not_reclassified_or_resubmitted(monkeypatch, tmp_path):
    setup_journal(monkeypatch, tmp_path, 'UTF-8')
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue_items SET status='error', library_id='', error=CAST(X'FF' AS TEXT) WHERE job_id=?", (IDS[0],))
        conn.execute("UPDATE batch_queue_items SET status='working', library_id='', title=CAST(X'FF' AS TEXT) WHERE job_id=?", (IDS[1],))
    before = raw_children()
    submitted = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: submitted.append(args))
    app._restore_pending_batches()
    assert [args[0] for args in submitted] == [GOOD]
    assert raw_children() == before
    detail = TestClient(app.app).get(f'/api/batches/{BAD}').json()
    assert [item['status'] for item in detail['jobs']] == ['error', 'working']
    assert all(item['warnings'] == [batch_store.UNREADABLE_ITEM_METADATA] for item in detail['jobs'])
    assert detail['stage'] == batch_store.UNREADABLE_ITEM_METADATA
    exported = archive_contents()
    manifest = json.loads(exported['batch-report.json'])
    assert manifest['items'][0]['status'] == 'error'
    assert not any(name.startswith('01_') for name in exported)
    assert manifest['items'][1]['status'] == 'done'  # saved-before-acknowledgement export only
    assert manifest['items'][1]['journal_status'] == 'working'
    assert batch_store.UNREADABLE_ITEM_METADATA in manifest['items'][1]['warnings']
    assert any(name.startswith('02_') for name in exported)
    assert raw_children() == before


def test_worker_refuses_damaged_snapshot_before_media_or_acknowledgement(monkeypatch, tmp_path):
    items = setup_journal(monkeypatch, tmp_path, 'UTF-8')
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue_items SET title=CAST(X'FF' AS TEXT) WHERE job_id=?", (IDS[2],))
    before = raw_children()
    batch = app.Batch(id=GOOD, workdir=tmp_path / 'unused', job_ids=[IDS[2]])
    app.batches[GOOD] = batch
    monkeypatch.setattr(app, '_guarded_worker', lambda *args: pytest.fail('must not fetch media'))
    app._guarded_batch(GOOD, [app.parse_source(items[2]['source'])], 'audio', 'el', 'small', False, 'none', False)
    assert batch.status == 'error'
    assert batch_store.get(GOOD)['status'] == 'error'
    assert raw_children() == before


@pytest.mark.parametrize('expression', ["CAST(X'FF' AS TEXT)", "X'717565756564'"])
def test_damaged_parent_status_is_visible_preserved_and_exportable(monkeypatch, tmp_path, expression):
    items = setup_journal(monkeypatch, tmp_path, 'UTF-8')
    baseline = archive_contents()
    with library._transaction() as conn:
        conn.execute(f'UPDATE batch_queue SET status={expression} WHERE id=?', (BAD,))

    def raw_parents():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute('SELECT id, typeof(status), hex(status), updated_at FROM batch_queue ORDER BY id')]

    before, children = raw_parents(), raw_children()
    submitted = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: submitted.append(args))
    app._restore_pending_batches()
    assert [args[0] for args in submitted] == [GOOD]
    batch = app.Batch(id=BAD, workdir=tmp_path / 'unused', job_ids=IDS[:2])
    batch.status = 'working'
    app.batches[BAD] = batch
    client = TestClient(app.app)
    detail = client.get(f'/api/batches/{BAD}').json()
    assert detail['status'] == 'error'
    assert detail['stage'] == batch_store.UNREADABLE_BATCH_STATUS
    history = client.get('/api/batches').json()['items']
    assert next(item for item in history if item['id'] == BAD)['status'] == 'error'
    response = client.get(f'/api/batches/{BAD}/download')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        exported = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(exported.pop('batch-report.json'))
    assert manifest['batch_status_warning'] == batch_store.UNREADABLE_BATCH_STATUS
    assert manifest['batch_status'] == 'error'
    baseline.pop('batch-report.json')
    assert exported == baseline
    monkeypatch.setattr(app, '_guarded_worker', lambda *args: pytest.fail('must not fetch media'))
    app._guarded_batch(BAD, [app.parse_source(item['source']) for item in items[:2]],
                       'audio', 'el', 'small', False, 'none', False)
    assert batch.status == 'error'
    assert raw_parents() == before
    assert raw_children() == children
