"""Exercise punctuation-bridge highlights through ASGI HTTP, editing and backup."""
from copy import deepcopy
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup
from source_highlights import validate_highlights


@pytest.mark.parametrize('language,antecedent,dependent,revised', [
    ('en', 'The draft budget was 900 euros.',
     'But the approved budget is only 90 euros, not 900 euros, and must be withdrawn unless approved.',
     'The draft budget was 800 euros.'),
    ('el', 'Τρεις εθελοντές έχουν παραδώσει τα ποδήλατα.',
     'Άλλοι τρεις δεν έχουν παραδώσει και πρέπει να πάρουν άδεια.',
     'Τέσσερις εθελοντές έχουν παραδώσει τα ποδήλατα.'),
])
def test_punctuation_bridge_context_roundtrip(tmp_path, monkeypatch, language, antecedent, dependent, revised):
    texts = ['Routine archive details. ' * 180, antecedent, '...', dependent,
             'Routine office paperwork. ' * 180, 'Archive inventories. ' * 100]
    source = [dict(start=i * 5, end=i * 5 + 4, text=t) for i, t in enumerate(texts)]
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda func, *args: func(*args))
    monkeypatch.setattr(app, '_captions', lambda *_args: (deepcopy(source), language))
    with TestClient(app.app) as client:
        response = client.post('/api/link', data={
            'url': 'https://www.youtube.com/watch?v=QaSuccess01', 'mode': 'captions',
            'consent': 'true', 'highlights': 'true'})
        assert response.status_code == 200, response.text
        identifier = response.json()['id']
        status = client.get(f'/api/jobs/{identifier}').json()
        assert status['status'] == 'done' and status['extras']['highlights'], status
        root = f'/api/library/{identifier}'

        def check(expected):
            response = client.get(root)
            assert response.status_code == 200
            record = response.json()
            assert record['segments'] == source
            highlights = record['highlights']
            validate_highlights(highlights, source)
            assert any(e['segment_indices'] == [1, 2, 3] and e['text'] == expected + '\n...\n' + dependent
                       and e['start'] == 5 and e['end'] == 19 for e in highlights['excerpts'])
            assert client.get(root + '/download/highlights_json').json() == highlights
            md = client.get(root + '/download/highlights_md')
            assert md.status_code == 200 and expected in md.text and dependent in md.text
            archive = client.get(root + '/download/zip')
            assert archive.status_code == 200
            with zipfile.ZipFile(io.BytesIO(archive.content)) as bundle:
                assert json.loads(bundle.read('highlights.json')) == highlights
                assert bundle.read('highlights.md').decode() == md.text
            return record

        before = check(antecedent)
        source[1]['text'] = revised
        response = client.put(root, json={'title': 'Updated context', 'segments': source})
        assert response.status_code == 200, response.text
        assert client.get(root).json()['highlights'] is None
        assert client.get(root + '/download/highlights_json').status_code == 404
        response = client.post(root + '/highlights')
        assert response.status_code == 200, response.text
        after = check(revised)
        assert before['highlights']['source_sha256'] != after['highlights']['source_sha256']
        backup, count = library_backup.make_backup()
        assert count == 1 and library.delete(identifier)
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        assert library_backup.restore_backup(backup)['imported'] == 1
        app.jobs.clear()
        assert check(revised) == after
