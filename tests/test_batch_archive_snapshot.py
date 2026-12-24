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


@pytest.mark.parametrize('column', ['segments', 'translations', 'summary'])
@pytest.mark.parametrize('identifier', [FIRST, SECOND])
def test_corrupt_json_in_one_saved_item_does_not_hide_other_batch_exports(completed, column, identifier):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    # Simulate damaged stored JSON on disk, not a provider/model failure.
    with library._transaction() as conn:
        conn.execute(f'UPDATE transcripts SET {column}=? WHERE id=?', ('{', identifier))
        before = [tuple(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')]
    journal_before = batch_store.get(BATCH)
    site = FastAPI()
    site.get('/api/batches/{batch_id}/download')(app.batch_download)
    with TestClient(site, raise_server_exceptions=False) as client:
        response = client.get(f'/api/batches/{BATCH}/download')
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.testzip() is None
        report = json.loads(archive.read('batch-report.json'))
        optional_decode_damage = column != 'segments'
        assert report['completed'] == 2 and report['failed'] == (0 if optional_decode_damage else 1)
        affected = report['items'][0 if identifier == FIRST else 1]
        kept = report['items'][1 if identifier == FIRST else 0]
        assert affected['library_id'] == identifier
        if optional_decode_damage:
            assert affected['status'] == 'done'
            assert any(f'Saved {column} could not be decoded' in warning for warning in affected['warnings'])
            damaged_prefix = '01_11111111' if identifier == FIRST else '02_22222222'
            assert 'Αρχικό κείμενο' in archive.read(f'{damaged_prefix}/transcript.txt').decode('utf-8')
            withheld = 'translation_' if column == 'translations' else 'summary.'
            assert not any(name.startswith(f'{damaged_prefix}/{withheld}') for name in archive.namelist())
        else:
            assert affected['status'] == 'error'
            assert 'could not be read' in affected['error'] and 'not changed' in affected['error']
        assert kept['status'] == 'done' and kept['warnings'] == ['Αρχική προειδοποίηση']
        prefix = '02_22222222' if identifier == FIRST else '01_11111111'
        assert 'Αρχικό κείμενο' in archive.read(f'{prefix}/transcript.txt').decode('utf-8')
        assert len([name for name in archive.namelist() if name.endswith('/transcript.txt')]) == (2 if optional_decode_damage else 1)
    assert batch_store.get(BATCH) == journal_before
    with library._transaction() as conn:
        assert [tuple(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')] == before


@pytest.mark.parametrize('identifier', [FIRST, SECOND])
@pytest.mark.parametrize('damage, retained', [
    ('{', []),
    (b'\xff', []),
    ('[]', []),
    (json.dumps({'warnings': ['Αρχική προειδοποίηση'], 'nested': {'token': 'invalid'}}),
     ['Αρχική προειδοποίηση']),
])
def test_optional_metadata_damage_preserves_complete_batch_exports(completed, identifier, damage, retained):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    segments = [{'start': 0.0, 'end': 1.0, 'text': 'Αρχικό κείμενο', 'speaker': 'Speaker 1'}]
    translated = [{**segments[0], 'text': 'Original text'}]
    summary = {'summary': 'Original text.', 'key_points': ['Original text'],
               'chapters': [{'start': 0.0, 'title': 'Introduction'}]}
    with library._transaction() as conn:
        conn.execute('UPDATE transcripts SET segments=?, translations=?, summary=?',
                     (json.dumps(segments), json.dumps({'en': translated}), json.dumps(summary)))
    site = FastAPI()
    site.get('/api/batches/{batch_id}/download')(app.batch_download)

    def download():
        with TestClient(site, raise_server_exceptions=False) as client:
            response = client.get(f'/api/batches/{BATCH}/download')
        assert response.status_code == 200, response.text
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            assert archive.testzip() is None
            return {name: archive.read(name) for name in archive.namelist()}

    baseline = download()
    with library._transaction() as conn:
        conn.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?', (damage, identifier))
        before = [tuple(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')]
    journal_before = batch_store.get(BATCH)
    actual = download()
    assert actual.keys() == baseline.keys()
    report = json.loads(actual['batch-report.json'])
    original_report = json.loads(baseline['batch-report.json'])
    assert report['completed'] == 2 and report['failed'] == 0
    damaged_index = 0 if identifier == FIRST else 1
    damaged = report['items'][damaged_index]
    assert damaged['status'] == 'done' and damaged['library_id'] == identifier and not damaged['error']
    notice = 'Saved processing metadata could not be fully read; the library record was not changed.'
    assert damaged['warnings'] == retained + [notice]
    assert report['items'][1 - damaged_index] == original_report['items'][1 - damaged_index]
    prefix = '01_11111111' if identifier == FIRST else '02_22222222'
    assert {f'{prefix}/{name}' for name in (
        'transcript.txt', 'transcript.json', 'transcript.srt', 'transcript.vtt',
        'translation_en.txt', 'translation_en.json', 'translation_en.srt', 'translation_en.vtt',
        'summary.md', 'summary.json',
    )} <= actual.keys()
    metadata_file = f'{prefix}/transcript.json'
    exported = json.loads(actual[metadata_file])
    original = json.loads(baseline[metadata_file])
    assert exported.pop('processing_metadata') == {'warnings': retained + [notice]}
    original.pop('processing_metadata')
    assert exported == original and exported['segments'] == segments
    for name in baseline.keys() - {'batch-report.json', metadata_file}:
        assert actual[name] == baseline[name], name
    assert batch_store.get(BATCH) == journal_before
    with library._transaction() as conn:
        assert [tuple(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')] == before
