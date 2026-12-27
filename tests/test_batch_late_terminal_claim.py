"""A terminal claim after the first library read must not lose a saved result."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
from sources import parse_source


BID = 'a' * 32
IDS = ['1' * 32, '2' * 32]
URLS = ['https://vimeo.com/12345671', 'https://vimeo.com/12345672']
OPTIONS = dict(mode='audio', language='el', model='tiny', speakers=False,
               target='none', summary=False, highlights=False)
SEGMENTS = [{'start': 0, 'end': 1.5, 'text': 'Καλημέρα. Good morning.'}]


@pytest.mark.parametrize('state', ['done', 'missing', 'damaged', 'error', 'removed', 'deleted_after_read'])
def test_terminal_claim_rechecks_saved_result(tmp_path, monkeypatch, state):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    items = [dict(id=jid, source=url, title='Pending') for jid, url in zip(IDS, URLS)]
    batch_store.create(BID, items, OPTIONS)
    app.batches[BID] = app.Batch(id=BID, workdir=tmp_path, job_ids=IDS)
    for item in items:
        workdir = tmp_path / item['id']
        workdir.mkdir()
        (workdir / 'audio.webm.part').write_bytes(b'old media')
        app.jobs[item['id']] = app.Job(id=item['id'], workdir=workdir,
            source=item['source'], title=item['title'], batch_id=BID)

    def raw_first():
        with library._transaction() as conn:
            row = conn.execute('SELECT title, CAST(segments AS BLOB), updated_at FROM transcripts WHERE id=?',
                               (IDS[0],)).fetchone()
            return tuple(row) if row is not None else None

    def save(jid, url):
        library.save(jid, url, 'Επεξεργασμένο transcript', 'el', 'local_audio_ai', SEGMENTS)

    original_claim = batch_store.claim_item
    original_mark = batch_store.mark_item
    processed, before, claims = [], [], []

    def claim(jid, **kwargs):
        claims.append(jid)
        if jid == IDS[0]:
            # This is after the worker's first missing-record lookup. The
            # other completion is a real committed SQLite result, not a mock.
            save(jid, URLS[0])
            if state == 'error':
                original_mark(jid, 'error', error='Provider refused access')
            else:
                original_mark(jid, 'done', library_id=jid)
                if state == 'removed':
                    assert batch_store.delete_library_record(jid)
                    save(jid, URLS[0])  # library-only restoration
                elif state in ('missing', 'damaged'):
                    with library._transaction() as conn:
                        if state == 'missing':
                            conn.execute('DELETE FROM transcripts WHERE id=?', (jid,))
                        else:
                            conn.execute("UPDATE transcripts SET segments='{' WHERE id=?", (jid,))
            before.append(raw_first())
        return original_claim(jid, **kwargs)

    def acknowledge(jid, status, **kwargs):
        if jid == IDS[0] and state == 'deleted_after_read' and status == 'done':
            assert batch_store.delete_library_record(jid)
            before[:] = [None]
        return original_mark(jid, status, **kwargs)

    def process(jid, source, *args):
        processed.append(jid)
        save(jid, source.url)
        app._complete_job(jid, library.get(jid))

    monkeypatch.setattr(batch_store, 'claim_item', claim)
    monkeypatch.setattr(batch_store, 'mark_item', acknowledge)
    monkeypatch.setattr(app, '_process_link', process)
    app._process_batch(BID, list(map(parse_source, URLS)), 'audio', 'el', 'tiny', False, 'none', False)
    assert claims == IDS and processed == IDS[1:]
    if state == 'deleted_after_read':
        assert before == [None]  # must actually reach the post-read deletion fence
    assert raw_first() == before[0]
    assert all(not list(job.workdir.glob('audio.*')) for job in app.jobs.values())
    expected = 'done' if state == 'done' else 'error'
    first, second = batch_store.get(BID)['jobs']
    assert first['status'] == expected and second['status'] == 'done'
    assert first['library_id'] == (IDS[0] if expected == 'done' else '')
    if state == 'damaged':
        assert 'library record was not changed' in first['error']
    elif state == 'error':
        assert first['error'] == 'Provider refused access'
    elif state in ('missing', 'removed', 'deleted_after_read'):
        assert first['error'] == batch_store.REMOVED_ERROR
    else:
        assert first['title'] == 'Επεξεργασμένο transcript'
        assert app.jobs[IDS[0]].preview == SEGMENTS[0]['text']
    client = TestClient(app.app)
    for _ in range(2):
        response = client.get(f'/api/batches/{BID}')
        assert response.status_code == 200
        detail = response.json()
        assert (detail['status'], detail['completed'], detail['failed']) == ('done', 2, int(expected == 'error'))
        assert detail['jobs'][0]['status'] == expected
        archive_response = client.get(f'/api/batches/{BID}/download')
        assert archive_response.status_code == 200
        with zipfile.ZipFile(io.BytesIO(archive_response.content)) as archive:
            report = json.loads(archive.read('batch-report.json'))
            assert report['failed'] == int(expected == 'error')
            names = [name for name in archive.namelist() if name.endswith('/transcript.txt')]
            assert len(names) == (2 if expected == 'done' else 1)
            assert all(SEGMENTS[0]['text'] in archive.read(name).decode() for name in names)
        app.jobs.clear()
        app.batches.clear()
