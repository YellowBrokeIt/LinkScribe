"""Exercise backup, restoration and editing across actual Python process exits.

Media and language outputs are owned fixture data; no inference is asserted.
Each phase opens the real ASGI app and a persistent SQLite library.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
IDS = ('a' * 32, 'b' * 32)
FORMATS = ('txt', 'srt', 'vtt', 'json', 'summary_md', 'summary_json',
           'highlights_md', 'highlights_json') + tuple(
               f'translation_{lang}_{fmt}' for lang in ('en', 'el')
               for fmt in ('txt', 'srt', 'vtt', 'json'))
TITLE = 'Διορθωμένος τίτλος'


def worker(phase, directory):
    sys.path.insert(0, str(ROOT))
    import app
    import library
    from fastapi.testclient import TestClient
    from source_highlights import select_highlights

    app.DATA_DIR = directory / (phase + '-jobs')
    library.DB_FILE = directory / ('original.db' if phase == 'create' else 'destination.db')
    archive = directory / 'backup.zip'
    expected_file = directory / 'expected.json'
    edited_file = directory / 'edited.json'
    urls = ['/api/library/' + identifier for identifier in IDS]

    def ok(response):
        assert response.status_code == 200, (response.status_code, response.text)
        return response

    with TestClient(app.app) as client:
        def records():
            return [ok(client.get(url)).json() for url in urls]

        def exports():
            return {url + '/' + fmt: hashlib.sha256(ok(client.get(url + '/download/' + fmt)).content).hexdigest()
                    for url in urls for fmt in FORMATS}

        def restore(content):
            return client.post('/api/library/restore', files={'file': ('backup.zip', content, 'application/zip')})

        if phase == 'create':
            segments = [{'start': 0.0, 'end': 1.5, 'text': 'Καλημέρα κόσμε.', 'speaker': 'Αλίκη'},
                        {'start': 1.5, 'end': 3.0, 'text': 'Three items were approved.', 'speaker': 'Bob'}]
            translations = {'en': [dict(segments[0], text='Good morning world.'), segments[1]],
                            'el': [segments[0], dict(segments[1], text='Εγκρίθηκαν τρία αντικείμενα.')]}
            summary = {'summary': 'Three items approved.', 'key_points': ['Three items'],
                       'chapters': [{'start': 0.0, 'title': 'Αρχή'}, {'start': 1.5, 'title': 'Decision'}]}
            for i, identifier in enumerate(IDS):
                library.save(identifier, 'uploaded:fixture.wav', f'Fixture {i}', 'el', 'local_audio_ai',
                             segments, translations, summary, {}, select_highlights(segments, 'el'))
            expected_file.write_text(json.dumps({'records': records(), 'exports': exports()}), encoding='utf-8')
            archive.write_bytes(ok(client.get('/api/library/backup')).content)
            with zipfile.ZipFile(archive) as backup:
                assert backup.testzip() is None
                assert set(backup.namelist()) == {'manifest.json', 'transcripts.json'}
        elif phase == 'restore':
            expected = json.loads(expected_file.read_text(encoding='utf-8'))
            assert ok(restore(archive.read_bytes())).json() == {'ok': True, 'total': 2, 'imported': 2, 'already_present': 0}
            assert records() == expected['records']
            assert exports() == expected['exports']
            first = records()[0]
            edit = {'title': TITLE, 'expected_updated_at': first['updated_at'], 'segments': first['segments']}
            assert ok(client.put(urls[0], json=edit)).json()['source_changed'] is False
            saved = records()
            assert saved[0]['title'] == TITLE and saved[0]['segments'] == first['segments']
            assert saved[0]['translations'] == first['translations'] and saved[0]['highlights'] == first['highlights']
            edited_file.write_text(json.dumps({'records': saved, 'exports': exports()}), encoding='utf-8')
        elif phase == 'reopen':
            expected = json.loads(edited_file.read_text(encoding='utf-8'))
            assert records() == expected['records']
            assert exports() == expected['exports']
            assert ok(restore(archive.read_bytes())).json() == {'ok': True, 'total': 2, 'imported': 0, 'already_present': 2}
            assert restore(b'not a zip').status_code == 400
            assert records() == expected['records']
            assert exports() == expected['exports']
            search = ok(client.get('/api/library', params={'q': TITLE})).json()
            assert [item['id'] for item in search['items']] == [IDS[0]]
            # Search the actual Greek transcript, not merely its title.
            search = ok(client.get('/api/library', params={'q': 'Καλημέρα'})).json()
            assert {item['id'] for item in search['items']} == set(IDS)
            with zipfile.ZipFile(directory / 'backup.zip') as original:
                before = json.loads(original.read('transcripts.json'))
            import io
            with zipfile.ZipFile(io.BytesIO(ok(client.get('/api/library/backup')).content)) as fresh:
                after = json.loads(fresh.read('transcripts.json'))
            assert after['records'][0]['title'] == TITLE
            assert after['records'][1] == before['records'][1]
        else:
            raise AssertionError(phase)
    print(json.dumps({'phase': phase, 'pid': os.getpid()}), flush=True)


def test_backup_restore_edit_across_process_exits(tmp_path):
    for phase in ('create', 'restore', 'reopen'):
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), phase, str(tmp_path)],
                                cwd=ROOT, capture_output=True, text=True, timeout=90)
        assert result.returncode == 0, result.stdout + '\n' + result.stderr
        assert json.loads(result.stdout.splitlines()[-1])['phase'] == phase


if __name__ == '__main__':
    worker(sys.argv[1], Path(sys.argv[2]))
