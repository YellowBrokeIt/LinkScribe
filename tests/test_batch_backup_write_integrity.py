from contextlib import contextmanager
import hashlib
import json
import sqlite3
import zipfile

import pytest

import app
import library_backup


class ShortWriter:
    def __init__(self, stream, fail_at, zero):
        self.stream = stream
        self.fail_at = fail_at
        self.zero = zero
        self.calls = 0

    def write(self, data):
        if data:
            self.calls += 1
            if self.calls == self.fail_at:
                return self.stream.write(data[:0 if self.zero else len(data) - 1])
        return self.stream.write(data)

    def __getattr__(self, name):
        return getattr(self.stream, name)


@pytest.fixture
def batch_snapshot(monkeypatch):
    item_id = 'a' * 32
    stored = {'status': 'done', 'options': {}, 'jobs': [
        {'id': item_id, 'position': 0, 'source': 'https://example.test/one', 'status': 'done', 'title': 'one', 'error': ''},
        {'id': 'b' * 32, 'position': 1, 'source': 'https://example.test/two', 'status': 'error', 'title': 'two', 'error': 'Unavailable'},
    ]}
    record = {'title': 'one', 'segments': [], 'processing_metadata': {'warnings': ['saved warning']}}
    released = []

    @contextmanager
    def snapshot(batch_id):
        try:
            yield stored, lambda key: record if key == item_id else None
        finally:
            released.append(batch_id)

    monkeypatch.setattr(app.batch_store, 'archive_snapshot', snapshot)
    monkeypatch.setattr(app.library_backup, '_validate_timed_enhancements', lambda *args: None)
    monkeypatch.setattr(app, '_exports', lambda *args, **kwargs: {'transcript.txt': 'Hello κόσμε'.encode()})
    return released


@pytest.fixture
def backup_snapshot(tmp_path, monkeypatch):
    path = tmp_path / 'library.sqlite'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE transcripts (id TEXT, title TEXT)')
        conn.execute('INSERT INTO transcripts VALUES (?, ?)', ('a' * 32, 'κόσμε'))
    connections = []

    def connect():
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        connections.append(conn)
        return conn

    monkeypatch.setattr(library_backup.library, '_connect', connect)
    monkeypatch.setattr(library_backup, '_read_backup_row', dict)
    monkeypatch.setattr(library_backup, '_validate_record', lambda record: record['id'])
    return path, connections


@pytest.mark.parametrize('fail_at', [1, 2, 5, 10])
@pytest.mark.parametrize('zero', [False, True])
def test_batch_short_write(tmp_path, batch_snapshot, fail_at, zero):
    with (tmp_path / 'batch.zip').open('w+b') as stream:
        with pytest.raises(OSError, match='Incomplete export write'):
            app._write_batch_archive('batch', ShortWriter(stream, fail_at, zero))
    assert batch_snapshot == ['batch']


@pytest.mark.parametrize('fail_at', [1, 2, 5, 10])
@pytest.mark.parametrize('zero', [False, True])
def test_backup_short_write(tmp_path, backup_snapshot, fail_at, zero):
    path, connections = backup_snapshot
    with (tmp_path / 'backup.zip').open('w+b') as stream:
        with pytest.raises(OSError, match='Incomplete backup write'):
            library_backup.write_backup(ShortWriter(stream, fail_at, zero))
    assert len(connections) == 1
    with pytest.raises(sqlite3.ProgrammingError):
        connections[0].execute('SELECT 1')
    with sqlite3.connect(path) as conn:
        assert conn.execute('SELECT title FROM transcripts').fetchone() == ('κόσμε',)


def test_batch_normal_archive(tmp_path, batch_snapshot):
    path = tmp_path / 'batch.zip'
    with path.open('w+b') as stream:
        app._write_batch_archive('batch', stream)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert archive.read('01_aaaaaaaa/transcript.txt') == 'Hello κόσμε'.encode()
        report = json.loads(archive.read('batch-report.json'))
        assert (report['total'], report['completed'], report['failed']) == (2, 2, 1)
        assert [(item['job_id'], item['journal_position']) for item in report['items']] == [('a' * 32, 0), ('b' * 32, 1)]
        assert report['items'][0]['warnings'] == ['saved warning']
        assert report['items'][1]['error'] == 'Unavailable'
    assert batch_snapshot == ['batch']


def test_backup_normal_archive(tmp_path, backup_snapshot):
    _, connections = backup_snapshot
    path = tmp_path / 'backup.zip'
    with path.open('w+b') as stream:
        assert library_backup.write_backup(stream) == 1
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        raw = archive.read('transcripts.json')
        manifest = json.loads(archive.read('manifest.json'))
        assert manifest['sha256'] == hashlib.sha256(raw).hexdigest()
        assert manifest['records'] == 1
        assert json.loads(raw)['records'] == [{'id': 'a' * 32, 'title': 'κόσμε'}]
    with pytest.raises(sqlite3.ProgrammingError):
        connections[0].execute('SELECT 1')
