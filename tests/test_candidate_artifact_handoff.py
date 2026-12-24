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
                                    'path': '${{ runner.temp }}/linkscribe-candidate',
                                    'merge-multiple': False}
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
    assert '--artifact-dir "$RUNNER_TEMP/linkscribe-candidate/linkscribe-candidate-$CANDIDATE_COMMIT"' in smoke['run']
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


@pytest.mark.skipif(sys.platform == 'win32', reason='Workflow executes Bash on Ubuntu')
@pytest.mark.parametrize('missing_coverage', [False, True])
def test_exact_id_download_layout_reaches_archive_validator(tmp_path, missing_coverage):
    # The actual ab9d500 job downloaded by ID to the artifact-name subdirectory
    # (merge-multiple=false), then failed looking for manifest.json in its parent.
    # Recreate that layout with a real manifest-bound ZIP; run the exact shell
    # step using an extraction-only shim to avoid installing dependencies.
    from test_candidate_archive import make_artifact, COMMIT, REPOSITORY
    artifact, destination = make_artifact(
        tmp_path, omit={"asr_coverage_review.py"} if missing_coverage else ())
    download_root = tmp_path / 'linkscribe-candidate'
    download_root.mkdir()
    artifact.rename(download_root / f'linkscribe-candidate-{COMMIT}')
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    shim = bin_dir / 'python'
    shim.write_text(
        '#!/bin/bash\nset -eu\nexec "$TEST_PYTHON" "$TEST_SHIM" "$@"\n',
        encoding='utf-8')
    shim.chmod(0o755)
    script = tmp_path / 'extract_only.py'
    script.write_text(
        'import argparse, runpy, os, sys\n'
        'from pathlib import Path\n'
        'namespace = runpy.run_path(sys.argv[1])\n'
        'p = argparse.ArgumentParser()\n'
        'p.add_argument("--artifact-dir", type=Path, required=True)\n'
        'p.add_argument("--expected-commit", required=True)\n'
        'p.add_argument("--repository", required=True)\n'
        'p.add_argument("--output", type=Path, required=True)\n'
        'args = p.parse_args(sys.argv[2:])\n'
        'result = namespace["extract_candidate"](args.artifact_dir, '
        'Path(os.environ["TEST_DESTINATION"]), args.expected_commit, args.repository)\n'
        'assert result["members"] == 8\n', encoding='utf-8')
    step = next(s for s in jobs()['install-source-archive']['steps']
                if s.get('name') == 'Verify provenance and install from the downloaded archive')
    env = {**os.environ, 'RUNNER_TEMP': str(tmp_path), 'CANDIDATE_COMMIT': COMMIT,
           'CANDIDATE_REPOSITORY': REPOSITORY, 'TEST_PYTHON': sys.executable,
           'TEST_SHIM': str(script), 'TEST_DESTINATION': str(destination),
           'PATH': f'{bin_dir}:{os.environ["PATH"]}'}
    completed = subprocess.run(['bash', '-eu', '-c', step['run']],
                               cwd=WORKFLOW.parents[2], env=env, capture_output=True, text=True)
    if missing_coverage:
        assert completed.returncode != 0
        assert 'missing required application files' in completed.stderr
        assert not list(destination.iterdir())
    else:
        assert completed.returncode == 0, completed.stderr
        assert {str(p.relative_to(destination).as_posix())
                for p in destination.rglob('*') if p.is_file()} == {
            'LinkScribe/app.py', 'LinkScribe/asr_timing.py',
            'LinkScribe/asr_coverage_review.py', 'LinkScribe/requirements.txt',
            'LinkScribe/start_linux.sh', 'LinkScribe/static/index.html',
            'LinkScribe/launch.sh', 'LinkScribe/desktop_launcher.py',
        }
