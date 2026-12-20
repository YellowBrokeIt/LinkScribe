import copy

import pytest
from qa_asr_omission import RATE, VARIANTS, summarize, windows, fixed_windows, variant_options


def test_known_windows_cover_every_sample_without_overlap():
    spec = {'samples': RATE * 9, 'clips': [
        {'start_sample': 0, 'end_sample': 2 * RATE},
        {'start_sample': 4 * RATE, 'end_sample': 7 * RATE}]}
    assert windows(spec) == '0.000000,3.000000,3.000000,9.000000'


def test_reject_overlapping_fixture_intervals():
    with pytest.raises(AssertionError):
        windows({'samples': 10, 'clips': [{'end_sample': 6}, {'start_sample': 5}]})


def reports():
    case = {'source_sha256': 'x', 'decoded': [1], 'language': 'en', 'bounded': [2],
            'elapsed_seconds': 3, 'word_edits': {'word_errors': 4, 'deletions': 3,
            'insertions': 1, 'substitutions': 0}}
    base = {'seed': 173, 'app_sha256': 'app', 'cases': {'en': case,
            'el': {**case, 'language': 'el'}}, 'controls': {'noise': {'segments': []},
            'silence': {'error': 'no speech'}}}
    return {v: {**copy.deepcopy(base), 'experiment': v} for v in VARIANTS}


def test_summary_retains_failures_without_claiming_quality():
    data = reports()
    data['context_on']['controls']['noise'] = {'segments': [{'text': 'hallucination'}]}
    result = summarize(data)
    assert result['diagnostic_only'] is True
    assert result['variants']['context_on']['controls']['noise']['segments']
    assert result['variants']['baseline']['cases']['el']['word_errors'] == 4
    assert 'screen_pass' not in result


@pytest.mark.parametrize('field,value', [('source_sha256', 'other'), ('decoded', []),
                                        ('language', 'fr'), ('bounded', [])])
def test_summary_rejects_noncomparable_inputs(field, value):
    data = reports()
    data['context_on']['cases']['en'][field] = value
    with pytest.raises(AssertionError):
        summarize(data)


def test_standalone_runner_resolves_project_root(tmp_path):
    import os
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    root = tmp_path / 'project'
    scripts = root / 'tests'
    scripts.mkdir(parents=True)
    shutil.copyfile(Path(__file__).with_name('qa_asr_omission.py'), scripts / 'qa_asr_omission.py')
    (scripts / 'ctranslate2.py').write_text('', encoding='utf-8')
    (root / 'app.py').write_text("raise RuntimeError('PROJECT_APP_REACHED')\n", encoding='utf-8')
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    result = subprocess.run([sys.executable, str(scripts / 'qa_asr_omission.py'),
                             'baseline', str(tmp_path / 'work'), str(tmp_path / 'output')],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode != 0
    assert 'RuntimeError: PROJECT_APP_REACHED' in result.stderr
    assert "No module named 'app'" not in result.stderr

def test_fixed_windows_cover_all_samples_without_oracle():
    assert fixed_windows(31 * RATE) == '0.000000,15.000000,15.000000,30.000000,30.000000,31.000000'
    assert fixed_windows(8 * RATE) == '0.000000,8.000000'
    assert fixed_windows(15 * RATE) == '0.000000,15.000000'
    with pytest.raises(AssertionError):
        fixed_windows(0)


def test_one_parameter_per_variant_and_no_mutation():
    original = {'vad_filter': False, 'condition_on_previous_text': False,
                'no_speech_threshold': 0.6, 'beam_size': 5}
    assert variant_options('baseline', RATE, original) == original
    assert variant_options('context_on', RATE, original) == {**original, 'condition_on_previous_text': True}
    assert variant_options('fixed_windows', RATE, original) == {**original, 'clip_timestamps': '0.000000,1.000000'}
    assert original['condition_on_previous_text'] is False and 'clip_timestamps' not in original
