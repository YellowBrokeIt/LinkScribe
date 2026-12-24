"""Optional adapter results must not make a completed source unrestorable.

Constructed adapter responses; actual worker, library and ZIP/restore paths.
"""
from copy import deepcopy
import json
import zipfile

import pytest

import app
import library
import library_backup
from source_highlights import select_highlights


SOURCE = [{'start': 0.125, 'end': 3, 'text': 'Πρώτο.', 'speaker': 'Speaker 1'},
          {'start': 4.25, 'end': 7, 'text': 'Δεύτερο.', 'speaker': 'Speaker 2'}]
TRANSLATED = [{**s, 'text': text} for s, text in zip(SOURCE, ['First.', 'Second.'])]
SUMMARY = {'summary': 'Two statements.', 'key_points': ['First.', 'Second.'],
           'chapters': [{'start': 0.125, 'title': 'First'}, {'start': 4.25, 'title': 'Second'}]}


@pytest.mark.parametrize('defect', [
    'none', 'translation-nan', 'translation-duplicate', 'translation-unicode',
    'translation-object', 'summary-infinity', 'summary-duplicate', 'summary-unicode',
    'summary-object', 'summary-missing', 'summary-empty', 'highlight-text',
    'highlight-missing', 'multiple',
])
def test_optional_results_are_restorable(tmp_path, monkeypatch, defect):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, '_release_audio_models', lambda **kw: None)
    source, translated, summary = deepcopy((SOURCE, TRANSLATED, SUMMARY))
    # Valid nested JSON extensions must survive unchanged, not be stripped.
    translated[0]['extra'] = {'values': [1, None, 'Ελληνικά']}
    summary['extra'] = {'values': [False, 'Ελληνικά']}
    expected_translation, expected_summary = deepcopy((translated, summary))
    highlights = select_highlights(source, 'el')
    expected_highlights = deepcopy(highlights)
    if defect in {'translation-nan', 'multiple'}:
        translated[0]['extra']['values'].append(float('nan'))
    elif defect == 'translation-duplicate':
        translated[0]['extra'] = {1: 'first', '1': 'second'}
    elif defect == 'translation-unicode':
        translated[0]['extra'] = '\ud800'
    elif defect == 'translation-object':
        translated[0]['extra'] = object()
    if defect in {'summary-infinity', 'multiple'}:
        summary['extra']['values'].append(float('inf'))
    elif defect == 'summary-duplicate':
        summary['extra'] = {1: 'first', '1': 'second'}
    elif defect == 'summary-unicode':
        summary['extra'] = '\ud800'
    elif defect == 'summary-object':
        summary['extra'] = object()
    elif defect == 'summary-missing':
        summary = None
    elif defect == 'summary-empty':
        summary = {}
    if defect in {'highlight-text', 'multiple'}:
        highlights['excerpts'][0]['text'] += ' invented'
    elif defect == 'highlight-missing':
        highlights = None
    monkeypatch.setattr(app, 'translate_segments', lambda *a, **kw: translated)
    monkeypatch.setattr(app, 'summarize_segments', lambda *a, **kw: summary)
    monkeypatch.setattr(app, 'select_highlights', lambda *a, **kw: highlights)
    job = app._new_job('uploaded:fixture.wav', 'Greek dialogue')
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', None, False, 'en', True,
                          highlights_enabled=True)
    assert job.status == 'done' and source == SOURCE
    archive, count = library_backup.make_backup()
    assert count == 1
    saved = library.get(job.id)
    bad_translation = defect.startswith('translation-') or defect == 'multiple'
    bad_summary = defect.startswith('summary-') or defect == 'multiple'
    bad_highlight = defect.startswith('highlight-') or defect == 'multiple'
    assert saved['segments'] == SOURCE
    assert saved['translations'] == ({} if bad_translation else {'en': expected_translation})
    assert saved['summary'] == (None if bad_summary else expected_summary)
    assert saved['highlights'] == (None if bad_highlight else expected_highlights)
    warnings = saved['processing_metadata'].get('warnings', [])
    assert len(warnings) == sum((bad_translation, bad_summary, bad_highlight))
    for prefix, bad in [('Translation:', bad_translation), ('Summary:', bad_summary),
                        ('Source highlights:', bad_highlight)]:
        assert any(w.startswith(prefix) for w in warnings) == bad
    assert warnings == job.warnings
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as zipped:
        names = set(zipped.namelist())
        assert {'transcript.txt', 'transcript.vtt', 'transcript.json'} <= names
        assert ('translation_en.json' in names) != bad_translation
        assert ('summary.json' in names) != bad_summary
        assert ('highlights.json' in names) != bad_highlight
        assert 'Πρώτο.' in zipped.read('transcript.txt').decode('utf-8')
        if not bad_translation:
            assert json.loads(zipped.read('translation_en.json'))['segments'] == expected_translation
        if not bad_summary:
            assert json.loads(zipped.read('summary.json')) == expected_summary
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(archive)['imported'] == 1
    assert library.get(job.id) == saved
