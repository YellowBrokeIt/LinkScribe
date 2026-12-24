"""A blocked temporary file from a terminal item cannot abandon pending siblings."""
import io
import json
from pathlib import Path
import zipfile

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


@pytest.mark.parametrize('terminal', ['done', 'error'])
def test_terminal_cleanup_failure_does_not_abandon_interrupted_batch(monkeypatch, tmp_path, terminal):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    batch_store.create(BATCH, [dict(id=identifier, source=source, title='Recording')
                              for identifier, source in zip([FIRST, SECOND], URLS)], OPTIONS)
    batch_store.mark_batch(BATCH, 'working')
    if terminal == 'done':
        library.save(FIRST, URLS[0], 'Saved recording', 'el', 'local_audio_ai', SEGMENTS,
                     processing_metadata={'warnings': ['Prior warning.']})
        batch_store.mark_item(FIRST, 'done', library_id=FIRST)
    else:
        batch_store.mark_item(FIRST, 'error', error='Source refused access.')
    directory = app.DATA_DIR / FIRST
    directory.mkdir(parents=True)
    blocked = directory / 'audio.blocked'
    blocked.write_bytes(b'old blocked media')
    removable = directory / 'audio.webm.part'
    removable.write_bytes(b'old removable media')
    retained = directory / 'retained-export.txt'
    retained.write_bytes(b'previous user export')
    pending = app.DATA_DIR / SECOND
    pending.mkdir()
    stale = pending / 'audio.webm.part'
    stale.write_bytes(b'interrupted download')
    unlink = Path.unlink

    def fail_blocked(path, *args, **kwargs):
        if path == blocked:
            raise PermissionError('private filesystem details')
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'unlink', fail_blocked)
    processed = []

    def process(identifier, source, *args):
        processed.append(identifier)
        assert identifier == SECOND and source.url == URLS[1]
        assert not stale.exists(), 'Pending download must still be cleaned before inference.'
        app._write_exports(identifier, SEGMENTS, 'el', 'local_audio_ai')

    monkeypatch.setattr(app, '_process_link', process)
    with TestClient(app.app) as site:  # actual ASGI startup recovery
        assert processed == [SECOND]
        assert blocked.read_bytes() == b'old blocked media'
        assert not removable.exists()
        assert retained.read_bytes() == b'previous user export'
        stored = batch_store.get(BATCH)
        assert stored['status'] == 'done'
        assert [item['status'] for item in stored['jobs']] == [terminal, 'done']
        assert library.get(SECOND)['segments'] == SEGMENTS
        # Drop the live cache and verify the durable journal/library/API.
        app.jobs.clear()
        app.batches.clear()
        view = site.get(f'/api/batches/{BATCH}').json()
        assert view['completed'] == 2 and view['failed'] == int(terminal == 'error')
        if terminal == 'done':
            record = library.get(FIRST)
            assert record['segments'] == SEGMENTS
            warnings = record['processing_metadata']['warnings']
            assert warnings[0] == 'Prior warning.'
            assert any('temporary media' in warning.lower() for warning in warnings)
            assert warnings == view['jobs'][0]['warnings']
            assert 'private' not in ' '.join(warnings)
        else:
            assert library.get(FIRST) is None
            assert 'Source refused access.' in view['jobs'][0]['error']
            assert 'temporary media' in view['jobs'][0]['error'].lower()
            assert 'private' not in view['jobs'][0]['error']
        with zipfile.ZipFile(io.BytesIO(site.get(f'/api/batches/{BATCH}/download').content)) as archive:
            report = json.loads(archive.read('batch-report.json'))
            assert report['completed'] == 2
            assert report['failed'] == int(terminal == 'error')
            assert sum(n.endswith('/transcript.txt') for n in archive.namelist()) == 2 - int(terminal == 'error')
