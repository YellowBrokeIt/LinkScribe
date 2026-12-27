"""Keep the original journal order distinct from ZIP entry numbering."""
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BATCH = 'a' * 32
IDS = ['1' * 32, '2' * 32, '3' * 32]
SOURCE = [{'start': 0, 'end': 2, 'text': 'Καλημέρα κόσμε.'}]


def snapshot():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute('SELECT * FROM batch_queue_items ORDER BY job_id')]


@pytest.mark.parametrize('bad_position', [None, -1, 50, b'\xff'])
@pytest.mark.parametrize('damaged_record', [False, True])
def test_original_positions_survive_batch_archive_and_restart(tmp_path, monkeypatch, bad_position, damaged_record):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    items = [dict(id=i, source=f'https://vimeo.com/1234567{n}', title=f'Εγγραφή {n}')
             for n, i in enumerate(IDS)]
    batch_store.create(BATCH, items, {})
    for item in items:
        library.save(item['id'], item['source'], item['title'], 'el', 'saved', SOURCE)
        batch_store.mark_item(item['id'], 'done', library_id=item['id'])
    batch_store.mark_batch(BATCH, 'done')
    with library._transaction() as db:
        if bad_position is not None:
            db.execute('UPDATE batch_queue_items SET position=? WHERE job_id=?', (bad_position, IDS[0]))
        if damaged_record:
            db.execute('UPDATE transcripts SET segments=? WHERE id=?', ('{', IDS[1]))
    before = snapshot()
    expected_order = IDS if bad_position is None else IDS[1:] + IDS[:1]
    expected_positions = [0, 1, 2] if bad_position is None else [1, 2, None]
    response = TestClient(app.app).get(f'/api/batches/{BATCH}/download')
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read('batch-report.json'))
        assert [i['job_id'] for i in report['items']] == expected_order
        assert [i['journal_position'] for i in report['items']] == expected_positions
        assert [i['number'] for i in report['items']] == [1, 2, 3]
        for entry in report['items']:
            if entry['journal_position'] is None:
                assert batch_store.UNREADABLE_ITEM_POSITION in entry['warnings']
            prefix = f"{entry['number']:02d}_{entry['job_id'][:8]}"
            if damaged_record and entry['job_id'] == IDS[1]:
                assert entry['status'] == 'error'
                assert not any(n.startswith(prefix + '/') for n in archive.namelist())
            else:
                assert SOURCE[0]['text'] in archive.read(prefix + '/transcript.txt').decode('utf-8')
        assert report['completed'] == 3
        assert report['failed'] == int(damaged_record)
    code = ('import sys, pathlib, app, library; '
            'library.DB_FILE=pathlib.Path(sys.argv[1]); '
            'sys.stdout.buffer.write(app._batch_archive(sys.argv[2]))')
    fresh = subprocess.run([sys.executable, '-c', code, str(library.DB_FILE), BATCH],
                           cwd=Path(app.__file__).parent, check=True, capture_output=True, timeout=30)
    with zipfile.ZipFile(io.BytesIO(fresh.stdout)) as restarted:
        assert json.loads(restarted.read('batch-report.json')) == report
    assert snapshot() == before
