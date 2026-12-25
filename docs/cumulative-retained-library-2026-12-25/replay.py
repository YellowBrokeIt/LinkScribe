"""Exercise the exact retained live library through separate real HTTP servers.

Run from the repository root with PYTHONPATH=. python docs/.../replay.py ARTIFACT.zip.
This is a persistence/HTTP test of prior native results, not fresh ASR or model QA.
"""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile

import httpx
from source_highlights import validate_highlights

ARTIFACT_SHA256 = 'd7ec6c2874687d438be40b2a2a3c348b80c2478ee039ede7c88fe1dfcc3ca947'
SERVER = '''import sys, uvicorn, app, library
from pathlib import Path
library.DB_FILE = Path(sys.argv[1])
app.DATA_DIR = Path(sys.argv[2])
uvicorn.run(app.app, host="127.0.0.1", port=int(sys.argv[3]), log_level="warning")
'''


@contextmanager
def server(db, jobs, log):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    with log.open('wb') as output:
        proc = subprocess.Popen([sys.executable, '-c', SERVER, str(db), str(jobs), str(port)],
                                stdout=output, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=10, trust_env=False) as client:
                for _ in range(100):
                    if proc.poll() is not None:
                        raise RuntimeError(f'Server exited: {log.read_text(errors="replace")}')
                    try:
                        if client.get('/health', timeout=0.5).status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(0.1)
                else:
                    raise RuntimeError(f'Server not ready: {log.read_text(errors="replace")}')
                yield client, proc.pid
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise


def checked(response):
    assert response.status_code == 200, (response.status_code, response.text[:500])
    return response


def replay(artifact):
    raw = artifact.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == ARTIFACT_SHA256, 'Unexpected live artifact'
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        database = archive.read('library.sqlite3')
        actual = {Path(name).stem: json.loads(archive.read(name)) for name in archive.namelist()
                  if name.startswith('records/') and name.endswith('.json')}
    assert len(actual) == 2 and all(len(r['segments']) == 74 for r in actual.values())
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        source, restored, jobs = root/'source.sqlite3', root/'restored.sqlite3', root/'jobs'
        source.write_bytes(database)
        ids, stored, exports, pids = sorted(actual), {}, {}, []
        query = 'passions. You have your robotics'
        with server(source, jobs, root/'first.log') as (client, pid):
            pids.append(pid)
            history = checked(client.get('/api/batches')).json()['items']
            assert len(history) == 1 and history[0]['failed'] == history[0]['with_warnings'] == 1
            batch_url = '/api/batches/' + history[0]['id']
            batch = checked(client.get(batch_url)).json()
            assert batch['failed_sources'] and batch['with_warnings'] == 1
            original_batch = checked(client.get(batch_url+'/download')).content
            for identifier in ids:
                base = '/api/library/' + identifier
                assert checked(client.get(base)).json() == actual[identifier]
                record = checked(client.post(base+'/highlights')).json()
                validate_highlights(record['highlights'], record['segments'])
                assert record['segments'] == actual[identifier]['segments']
                stored[identifier] = record
                exports[identifier] = {kind: checked(client.get(base+'/download/'+kind)).content
                    for kind in ('txt', 'json', 'srt', 'vtt', 'zip', 'highlights_json', 'highlights_md')}
            assert {x['id'] for x in checked(client.get('/api/library', params={'q':query})).json()['items']} == set(ids)
            backup = checked(client.get('/api/library/backup')).content
            with zipfile.ZipFile(io.BytesIO(backup)) as z:
                assert json.loads(z.read('manifest.json'))['records'] == 2
            updated_batch = checked(client.get(batch_url+'/download')).content
            assert updated_batch != original_batch
        with server(source, jobs, root/'restart.log') as (client, pid):
            pids.append(pid)
            assert checked(client.get(batch_url+'/download')).content == updated_batch
            assert checked(client.get(batch_url)).json()['jobs'] == batch['jobs']
        with server(restored, root/'restored-jobs', root/'restore.log') as (client, pid):
            pids.append(pid)
            for count in (2, 0):
                reply = checked(client.post('/api/library/restore', files={'file':('backup.zip',backup,'application/zip')})).json()
                assert reply['imported'] == count and reply['already_present'] == 2-count
            for identifier in ids:
                base = '/api/library/' + identifier
                assert checked(client.get(base)).json() == stored[identifier]
                for kind, content in exports[identifier].items():
                    assert checked(client.get(base+'/download/'+kind)).content == content, (identifier,kind)
            assert {x['id'] for x in checked(client.get('/api/library',params={'q':query})).json()['items']} == set(ids)
            identifier = ids[0]
            base, record = '/api/library/'+identifier, stored[identifier]
            segments = deepcopy(record['segments'])
            segments[0]['speaker'] = 'Ελεγκτής'
            segments[0]['text'] += ' Επαλήθευση κειμένου.'
            edit = checked(client.put(base,json={'title':'Ελεγμένο αντίγραφο','segments':segments,
                                               'expected_updated_at':record['updated_at']})).json()
            assert edit['source_changed']
            edited = checked(client.get(base)).json()
            assert edited['segments'] == segments and edited['highlights'] is None
            assert {x['id'] for x in checked(client.get('/api/library',params={'q':'ΕΠΑΛΗΘΕΥΣΗ ΚΕΙΜΕΝΟΥ'})).json()['items']} == {identifier}
            assert 'Ελεγκτής' in checked(client.get(base+'/download/vtt')).text
            assert checked(client.get('/api/library/'+ids[1])).json() == stored[ids[1]]
        assert len(set(pids)) == 3
        with sqlite3.connect(restored) as conn:
            assert conn.execute('PRAGMA integrity_check').fetchone() == ('ok',)
    assert hashlib.sha256(artifact.read_bytes()).hexdigest() == ARTIFACT_SHA256
    print(json.dumps({'status':'PASS','server_pids':pids,'actual_records':len(actual),'segments_per_record':74,
                      'mixed_batch_restart':True,'identical_restored_exports':14,'duplicate_restore':True,
                      'cross_cue_search':True,'greek_edit_search_speaker_export':True,'artifact_unchanged':True,
                      'fresh_native_asr':False,'browser':False},ensure_ascii=False))


if __name__ == '__main__':
    replay(Path(sys.argv[1]))
