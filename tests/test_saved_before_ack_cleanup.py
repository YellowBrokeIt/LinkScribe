"""Restart must preserve a saved-before-ack transcript even with blocked media."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

BATCH = 'a' * 32
FIRST, SECOND = '1' * 32, '2' * 32
URLS = ['https://vimeo.com/12345671', 'https://vimeo.com/12345672']
OPTIONS = dict(mode='audio', language='el', model='small', speakers=False,
               target='none', summary=False, highlights=False)
SEGMENTS = [{'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα.'}]


@pytest.mark.parametrize('state', ['saved', 'damaged', 'removed_before_worker', 'unsaved'])
def test_recovery_with_blocked_media(monkeypatch, tmp_path, state):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    batch_store.create(BATCH, [dict(id=i, source=u, title='Recording')
                              for i, u in zip([FIRST, SECOND], URLS)], OPTIONS)
    batch_store.mark_batch(BATCH, 'working')
    batch_store.mark_item(FIRST, 'working')
    if state != 'unsaved':
        library.save(FIRST, URLS[0], 'Saved recording', 'el', 'local_audio_ai', SEGMENTS)
    if state == 'damaged':
        with library._transaction() as db:
            db.execute("UPDATE transcripts SET segments='[[]]' WHERE id=?", (FIRST,))
    first_dir = app.DATA_DIR / FIRST
    first_dir.mkdir(parents=True)
    blocked = first_dir / 'audio.blocked'
    blocked.write_bytes(b'old blocked media')
    retained = first_dir / 'retained.txt'
    retained.write_bytes(b'user export')
    second_dir = app.DATA_DIR / SECOND
    second_dir.mkdir()
    stale = second_dir / 'audio.webm.part'
    stale.write_bytes(b'old partial download')
    unlink = Path.unlink

    def fail_blocked(path, *args, **kwargs):
        if path == blocked:
            raise PermissionError('private path')
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', fail_blocked)
    processed = []

    def submit(fn, *args):
        if state == 'removed_before_worker':
            # External DB removal without the normal API journal update.
            assert library.delete(FIRST)
        return fn(*args)

    monkeypatch.setattr(app.pool, 'submit', submit)

    def process(identifier, source, *args):
        processed.append(identifier)
        assert identifier == SECOND and not stale.exists()
        app._write_exports(identifier, SEGMENTS, 'el', 'local_audio_ai')

    monkeypatch.setattr(app, '_process_link', process)
    with TestClient(app.app) as site:
        stored = batch_store.get(BATCH)
        assert blocked.read_bytes() == b'old blocked media'
        assert retained.read_bytes() == b'user export'
        if state == 'unsaved':
            assert stored['status'] == 'error' and processed == []
            assert not app.jobs and not app.batches
            return
        assert stored['status'] == 'done'
        assert processed == [SECOND]
        assert library.get(SECOND)['segments'] == SEGMENTS
        assert stored['jobs'][0]['status'] == ('done' if state == 'saved' else 'error')
        app.jobs.clear()
        app.batches.clear()
        view = site.get(f'/api/batches/{BATCH}').json()
        assert view['completed'] == 2
        assert view['failed'] == int(state != 'saved')
        if state == 'saved':
            assert library.get(FIRST)['segments'] == SEGMENTS
            assert any('temporary media' in w.lower() for w in view['jobs'][0]['warnings'])
        else:
            assert 'temporary media' in view['jobs'][0]['error'].lower()
            assert 'private path' not in view['jobs'][0]['error']
        if state == 'damaged':
            with library._transaction() as db:
                assert db.execute('SELECT segments FROM transcripts WHERE id=?', (FIRST,)).fetchone()[0] == '[[]]'
        if state == 'removed_before_worker':
            assert library.get(FIRST) is None
