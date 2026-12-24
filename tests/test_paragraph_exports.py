"""Text downloads and edits must preserve paragraph boundaries; cues stay single-line."""
import io
import zipfile

from fastapi.testclient import TestClient

import app
import batch_store
import library
import library_backup


def test_paragraphs_survive_saved_exports_preview_and_batch(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    source = [{'start': 0, 'end': 3, 'text': 'Πρώτο.\n\nΔεύτερο.', 'speaker': 'Ομιλητής 1'},
              {'start': 4, 'end': 5, 'text': 'Τέλος.'}]
    translation = [{**source[0], 'text': 'First.\n\nSecond.'}, {**source[1], 'text': 'End.'}]
    job = app._new_job('uploaded:sample.wav', 'Paragraph test')
    app._write_exports(job.id, source, 'el', 'local_audio_ai', translations={'en': translation})
    expected_source = 'Ομιλητής 1: Πρώτο.\n\nΔεύτερο.\nΤέλος.\n'.encode()
    expected_translation = 'Ομιλητής 1: First.\n\nSecond.\nEnd.\n'.encode()
    assert library.get(job.id)['segments'] == source
    client = TestClient(app.app)
    for prefix in (f'/api/jobs/{job.id}/download', f'/api/library/{job.id}/download'):
        assert client.get(prefix + '/txt').content == expected_source
        assert client.get(prefix + '/translation_txt').content == expected_translation
        assert 'Πρώτο.  Δεύτερο.' in client.get(prefix + '/vtt').text
        with zipfile.ZipFile(io.BytesIO(client.get(prefix + '/zip').content)) as archive:
            assert archive.read('transcript.txt') == expected_source
            assert archive.read('translation_en.txt') == expected_translation
    assert job.preview == expected_source.decode().removesuffix('\n')
    assert (job.workdir / 'transcript.txt').read_bytes() == expected_source
    batch_id = '9' * 32
    batch_store.create(batch_id, [{'id': job.id, 'source': job.source, 'title': job.title}], {})
    batch_store.mark_item(job.id, 'done', library_id=job.id)
    batch_store.mark_batch(batch_id, 'done')
    with zipfile.ZipFile(io.BytesIO(app._batch_archive(batch_id))) as archive:
        prefix = '01_' + job.id[:8] + '/'
        assert archive.read(prefix + 'transcript.txt') == expected_source
        assert archive.read(prefix + 'translation_en.txt') == expected_translation


def test_editor_preserves_internal_line_breaks_through_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    identifier = 'a' * 32
    source = [{'start': 0, 'end': 3, 'text': 'Original.'}]
    library.save(identifier, 'uploaded:sample.wav', 'Edit test', 'en', 'saved', source)
    record = library.get(identifier)
    edited = 'Corrected first paragraph.\n\nCorrected second paragraph.'
    client = TestClient(app.app)
    url = f'/api/library/{identifier}'
    response = client.put(url, json={'title': record['title'], 'expected_updated_at': record['updated_at'],
                                     'segments': [{'text': edited}]})
    assert response.status_code == 200, response.text
    saved = library.get(identifier)
    assert saved['segments'] == [{**source[0], 'text': edited}]
    assert library.list_items('second paragraph')[0]['id'] == identifier
    payload, count = library_backup.make_backup()
    assert count == 1 and library.delete(identifier)
    assert library_backup.restore_backup(payload)['imported'] == 1
    assert library.get(identifier) == saved
    assert client.get(url + '/download/txt').content == (edited + '\n').encode()
    assert 'paragraph.  Corrected' in client.get(url + '/download/srt').text
