"""The owned PCM WAV smoke does not require system FFmpeg just to log duration."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import wave

import pytest
import yaml


WORKFLOW = Path(__file__).parents[1] / '.github' / 'workflows' / 'independent-qa.yml'


def speech_job():
    return yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))['jobs']['real-speech-integration']


def test_owned_wav_setup_retains_actual_speech_integration():
    job = speech_job()
    steps = job['steps']
    setup = next(step['run'] for step in steps if step.get('name') == 'Install synthesis tool and media dependencies')
    assert 'command -v espeak-ng' in setup
    assert 'ubuntu_sources=/etc/apt/sources.list.d/ubuntu.sources' in setup
    assert 'apt_options=(-o "Dir::Etc::sourcelist=$ubuntu_sources" -o Dir::Etc::sourceparts=-)' in setup
    assert 'sudo apt-get "${apt_options[@]}" update' in setup
    assert 'sudo apt-get "${apt_options[@]}" install -y espeak-ng' in setup
    assert not next(step for step in steps if step.get('name') == 'Install synthesis tool and media dependencies').get('continue-on-error', False)
    assert 'ffmpeg' not in setup and 'pip install -r requirements.txt pytest httpx' in setup
    generation = next(step['run'] for step in steps if step.get('name') == 'Generate owned sample speech locally')
    assert "espeak-ng -v en -s 125 -a 170 -w /tmp/linkscr-qa-voice.wav" in generation
    assert 'ffprobe' not in generation
    assert job['timeout-minutes'] == 20 and job['needs'] == 'api-test-matrix'
    assert steps[-1]['run'] == 'PYTHONPATH=. python tests/smoke_real_speech.py'
    assert steps[-1]['env']['LINKSCRIBE_QA_AUDIO'] == '/tmp/linkscr-qa-voice.wav'
    assert not steps[-1].get('continue-on-error', False)


@pytest.mark.skipif(sys.platform == 'win32', reason='Workflow executes Bash on Ubuntu')
@pytest.mark.parametrize('kind,valid', [('speech-sized', True), ('empty', False), ('invalid', False)])
def test_workflow_wav_diagnostic(tmp_path, kind, valid):
    fixture = tmp_path / 'fixture.wav'
    if kind == 'invalid':
        fixture.write_bytes(b'not wave data')
    else:
        with wave.open(str(fixture), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(16000)
            audio.writeframes(b'\x00\x00' * (24000 if kind == 'speech-sized' else 0))
    generation = next(step['run'] for step in speech_job()['steps'] if step.get('name') == 'Generate owned sample speech locally')
    diagnostic = generation[generation.index("python - <<'PY'"):].replace('/tmp/linkscr-qa-voice.wav', str(fixture))
    result = subprocess.run(['bash', '-eu', '-c', diagnostic], capture_output=True, text=True, timeout=10)
    assert (result.returncode == 0) is valid, result.stderr
    if valid:
        assert 'duration=1.500000' in result.stdout


@pytest.mark.skipif(sys.platform == 'win32', reason='Workflow executes Bash on Ubuntu')
@pytest.mark.parametrize('scenario', ['install', 'installed', 'missing-source', 'update-fails', 'install-fails', 'pip-fails'])
def test_scoped_speech_setup_commands(tmp_path, scenario):
    setup = next(step['run'] for step in speech_job()['steps'] if step.get('name') == 'Install synthesis tool and media dependencies')
    source = tmp_path / 'Ubuntu signed.sources'
    if scenario != 'missing-source':
        source.write_text('fixture only', encoding='utf-8')
    original = 'ubuntu_sources=/etc/apt/sources.list.d/ubuntu.sources'
    assert setup.count(original) == 1
    setup = setup.replace(original, 'ubuntu_sources=' + shlex.quote(str(source)))
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    log = tmp_path / 'commands'

    def executable(name, body):
        script = bin_dir / name
        script.write_text('#!/bin/bash\n' + body, encoding='utf-8')
        script.chmod(0o755)

    # Record every argument separately, including the source path containing a space.
    executable('sudo', 'printf "sudo" >> "$QA_LOG"\nprintf "|%s" "$@" >> "$QA_LOG"\nprintf "\\n" >> "$QA_LOG"\n'
               'if [[ "$QA_SCENARIO" == update-fails && "${@: -1}" == update ]]; then exit 100; fi\n'
               'if [[ "$QA_SCENARIO" == install-fails && "${@: -1}" == espeak-ng ]]; then exit 100; fi\nexit 0\n')
    executable('python', 'printf "python" >> "$QA_LOG"\nprintf "|%s" "$@" >> "$QA_LOG"\nprintf "\\n" >> "$QA_LOG"\n'
               'if [[ "$QA_SCENARIO" == pip-fails ]]; then exit 2; fi\nexit 0\n')
    if scenario == 'installed':
        executable('espeak-ng', 'exit 0\n')
    env = dict(os.environ, PATH=str(bin_dir), QA_LOG=str(log), QA_SCENARIO=scenario)
    result = subprocess.run(['/bin/bash', '-e', '-o', 'pipefail', '-c', setup], env=env,
                            capture_output=True, text=True, timeout=10)
    apt = f'sudo|apt-get|-o|Dir::Etc::sourcelist={source}|-o|Dir::Etc::sourceparts=-'
    update = apt + '|update'
    install = apt + '|install|-y|espeak-ng'
    pip = 'python|-m|pip|install|-r|requirements.txt|pytest|httpx'
    expected = {
        'install': (0, [update, install, pip]),
        'installed': (0, [pip]),
        'missing-source': (1, []),
        'update-fails': (100, [update]),
        'install-fails': (100, [update, install]),
        'pip-fails': (2, [update, install, pip]),
    }
    code, commands = expected[scenario]
    assert result.returncode == code, result.stderr
    assert (log.read_text(encoding='utf-8').splitlines() if log.exists() else []) == commands
    if scenario == 'missing-source':
        assert 'Missing Ubuntu APT source list:' in result.stderr
