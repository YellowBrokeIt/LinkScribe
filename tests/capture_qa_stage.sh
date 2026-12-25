#!/usr/bin/env bash
# Preserve command output and the real exit status for artifact retrieval.
# Linux QA only; GNU time measures child-process RSS, not whole-machine fit.
set -uo pipefail
if (( $# < 3 )); then
    echo 'Usage: capture_qa_stage.sh EVIDENCE_DIR STAGE COMMAND [ARGS...]' >&2
    exit 2
fi
out=$1
stage=$2
shift 2
if [[ ! "$stage" =~ ^[a-z][a-z0-9_-]*$ ]]; then
    echo 'Invalid QA stage name' >&2
    exit 2
fi
mkdir -p -- "$out" || exit 1
# Refuse to overwrite a prior stage's evidence, even on a failed retry.
if ! mkdir -- "$out/$stage"; then
    exit 1
fi
dir=$out/$stage
printf '%s\n' 'running' > "$dir/status" || exit 1
/usr/bin/time -v -o "$dir/resources.txt" -- "$@" 2>&1 | tee "$dir/output.log"
statuses=("${PIPESTATUS[@]}")
printf 'command=%s\ntee=%s\n' "${statuses[0]}" "${statuses[1]}" > "$dir/status" || exit 1
if (( statuses[1] != 0 )); then
    exit 1
fi
exit "${statuses[0]}"
