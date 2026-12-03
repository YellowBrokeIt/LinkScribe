#!/usr/bin/env bash
# This script is run only in the isolated hosted model screen.
set -euo pipefail
: "${RUNNER_TEMP:?}" "${LINKSCRIBE_OLLAMA_MODEL:?}" "${OLLAMA_MODELS:?}"
[[ "$LINKSCRIBE_OLLAMA_MODEL" == 'qwen3:4b' ]]
[[ "$OLLAMA_HOST" == '127.0.0.1:11434' ]]
[[ "$OLLAMA_NO_CLOUD" == '1' ]]
[[ "$LINKSCRIBE_OLLAMA_THREADS" == '4' ]]
output="$RUNNER_TEMP/linkscr-summary-candidate"
mkdir -p "$output"
# Bind the comparison to the exact previous production source and exposed corpus.
sha256sum --check <<'HASHES'
6928a575d38da6ed53c1bc1c3aeb1207ab4c6b6fd498f9ea019bc6428c0c5830  app.py
de8ee7e515433d7a64e08c36e50e9ce6343ab9da4c3b2a7f134c71ba44ae8c71  enhancements.py
d091f16c0d46a1354b58b3bbc6cf14bfc61347b50895ae054da8ae5594f68b1d  library.py
23186364800e2ecc405c406c5e6abcb1d5edb3e207fb7a68ee30950e9900a22f  library_backup.py
69fb3dc1b48ae8810348e71e2fca11de62bda18c2fe70367df8d936e2caa29d3  batch_store.py
bd08a85b1d137ea43f0a9903bd63cd7fa24c6ce206de075c71eaacd3d5971aa9  tests/evaluate_summary_quality.py
0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830  tests/fixtures/summary_quality_cases.json
HASHES
"$RUNNER_TEMP/linkscr-ollama/bin/ollama" serve > "$RUNNER_TEMP/linkscr-summary-ollama.log" 2>&1 &
daemon=$!
trap 'kill "$daemon" 2>/dev/null || true; wait "$daemon" 2>/dev/null || true' EXIT
python - <<'PY'
import json, os, time, urllib.request
from pathlib import Path
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
base = 'http://127.0.0.1:11434'
model = os.environ['LINKSCRIBE_OLLAMA_MODEL']
expected = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'

def api(path, payload=None, timeout=2):
    body = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(base + path, body, {'Content-Type': 'application/json'})
    with opener.open(req, timeout=timeout) as response:
        return json.load(response)

for attempt in range(60):
    try:
        version = api('/api/version')
        break
    except OSError:
        time.sleep(0.5)
else:
    raise RuntimeError('Owned Ollama daemon did not start')
if version.get('version') != '0.40.12':
    raise RuntimeError(f'Unexpected runtime identity: {version}')
if api('/api/tags').get('models') or api('/api/ps').get('models'):
    raise RuntimeError('Expected an empty private model cache and no resident model')
if api('/api/pull', {'model': model, 'stream': False}, 600).get('status') != 'success':
    raise RuntimeError('Official model pull failed')
installed = api('/api/tags').get('models', [])
if len(installed) != 1 or installed[0].get('name') != model or installed[0].get('digest') != expected:
    raise RuntimeError(f'Unexpected model identity: {installed}')
if api('/api/ps').get('models'):
    raise RuntimeError('A model is resident before the screen')
path = Path(os.environ['RUNNER_TEMP']) / 'linkscr-summary-candidate' / 'model-identity.json'
with path.open('x') as out:
    json.dump({'version': version, 'installed': installed[0]}, out, indent=2)
PY
# Isolated direct Greek factual-group screen on the two exposed short Greek cases; not release QA.
PYTHONPATH=. python tests/qa_direct_greek_facts.py --case summary-el-workshop-counts --case summary-el-quotation-and-correction --output "$output/summary-evaluation.json"
