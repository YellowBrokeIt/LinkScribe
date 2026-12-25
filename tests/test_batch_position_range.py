"""An integer outside the original batch extent is damaged order metadata."""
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
SEG = {'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα'}
NOTICE = batch_store.UNREADABLE_ITEM_POSITION


@pytest.mark.parametrize('position', [2, 20, 2**63 - 1])
@pytest.mark.parametrize('terminal', [True, False])
def test_out_of_extent_position_is_not_resumed(monkeypatch, tmp_path, position, terminal):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    items = [dict(id=i, source=f'https://vimeo.com/{12345671+n}', title='Ελληνικά')
             for n, i in enumerate(IDS)]
    batch_store.create(BAD, items[:2], OPTIONS)
    batch_store.create(GOOD, items[2:], OPTIONS)
    if terminal:
        library.save(IDS[0], items[0]['source'], items[0]['title'], 'el', 'local_audio_ai', [SEG])
        batch_store.mark_item(IDS[0], 'done', library_id=IDS[0])
    healthy = batch_store.get(GOOD)
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue_items SET position=? WHERE job_id=?', (position, IDS[0]))
    def raw():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute('SELECT * FROM batch_queue_items ORDER BY job_id')]
    before = raw()
    stored = batch_store.get(BAD)
    assert [row['position'] for row in stored['jobs']] == [1, None]
    damaged = stored['jobs'][-1]
    assert damaged['id'] == IDS[0] and damaged['journal_warning'] == NOTICE
    assert damaged['status'] == ('done' if terminal else 'queued')
    assert 'journal_warning' not in stored['jobs'][0]
    assert batch_store.get(GOOD) == healthy
    with pytest.raises(ValueError, match=NOTICE):
        batch_store.claim_item(IDS[0])
    with pytest.raises(ValueError, match=NOTICE):
        batch_store.mark_item(IDS[0], 'error', error='Must not overwrite')
    assert raw() == before
    submitted = []
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: submitted.append(args))
    app._restore_pending_batches()
    assert [args[0] for args in submitted] == [GOOD]
    assert batch_store.get(BAD)['status'] == 'error'
    assert raw() == before
    client = TestClient(app.app)
    detail = client.get(f'/api/batches/{BAD}')
    assert detail.status_code == 200
    assert NOTICE in detail.json()['jobs'][-1]['warnings']
    response = client.get(f'/api/batches/{BAD}/download')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read('batch-report.json'))
        assert NOTICE in report['items'][-1]['warnings']
        if terminal:
            transcript = archive.read(f'02_{IDS[0][:8]}/transcript.txt').decode('utf-8')
            assert SEG['text'] in transcript
    assert raw() == before


def test_normal_position_sequence_and_transcript_deletion(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    items = [dict(id=i, source=f'https://vimeo.com/{12345671+n}', title='Owned')
             for n, i in enumerate(IDS)]
    batch_store.create(BAD, items, OPTIONS)
    library.save(IDS[1], items[1]['source'], items[1]['title'], 'el', 'local_audio_ai', [SEG])
    batch_store.mark_item(IDS[1], 'done', library_id=IDS[1])
    assert batch_store.delete_library_record(IDS[1])
    stored = batch_store.get(BAD)
    assert [row['position'] for row in stored['jobs']] == [0, 1, 2]
    assert not any(row.get('journal_warning') for row in stored['jobs'])
    assert batch_store.claim_item(IDS[2]) is None
