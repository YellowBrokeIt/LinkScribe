"""A saved edit must update a terminal batch even while its worker is cached."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library

FIRST = 'https://www.youtube.com/watch?v=QaSuccess01'
SECOND = 'https://www.youtube.com/watch?v=QaSuccess02'
DENIED = 'https://www.youtube.com/watch?v=QaFailure01'
HISTORY = 'Historical cleanup warning.'


def note(prefix):
    return f'{prefix}.srt / {prefix}.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}'


@pytest.mark.parametrize('affected', ['source', 'translation', 'both'])
@pytest.mark.parametrize('keep_source_nul', [False, True])
@pytest.mark.parametrize('history', [False, True])
def test_live_batch_availability_tracks_saved_edit(tmp_path, monkeypatch, affected, keep_source_nul, history):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))

    def captions(identifier, language):
        if identifier == 'QaFailure01':
            raise app.ReadableError('Controlled provider denied access')
        text = 'Original speech.'
        if identifier == 'QaSuccess01' and affected in ('source', 'both'):
            text = 'Original\x00 speech.'
        return [{'start': 0., 'end': 2., 'text': text},
                {'start': 2., 'end': 4., 'text': 'Original decision.'}], 'en'

    def translate(segments, target, **kwargs):
        text = 'Ελληνικό κείμενο.'
        if affected in ('translation', 'both'):
            text = 'Ελληνικό\x00 κείμενο.'
        return [{**s, 'text': text} for s in segments]

    monkeypatch.setattr(app, '_captions', captions)
    monkeypatch.setattr(app, 'translate_segments', translate)
    monkeypatch.setattr(app, '_release_audio_models', lambda **kwargs: None)
    monkeypatch.setattr(app, '_cleanup_media_warning',
                        lambda job: HISTORY if history and job.source == FIRST else '')
    retained = [HISTORY] if history else []

    with TestClient(app.app) as client:
        response = client.post('/api/batch', data={'urls': '\n'.join((FIRST, SECOND, DENIED)),
            'mode': 'captions', 'consent': 'true', 'target_language': 'el', 'highlights': 'true'})
        assert response.status_code == 200, response.text
        bid = response.json()['id']
        batch_path = f'/api/batches/{bid}'
        initial = client.get(batch_path).json()
        assert (initial['status'], initial['completed'], initial['failed']) == ('done', 3, 1)
        assert initial['failed_sources'] == [DENIED]
        first, second, _ = initial['jobs']
        identifier = first['library_id']
        path = f'/api/library/{identifier}'
        old = client.get(path).json()
        original_notes = ([note('transcript')] if affected in ('source', 'both') else []) + (
            [note('translation_el')] if affected in ('translation', 'both') else [])
        assert set(first['warnings']) == set(original_notes + retained)
        assert old['highlights'] and old['translations']['el']

        # A title-only edit must not erase availability or processing history.
        renamed = client.put(path, json={'title': 'Renamed meeting', 'segments': old['segments'],
                                        'expected_updated_at': old['updated_at']})
        assert renamed.status_code == 200, renamed.text
        record = client.get(path).json()
        assert record['translations'] == old['translations']
        assert set(client.get(batch_path).json()['jobs'][0]['warnings']) == set(first['warnings'])

        # Edit a second cue as well, so even preserving the first cue's NUL
        # is a genuine source change that invalidates derived translations.
        segments = [dict(s) for s in record['segments']]
        if not keep_source_nul:
            segments[0]['text'] = 'Corrected speech.'
        segments[1]['text'] = 'Corrected decision.'
        # A poll copies the live job projection before its separate durable
        # warnings read. Interleave a real API edit at that exact boundary.
        entered, release = Event(), Event()
        original = library.get_processing_warnings
        def delayed(identifiers):
            entered.set()
            assert release.wait(5)
            return original(identifiers)
        with monkeypatch.context() as race:
            race.setattr(library, 'get_processing_warnings', delayed)
            with ThreadPoolExecutor(max_workers=1) as executor:
                pending = executor.submit(client.get, batch_path)
                try:
                    assert entered.wait(5)
                    changed = client.put(path, json={'title': 'Corrected meeting', 'segments': segments,
                                                    'expected_updated_at': record['updated_at']})
                    assert changed.status_code == 200, changed.text
                finally:
                    release.set()
                interleaved = pending.result(timeout=5)
        assert interleaved.status_code == 200
        saved = client.get(path).json()
        assert saved['segments'] == segments and saved['translations'] == {} and saved['highlights'] is None
        expected = retained + ([note('transcript')] if keep_source_nul and affected in ('source', 'both') else [])
        assert set(saved['processing_metadata']['warnings']) == set(expected)
        assert set(app.jobs[identifier].warnings) == set(expected)  # edit refreshed live cache
        assert set(interleaved.json()['jobs'][0]['warnings']) == set(expected)
        assert interleaved.json()['with_warnings'] == (bool(expected) + bool(second['warnings']))
        assert client.get(path + '/download/translation_el_srt').status_code == 404
        assert client.get(path + '/download/srt').status_code == (422 if note('transcript') in expected else 200)
        assert client.get(path + '/download/json').json()['segments'] == segments
        assert client.get('/api/library', params={'q': 'corrected decision'}).json()['items'][0]['id'] == identifier

        def check_view():
            detail = client.get(batch_path).json()
            assert detail['failed_sources'] == [DENIED]
            assert detail['jobs'][0]['title'] == 'Corrected meeting'
            assert set(detail['jobs'][0]['warnings']) == set(expected)
            assert detail['jobs'][1]['warnings'] == second['warnings']
            history_view = next(item for item in client.get('/api/batches').json()['items'] if item['id'] == bid)
            assert detail['with_warnings'] == history_view['with_warnings'] == (bool(expected) + bool(second['warnings']))
            with zipfile.ZipFile(io.BytesIO(client.get(batch_path + '/download').content)) as archive:
                report = json.loads(archive.read('batch-report.json'))
                assert set(report['items'][0]['warnings']) == set(expected)
                assert report['items'][1]['warnings'] == second['warnings']
                assert report['failed'] == 1

        check_view()
        app.jobs.clear(); app.batches.clear()  # compare durable-only view
        check_view()
        backup = client.get('/api/library/backup')
        assert backup.status_code == 200
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        restored = client.post('/api/library/restore', files={'file': ('backup.zip', backup.content)})
        assert restored.status_code == 200 and restored.json()['imported'] == 2
        assert client.get(path).json() == saved
        assert client.get('/api/batches').json()['items'] == []
