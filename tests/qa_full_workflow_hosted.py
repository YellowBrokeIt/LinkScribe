#!/usr/bin/env python3
"""Launch one isolated, source-bound combined native QA run (Linux only)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'qwen3:4b'
DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
URL = 'http://127.0.0.1:11434'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2), encoding='utf-8')
    temporary.replace(path)


def api(path, payload=None, timeout=5):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(URL + path, None if payload is None else json.dumps(payload).encode(),
                                 {'Content-Type': 'application/json'})
    with opener.open(req, timeout=timeout) as response:
        return json.load(response)


def verify_model(tags):
    matches = [row for row in tags['models'] if row.get('name') == MODEL]
    if len(matches) != 1 or matches[0].get('digest') != DIGEST:
        raise ValueError('Installed Qwen model does not match the retained combined-run digest')
    return matches[0]


def verified_inputs(plan, work, evidence):
    preparation = json.loads((evidence / 'preparation.json').read_text())
    if preparation.get('complete') is not True:
        raise ValueError('Native preparation incomplete')
    audio = evidence / 'inputs' / plan['fixture']['filename']
    if sha(audio) != plan['fixture']['sha256']:
        raise ValueError('Recovered WAV changed')
    model = plan['models']['recognizer']
    snapshot = work / 'hf/hub/models--Systran--faster-whisper-small/snapshots' / model['revision']
    for folder, spec in ((snapshot, model), (work / 'speaker-cache', plan['models']['speaker'])):
        for name, row in spec['files'].items():
            if Path(name).name != name or sha(folder / name) != row['sha256']:
                raise ValueError('Prepared model file changed: ' + name)
    return audio, {'snapshot_directory': str(snapshot.resolve()), 'files': model['files'],
                   'revision': model['revision'], 'repo': model['repo']}


def stop_group(process):
    # Only signal the new session we launched; never an existing daemon.
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            break
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            continue
        # A runner may outlive its leader. Check the owned group again.
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            break
    process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('plan', 'work', 'evidence', 'ollama'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if os.getenv('GITHUB_ACTIONS') != 'true':
        raise SystemExit('This entry point is only for the isolated hosted QA runner')
    plan = json.loads(args.plan.read_text())
    evidence = args.evidence.resolve()
    work = args.work.resolve()
    report = {'complete': False, 'semantic_quality': 'unreviewed', 'whole_machine_fit_approved': False,
              'commit': os.getenv('GITHUB_SHA'), 'plan_sha256': sha(args.plan), 'stage': 'input_verification'}
    path = evidence / 'combined-launch.json'
    daemon = worker = None
    write(path, report)
    try:
        audio, provenance = verified_inputs(plan, work, evidence)
        write(evidence / 'combined-asr-provenance.json', provenance)
        cpus = sorted(os.sched_getaffinity(0))[:4]
        if not cpus:
            raise ValueError('No available CPU affinity')
        os.sched_setaffinity(0, cpus)
        report['cpu_affinity'] = cpus
        env = dict(os.environ)
        env.pop('LINKSCRIBE_OLLAMA_RETAIN_MODELS', None)
        env.update(plan['worker_environment'])
        env.update(HF_HOME=str(work / 'hf'), LINKSCRIBE_SPEAKER_CACHE=str(work / 'speaker-cache'),
                   OLLAMA_HOST='127.0.0.1:11434', OLLAMA_MODELS=str(work / 'ollama-models'),
                   OLLAMA_NO_CLOUD='1', OLLAMA_NUM_PARALLEL='1', OLLAMA_MAX_LOADED_MODELS='1',
                   OLLAMA_CONTEXT_LENGTH='8192', OLLAMA_KEEP_ALIVE='1m',
                   LINKSCRIBE_OLLAMA_URL=URL, LINKSCRIBE_OLLAMA_MODEL=MODEL,
                   LINKSCRIBE_TRANSLATION_MODEL=MODEL, LINKSCRIBE_TRANSLATION_BACKEND='ollama',
                   LINKSCRIBE_OLLAMA_THREADS=str(len(cpus)), LINKSCRIBE_TRANSLATION_THREADS=str(len(cpus)),
                   OMP_NUM_THREADS=str(len(cpus)), MKL_NUM_THREADS=str(len(cpus)))
        report['stage'] = 'daemon_start'
        write(path, report)
        # Fail rather than connect to or terminate an unrelated local server.
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 11434))
        with (evidence / 'combined-ollama.log').open('wb') as log:
            daemon = subprocess.Popen([str(args.ollama.resolve()), 'serve'], env=env, stdout=log,
                                      stderr=subprocess.STDOUT, start_new_session=True)
            for _ in range(60):
                if daemon.poll() is not None:
                    raise RuntimeError('Owned Ollama daemon exited during startup')
                try:
                    report['ollama_version'] = api('/api/version', timeout=2)
                    break
                except OSError:
                    time.sleep(.5)
            else:
                raise RuntimeError('Owned Ollama daemon did not become ready')
            if report['ollama_version'].get('version') != '0.40.12':
                raise ValueError('Unexpected Ollama runtime version')
            report['stage'] = 'public_model_pull'
            write(path, report)
            if api('/api/pull', {'model': MODEL, 'stream': False}, timeout=600).get('status') != 'success':
                raise RuntimeError('Public model pull did not complete')
            report['model'] = verify_model(api('/api/tags'))
            report['stage'] = 'combined_native_inference'
            command = [sys.executable, str(ROOT / 'tests/smoke_full_local_workflow.py'), '--audio', str(audio),
                       '--output', str(evidence / 'combined-workflow.json'), '--translation', 'el',
                       '--asr-provenance', str(evidence / 'combined-asr-provenance.json'),
                       '--memory-budget-mib', '6144', '--ollama-pid', str(daemon.pid)]
            report['command'] = command
            write(path, report)
            with (evidence / 'combined-worker.log').open('wb') as worker_log:
                worker = subprocess.Popen(command, cwd=ROOT, env=env, stdout=worker_log,
                                          stderr=subprocess.STDOUT, start_new_session=True)
                report['returncode'] = worker.wait(timeout=1000)
            result = json.loads((evidence / 'combined-workflow.json').read_text())
            report['memory_budget_passed'] = result.get('memory_budget_passed')
            report['cpu_measurement_complete'] = result.get('memory', {}).get('cgroup_cpu', {}).get('measurement_complete')
            report['complete'] = (report['returncode'] == 0 and result.get('complete') is True
                                  and report['memory_budget_passed'] is True)
            report['stage'] = 'finished'
    except Exception as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        for name, process in (('worker', worker), ('daemon', daemon)):
            if process is not None:
                try:
                    stop_group(process)
                except Exception as exc:
                    report['complete'] = False
                    report[name + '_cleanup_error'] = str(exc)
        write(path, report)
    return 0 if report['complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
