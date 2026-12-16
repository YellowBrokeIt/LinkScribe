"""Replay recorded actual responses; no new native inference or semantic approval."""
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
import enhancements as e
import evaluate_summary_quality as qa
import app
import library
import library_backup

artifact = Path(sys.argv[1])
assert hashlib.sha256(artifact.read_bytes()).hexdigest() == '67caa4b6257099a468d1af74e326d5d1dfa1eb78770fdd4608d246b40d924b67'
with zipfile.ZipFile(artifact) as archive:
    report = json.loads(archive.read('summary-evaluation.json'))
    scope = json.loads(archive.read('scope.json'))
    memory = json.loads(archive.read('summary-memory.json'))
    assert hashlib.sha256(archive.read('summary-evaluation.json')).hexdigest() == memory['summary_report_sha256']
assert scope['bounded_scope_passed'] and scope['after']['peak'] == 6442450944
assert scope['event_deltas']['max'] == 2981 and scope['event_deltas']['oom_kill'] == 0
assert report['source_before']['git_commit'] == '2bdbac5c7f0042edb9b64b7f88ededd4fbc99161'
case, = report['cases']
fixture, requests, old = case['fixture'], case['requests'], case['record']
original = deepcopy(fixture['segments'])
settings = {'LINKSCRIBE_OLLAMA_MODEL': 'qwen3:4b', 'LINKSCRIBE_OLLAMA_THREADS': '4'}
for name in ('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
    os.environ.pop(name, None)
index = 0


def transport(path, request, *, timeout):
    global index
    event = requests[index]
    assert path == '/api/chat' and request == event['request'] and timeout == event['timeout_seconds'], index
    index += 1
    return deepcopy(event['response_json'])


with patch.dict(os.environ, settings), patch.object(e, 'local_ollama_json', transport):
    result = e.summarize_segments(fixture['segments'], 'el')
assert index == len(requests) == 33 and fixture['segments'] == original
addition = ('\n\nΠρογενέστερο απόσπασμα πηγής (αυτούσιο, όχι περίληψη):\n'
            '[45.5s] [speaker="Speaker 1"] Βρήκε 24 επιπλέον αντίγραφα εικόνων '
            'που υπήρχαν ήδη στη συλλογή, οπότε οι διαφορετικές φωτογραφίες ήταν 72.')
assert result == {**old['summary'], 'summary': old['summary']['summary'] + addition}
chunks = e._summary_source_chunks(original, source_language='el')
effective = qa.effective_summary_requests(fixture, requests, chunks)
assert qa.source_requests_preserve_source(fixture, chunks, requests)
assert qa.synthesis_inputs_preserved(chunks, effective)
assert qa.greek_closing_source_projection_preserved(fixture, chunks, effective, result)
for corrupted in ('', addition.replace('24', '25'), addition.replace('45.5s', '46.5s'),
                  addition.replace('Speaker 1', 'Speaker 2'), addition.replace('72.', '73.')):
    assert not qa.greek_closing_source_projection_preserved(
        fixture, chunks, effective, {**result, 'summary': old['summary']['summary'] + corrupted})
with tempfile.TemporaryDirectory() as temporary:
    directory = Path(temporary)
    with patch.object(library, 'DB_FILE', directory / 'source.sqlite3'):
        library.save(old['id'], old['source'], old['title'], old['language'], old['method'],
                     old['segments'], old['translations'], result, old['processing_metadata'], old['highlights'])
        saved = library.get(old['id'])
        assert saved['summary'] == result and saved['segments'] == original
        exports = app._exports(saved)
        assert json.loads(exports['summary.json']) == result
        assert result['summary'] in exports['summary.md'].decode()
        for name, digest in case['exports'].items():
            if name.startswith('transcript.'):
                assert hashlib.sha256(exports[name]).hexdigest() == digest
        with zipfile.ZipFile(io.BytesIO(exports['transcript.zip'])) as archive:
            assert all(archive.read(name) == data for name, data in exports.items() if name != 'transcript.zip')
        backup, count = library_backup.make_backup()
        assert count == 1
    with patch.object(library, 'DB_FILE', directory / 'restored.sqlite3'):
        assert library_backup.restore_backup(backup)['imported'] == 1
        restored = library.get(old['id'])
        assert restored == saved
        restored_exports = app._exports(restored)
        assert all(restored_exports[name] == data for name, data in exports.items() if name != 'transcript.zip')
print('33 exact recorded native calls; 5 mutated projections rejected; source, key points, chapters and transcript exports preserved; real SQLite, summary exports and backup/restore passed.')
