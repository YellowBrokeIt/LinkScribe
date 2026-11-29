"""Batch ZIPs must represent a single durable revision during concurrent changes."""
import io
import json
import sqlite3
import zipfile

import pytest

import app
import batch_store
import library


BATCH = 'a' * 32
FIRST, SECOND = '1' * 32, '2' * 32


@pytest.fixture
def completed(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    items = [dict(id=identifier, source=f'https://vimeo.com/{12345670 + i}',
                  title=f'Αρχικό {i}') for i, identifier in enumerate((FIRST, SECOND), 1)]
    batch_store.create(BATCH, items, {})
    for item in items:
        library.save(item['id'], item['source'], item['title'], 'el', 'local_audio_ai',
                     [{'start': 0.0, 'end': 1.0, 'text': 'Αρχικό κείμενο'}],
                     processing_metadata={'warnings': ['Αρχική προειδοποίηση']})
        assert batch_store.mark_item(item['id'], 'done', library_id=item['id']) == 'done'
    batch_store.mark_batch(BATCH, 'done')


def read_archive():
    with zipfile.ZipFile(io.BytesIO(app._batch_archive(BATCH))) as archive:
        report = json.loads(archive.read('batch-report.json'))
        texts = {name: archive.read(name).decode('utf-8') for name in archive.namelist()
                 if name.endswith('/transcript.txt')}
    return report, texts


@pytest.mark.parametrize('change', ['edit', 'delete'])
def test_archive_keeps_snapshot_during_concurrent_change(completed, monkeypatch, change):
    original = app._exports
    calls = []

    def exports(record, *args, **kwargs):
        calls.append(record['title'])
        if len(calls) == 1:
            if change == 'edit':
                assert library.update(SECOND, 'Διορθωμένο',
                                      [{'start': 0.0, 'end': 1.0, 'text': 'Νέο κείμενο'}])
            else:
                assert batch_store.delete_library_record(SECOND)
        return original(record, *args, **kwargs)

    monkeypatch.setattr(app, '_exports', exports)
    report, texts = read_archive()
    assert report['failed'] == 0
    assert report['items'][1]['title'] == 'Αρχικό 2'
    assert report['items'][1]['warnings'] == ['Αρχική προειδοποίηση']
    assert 'Αρχικό κείμενο' in texts['02_22222222/transcript.txt']
    assert len(texts) == 2
    # A new download must observe the committed change, not a stale cache.
    report, texts = read_archive()
    if change == 'edit':
        assert report['items'][1]['title'] == 'Διορθωμένο'
        assert 'Νέο κείμενο' in texts['02_22222222/transcript.txt']
    else:
        assert report['failed'] == 1
        assert report['items'][1]['error'] == batch_store.REMOVED_ERROR
        assert len(texts) == 1


def test_snapshot_releases_connection_on_export_failure(completed, monkeypatch):
    original = library._connect
    connections = []

    def connect():
        conn = original()
        connections.append(conn)
        return conn

    def fail(*args, **kwargs):
        raise OSError('injected export failure')

    monkeypatch.setattr(library, '_connect', connect)
    monkeypatch.setattr(app, '_exports', fail)
    with pytest.raises(OSError, match='injected export failure'):
        read_archive()
    assert connections
    for conn in connections:
        with pytest.raises(sqlite3.ProgrammingError) as exc:
            conn.execute('SELECT 1')
        assert 'closed' in str(exc.value).lower()
