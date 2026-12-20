import copy
import pytest
from qa_asr_fanout_tradeoff import compare, trial_options, SPEECH, CONTROLS


def pair():
    inputs, a, b = {}, {}, {}
    for key in SPEECH + CONTROLS:
        inputs[key] = {'sha256': key, 'decoded_sha256': key+'pcm', 'samples': 160000}
        x = {'source_sha256': key, 'decoded': [{'samples': 160000, 'sha256': key+'pcm'}],
             'calls': [{'beam_size': 5}], 'elapsed_seconds': 10,
             'profile': {'threshold_failure_messages': {}}}
        if key in SPEECH:
            x.update(language='en', warnings=[], segments=[{'start': 0, 'end': 10,
                     'text': 'The next archive topic is Harbor Lighthouse. The next archive topic is Winter Garden.'}],
                     word_edits={'reference_words': 14, 'word_errors': 0, 'deletions': 0,
                                 'insertions': 0, 'substitutions': 0})
        else:
            x['error'] = 'No spoken words were detected in this recording.'
        a[key] = x
        b[key] = copy.deepcopy(x)
        b[key]['calls'] = [trial_options(c, 'fanout3') for c in x['calls']]
        b[key]['elapsed_seconds'] = 8
    return {'variant': 'baseline', 'seed': 173, 'cases': a}, {'variant': 'fanout3', 'seed': 173, 'cases': b}, inputs


def test_options_are_scoped():
    original = {'beam_size': 5, 'vad_filter': False}
    assert trial_options(original, 'baseline') == original
    assert trial_options(original, 'fanout3') == dict(original, best_of=3)
    assert 'best_of' not in original
    with pytest.raises(ValueError):
        trial_options({'best_of': 5}, 'fanout3')
    with pytest.raises(ValueError):
        trial_options(original, 'unknown')


def test_candidate_execution_is_not_release_approval():
    report = compare(*pair())
    assert report['screen_pass'] and not report['release_approval']
    assert report['semantic_quality'] == 'unreviewed'


@pytest.mark.parametrize('defect', ['missing', 'pcm', 'options', 'timing', 'counts', 'seed'])
def test_invalid_evidence_is_not_a_comparison(defect):
    a, b, inputs = pair()
    c = b['cases']['stress']
    if defect == 'missing': del b['cases']['el']
    elif defect == 'pcm': c['decoded'][0]['sha256'] = 'wrong'
    elif defect == 'options': c['calls'][0]['beam_size'] = 1
    elif defect == 'timing': c['segments'][0]['end'] = 11
    elif defect == 'counts': c['word_edits']['deletions'] = 1
    elif defect == 'seed': b['seed'] = 0
    with pytest.raises(ValueError):
        compare(a, b, inputs)


@pytest.mark.parametrize('defect', ['omission', 'anchor', 'noise', 'slow', 'warnings'])
def test_regressions_reject_even_if_workers_complete(defect):
    a, b, inputs = pair()
    c = b['cases']['stress']
    if defect == 'omission': c['word_edits'].update(word_errors=1, deletions=1)
    elif defect == 'anchor': c['segments'][0]['text'] = 'The next archive topic is Harbor Lighthouse.'
    elif defect == 'noise': b['cases']['noise']['segments'] = [{'text': 'Thank you'}]
    elif defect == 'slow': c['elapsed_seconds'] = 11
    elif defect == 'warnings': c['warnings'] = ['new warning']
    assert not compare(a, b, inputs)['screen_pass']
