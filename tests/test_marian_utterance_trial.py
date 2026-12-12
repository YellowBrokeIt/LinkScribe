"""Development comparison of the existing pinned Marian engine on whole utterances."""
import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import time

import enhancements as e
import marian_translation as m
from evaluate_translation_quality import atomic_checkpoint
from probe_complete_utterance_translation import (
    ROOT, SOURCE_SHA, CANDIDATE_SHA, retained_source, utterances,
)

MODEL_SHA = '9e3c1f85a1c3f180544d831f626dbe03f74eeb1c78089900d0ddf21fa0c5bd8f'


def compare(groups, report):
    start = time.monotonic()
    try:
        identity = report['runtime'] = m.model_details('en', 'el')
        if (identity.get('model_sha256') != MODEL_SHA or identity.get('ctranslate2') != '4.9.1'
                or identity.get('sentencepiece') != '0.2.1'
                or identity.get('settings', {}).get('intra_threads') != 4):
            raise ValueError('Pinned Marian runtime or model differs.')
        results = report['raw_translation'] = m.translate_segments(deepcopy(groups), 'en', 'el')
        if [{**r, 'text': g['text']} for g, r in zip(groups, results)] != groups or len(results) != len(groups):
            raise ValueError('Group provenance changed.')
        for original, result in zip(groups, results):
            e._translation_result([original], [result], 'en', 'el')
        e._translation_result(groups, results, 'en', 'el')
    finally:
        m.release_model()
        report['released'] = m._load_model.cache_info().currsize == 0
        report['elapsed_seconds'] = round(time.monotonic() - start, 3)
    if not report['released']:
        raise ValueError('Marian cache was not released.')
    return results


def run(output):
    import resource  # Linux hosted inference only; not a whole-machine measurement.
    report = {'parent_artifact': 16593120581, 'source_sha256': SOURCE_SHA,
              'semantic_quality': 'unreviewed', 'structural_pass': False,
              'subtitle_alignment': 'not evaluated', 'complete': False,
              'resource_scope': 'single Linux inference process; excludes separate model setup, OS and browser'}
    before = resource.getrusage(resource.RUSAGE_SELF)
    atomic_checkpoint(output, report)
    try:
        if hashlib.sha256((ROOT / 'enhancements.py').read_bytes()).hexdigest() != CANDIDATE_SHA:
            raise ValueError('Exact candidate source differs.')
        source = retained_source()
        groups = utterances(source)
        report['source'], report['groups'] = deepcopy(source), deepcopy(groups)
        if [g['indices'] for g in groups] != [list(range(a, b)) for a, b in [(0, 3), (3, 9), (9, 14), (14, 21)]]:
            raise ValueError('Unexpected retained source partition.')
        result = compare(groups, report)
        if source != report['source'] or groups != report['groups']:
            raise ValueError('Original source changed.')
        report['translation'] = deepcopy(result)
        report['structural_pass'] = True
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        after = resource.getrusage(resource.RUSAGE_SELF)
        report['peak_rss_kib'] = after.ru_maxrss
        report['cpu_seconds'] = round(after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime, 3)
        report['complete'] = True
        atomic_checkpoint(output, report)
    return 0 if report['structural_pass'] else 1


def test_compare(monkeypatch):
    import pytest
    groups = utterances(retained_source())
    original = deepcopy(groups)
    replies = ['Δεν υπάρχει κίνδυνος οι σύγχρονοι σχολιαστές του Θίμαιου να πέσουν στους παραλογισμούς των Νεοπλατωνικών.',
               'Ο Τζακ θα γινόταν ο ευτυχισμένος σύζυγος της Εύας και θα παρέμενε ανάμεσα στα βιαστικά καθήκοντα του ανυπόμονου κόσμου.',
               'Σήμερα γνωρίζουμε καλά ότι ένας αρχαίος φιλόσοφος πρέπει να ερμηνεύεται από τον ίδιο και από...',
               'Κύριε Νέβερμπεντ, άρχισε ο καπετάνιος, και παρατήρησα ότι μέχρι εκείνη τη στιγμή με είχε γενικά προσφωνήσει ως πρόεδρο.']
    for mode in ('success', 'wrong_model', 'copy', 'missing', 'changed_time', 'error'):
        released, calls, report = [], [], {}
        monkeypatch.setattr(m, 'model_details', lambda *_: {
            'model_sha256': 'wrong' if mode == 'wrong_model' else MODEL_SHA,
            'ctranslate2': '4.9.1', 'sentencepiece': '0.2.1', 'settings': {'intra_threads': 4}})
        monkeypatch.setattr(m, 'release_model', lambda: released.append(True))
        def translate(rows, source, target):
            calls.append((source, target))
            assert rows == groups and rows is not groups
            if mode == 'error':
                raise m.TranslationError('test failure')
            result = [{**r, 'text': r['text'] if mode == 'copy' else t} for r, t in zip(rows, replies)]
            if mode == 'missing':
                result.pop()
            if mode == 'changed_time':
                result[0]['start'] += 1
            return result
        monkeypatch.setattr(m, 'translate_segments', translate)
        if mode == 'success':
            assert compare(groups, report) == report['raw_translation']
        else:
            with pytest.raises((ValueError, e.EnhancementError, m.TranslationError)):
                compare(groups, report)
        assert released == [True] and report['released'] is True
        assert calls == ([] if mode == 'wrong_model' else [('en', 'el')])
        assert groups == original


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(run(parser.parse_args().output))
