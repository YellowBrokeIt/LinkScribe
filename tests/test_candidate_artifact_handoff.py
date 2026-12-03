"""Exact uploaded artifact identity and bounded download recovery."""
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml


WORKFLOW = Path(__file__).parents[1] / '.github' / 'workflows' / 'candidate-artifacts.yml'


def jobs():
    return yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))['jobs']


def test_candidate_handoff_is_immutable_and_bounded():
    source = jobs()['source-snapshot']
    install = jobs()['install-source-archive']
    upload = next(s for s in source['steps'] if s.get('uses') == 'actions/upload-artifact@v4')
    assert upload['id'] == 'candidate-upload'
    assert upload['with']['if-no-files-found'] == 'error'
    assert source['outputs']['artifact-id'] == '${{ steps.candidate-upload.outputs.artifact-id }}'
    assert install['needs'] == 'source-snapshot' and install['timeout-minutes'] == 12
    assert not install.get('continue-on-error', False)
    steps = install['steps']
    downloads = [s for s in steps if s.get('uses') == 'actions/download-artifact@v4']
    assert len(downloads) == 2
    for download in downloads:
        assert download['with'] == {'artifact-ids': '${{ needs.source-snapshot.outputs.artifact-id }}',
                                    'path': '${{ runner.temp }}/linkscribe-candidate'}
    first, second = downloads
    assert first['id'] == 'candidate-download'
    assert first['continue-on-error'] is True
    retry = next(s for s in steps if s.get('name') == 'Prepare one clean download retry')
    assert retry['if'] == second['if'] == "steps.candidate-download.outcome == 'failure'"
    assert not second.get('continue-on-error', False)
    validate = next(s for s in steps if s.get('name') == 'Validate uploaded artifact identity')
    assert validate['env']['CANDIDATE_ARTIFACT_ID'] == '${{ needs.source-snapshot.outputs.artifact-id }}'
    smoke = next(s for s in steps if s.get('name') == 'Verify provenance and install from the downloaded archive')
    assert steps.index(validate) < steps.index(first) < steps.index(retry) < steps.index(second) < steps.index(smoke)
    assert 'if' not in smoke and not smoke.get('continue-on-error', False)
    assert '--expected-commit "$CANDIDATE_COMMIT"' in smoke['run']
    assert '--repository "$CANDIDATE_REPOSITORY"' in smoke['run']


@pytest.mark.skipif(sys.platform == 'win32', reason='Workflow executes Bash on Ubuntu')
@pytest.mark.parametrize('artifact_id,ok', [('15675596425', True), ('', False), ('0', False),
                                          ('1,2', False), ('../42', False), (' 42', False)])
def test_missing_or_malformed_artifact_identity_fails_closed(artifact_id, ok):
    step = next(s for s in jobs()['install-source-archive']['steps']
                if s.get('name') == 'Validate uploaded artifact identity')
    completed = subprocess.run(['bash', '-eu', '-c', step['run']],
                               env={**os.environ, 'CANDIDATE_ARTIFACT_ID': artifact_id},
                               capture_output=True, text=True)
    assert (completed.returncode == 0) is ok


@pytest.mark.skipif(sys.platform == 'win32', reason='Workflow executes Bash on Ubuntu')
def test_retry_cleans_only_partial_download_and_waits_once(tmp_path):
    step = next(s for s in jobs()['install-source-archive']['steps']
                if s.get('name') == 'Prepare one clean download retry')
    download = tmp_path / 'linkscribe-candidate'
    download.mkdir()
    (download / 'partial.zip').write_bytes(b'partial')
    untouched = tmp_path / 'unrelated.txt'
    untouched.write_text('keep', encoding='utf-8')
    log = tmp_path / 'wait.log'
    sleep = tmp_path / 'sleep'
    sleep.write_text('#!/bin/bash\nset -eu\nprintf "%s\\n" "$*" >> "$WAIT_LOG"\n', encoding='utf-8')
    sleep.chmod(0o755)
    env = {**os.environ, 'RUNNER_TEMP': str(tmp_path), 'WAIT_LOG': str(log),
           'PATH': f'{tmp_path}:{os.environ["PATH"]}'}
    completed = subprocess.run(['bash', '-eu', '-c', step['run']], env=env,
                               capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert not download.exists()
    assert untouched.read_text(encoding='utf-8') == 'keep'
    assert log.read_text(encoding='utf-8').splitlines() == ['15']
    env.pop('RUNNER_TEMP')
    completed = subprocess.run(['bash', '-eu', '-c', step['run']], env=env,
                               capture_output=True, text=True)
    assert completed.returncode != 0
    assert log.read_text(encoding='utf-8').splitlines() == ['15']
