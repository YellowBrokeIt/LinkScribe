"""The owned PCM WAV smoke does not require system FFmpeg just to log duration."""
from pathlib import Path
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
    assert 'command -v espeak-ng' in setup and 'sudo apt-get install -y espeak-ng' in setup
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
