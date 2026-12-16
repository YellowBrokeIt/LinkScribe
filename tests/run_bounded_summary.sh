#!/usr/bin/env bash
# This script must run INSIDE the dedicated bounded systemd service.
set -euo pipefail
runtime=$1
out=$2
case_id=${3:-summary-el-workshop-counts}
case "$case_id" in
    summary-el-workshop-counts|summary-long-el-photo-archive) ;;
    *) printf 'Unsupported bounded summary case: %s\n' "$case_id" >&2; exit 2 ;;
esac
export OLLAMA_MODELS="$out/models"
mkdir "$OLLAMA_MODELS"
export OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1
export OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_CONTEXT_LENGTH=8192 OLLAMA_KEEP_ALIVE=1m
export LINKSCRIBE_OLLAMA_MODEL=qwen3:4b LINKSCRIBE_OLLAMA_THREADS=4 PYTHONPATH=.
"$runtime/bin/ollama" serve > "$out/ollama-server.log" 2>&1 &
ollama_pid=$!
trap 'kill "$ollama_pid" 2>/dev/null || true; wait "$ollama_pid" 2>/dev/null || true' EXIT
python - <<'PY'
import json, time, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for attempt in range(60):
    try:
        with opener.open('http://127.0.0.1:11434/api/version', timeout=2) as response:
            assert json.load(response)['version'] == '0.40.12'
        break
    except OSError:
        time.sleep(0.5)
else:
    raise SystemExit('Ollama not ready')
PY
# Model weights are pulled in the new scope, not from a warmed external cache.
timeout 600 "$runtime/bin/ollama" pull qwen3:4b > "$out/model-pull.log" 2>&1
python - <<'PY'
import json, urllib.request
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open('http://127.0.0.1:11434/api/tags', timeout=5) as response:
    models = json.load(response)['models']
assert any(item['name'] == 'qwen3:4b' and item['digest'] == '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7' for item in models), 'Model digest changed'
PY
python tests/measure_summary_memory.py --ollama-pid "$ollama_pid" \
    --case "$case_id" --memory-budget-mib 6144 --timeout-seconds 2100 \
    --summary-output "$out/summary-evaluation.json" --output "$out/summary-memory.json"
python - "$out" <<'PY'
import json, sys
from pathlib import Path
out = Path(sys.argv[1])
report = json.loads((out / 'summary-memory.json').read_text())
group, = [line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::')]
cgroup = report['memory']['cgroup_memory']
assert report['passed'] and cgroup['measurement_complete'] and cgroup['events']['measurement_complete']
assert cgroup['first_sample']['scope'][2] == cgroup['last_sample']['scope'][2] == group
assert cgroup['first_sample']['visible_limit_bytes'] == cgroup['last_sample']['visible_limit_bytes'] == 6144 * 1024**2
PY
