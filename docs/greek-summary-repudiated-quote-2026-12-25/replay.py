"""Replay retained actual model traffic; no new model inference."""
import argparse
import copy
import hashlib
import json
import os
import zipfile
from pathlib import Path
from unittest.mock import patch

import enhancements as e
import evaluate_summary_quality as qa

parser = argparse.ArgumentParser()
parser.add_argument('artifact', type=Path)
parser.add_argument('--parent', action='store_true')
args = parser.parse_args()
assert hashlib.sha256(args.artifact.read_bytes()).hexdigest() == '4128b17f29457aae3c1183f1481046ed98c61a4aa8166658930f6a195aaf208a'
with zipfile.ZipFile(args.artifact) as archive:
    raw = archive.read('summary-evaluation.json')
assert hashlib.sha256(raw).hexdigest() == '42957e5c83d8655142669269fc56479eb88c2629126345c8365f73d7ef8bf56c'
x = json.loads(raw)['cases'][0]
case = x['fixture']
source = copy.deepcopy(x['chunker_input'])
events, seen = x['requests'], []
for key in ('LINKSCRIBE_OLLAMA_SUMMARY_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
    os.environ.pop(key, None)
os.environ.update(LINKSCRIBE_OLLAMA_MODEL='qwen3:4b', LINKSCRIBE_OLLAMA_THREADS='4')


def transport(path, request, *, timeout):
    n = len(seen)
    captured = events[n]
    assert path == '/api/chat' and request == captured['request'], n
    assert timeout == captured['timeout_seconds'], n
    seen.append(n)
    return copy.deepcopy(captured['response_json'])


with patch.object(e, 'local_ollama_json', transport):
    saved = e.summarize_segments(source, 'el')
assert source == x['chunker_input'] and len(seen) == 33
original = x['record']['summary']
quote = case['segments'][10]
assert quote['start'] == 450.5 and quote['speaker'] == 'Speaker 1'
addition = ('\n\nΔιευκρίνιση από την πηγή (αυτούσια, όχι περίληψη):\n'
            '[450.5s] [speaker="Speaker 1"] ' + quote['text'])
if args.parent:
    assert saved == original and addition not in saved['summary']
else:
    assert saved == {**original, 'summary': original['summary'] + addition}
    chunks = e._summary_source_chunks(source, source_language='el')
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.greek_closing_source_projection_preserved(case, chunks, effective, saved)
    assert not qa.greek_closing_source_projection_preserved(case, chunks, effective, original)
print('33/33 actual transport events exact; ' + ('original omission reproduced' if args.parent else 'complete labelled source criticism retained'))
