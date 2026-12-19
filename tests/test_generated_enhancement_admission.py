"""A returned optional enhancement must be safe to persist and restore.

These are constructed adapter results, not native model outputs. The actual
worker, exports, SQLite library and validated backup/restore are exercised.
"""
from copy import deepcopy
import zipfile

import pytest

import app
import library
import library_backup


SOURCE = [{'start': 0.125, 'end': 3, 'text': 'Πρώτο.', 'speaker': 'Speaker 1'},
          {'start': 4.25, 'end': 7, 'text': 'Δεύτερο.', 'speaker': 'Speaker 2'}]
TRANSLATED = [{**s, 'text': text} for s, text in zip(SOURCE, ['First.', 'Second.'])]
SUMMARY = {'summary': 'Two statements.', 'key_points': ['First.', 'Second.'],
           'chapters': [{'start': 0.125, 'title': 'First'}, {'start': 4.25, 'title': 'Second'}]}


@pytest.mark.parametrize('defect', ['none', 'translation-shift', 'translation-count',
                                    'translation-end', 'summary-gap', 'summary-order',
                                    'both'])
def test_generated_results_are_admitted_before_exports_and_save(tmp_path, monkeypatch, defect):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    # The language adapters are synthetic. Do not initialize any native engine.
    monkeypatch.setattr(app, '_release_audio_models', lambda **kw: None)
    source, translated, summary = deepcopy((SOURCE, TRANSLATED, SUMMARY))
    if defect in {'translation-shift', 'both'}:
        translated[0]['start'] += 0.125
    elif defect == 'translation-count':
        translated.pop()
    elif defect == 'translation-end':
        translated[0]['end'] += 0.125
    if defect in {'summary-gap', 'both'}:
        summary['chapters'][1]['start'] = 3.5
    elif defect == 'summary-order':
        summary['chapters'].reverse()
    before = deepcopy((source, translated, summary))
    monkeypatch.setattr(app, 'translate_segments', lambda *a, **kw: translated)
    monkeypatch.setattr(app, 'summarize_segments', lambda *a, **kw: summary)
    job = app._new_job('uploaded:fixture.wav', 'Greek dialogue')
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', None, False, 'en', True,
                          highlights_enabled=True)
    assert job.status == 'done'
    assert (source, translated, summary) == before
    # Do this before reading the lossy interactive view: the strict backup
    # is what exposes the invalid raw persisted enhancement on the parent.
    archive, count = library_backup.make_backup()
    assert count == 1
    saved = library.get(job.id)
    bad_translation = defect.startswith('translation-') or defect == 'both'
    bad_summary = defect.startswith('summary-') or defect == 'both'
    assert saved['segments'] == SOURCE
    assert saved['translations'] == ({} if bad_translation else {'en': TRANSLATED})
    assert saved['summary'] == (None if bad_summary else SUMMARY)
    assert saved['highlights'] is not None
    warnings = saved['processing_metadata'].get('warnings', [])
    assert len(warnings) == int(bad_translation) + int(bad_summary)
    assert any(w.startswith('Translation:') for w in warnings) == bad_translation
    assert any(w.startswith('Summary:') for w in warnings) == bad_summary
    assert warnings == job.warnings
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as zipped:
        names = set(zipped.namelist())
        assert {'transcript.txt', 'transcript.vtt', 'highlights.json'} <= names
        assert ('translation_en.txt' in names) != bad_translation
        assert ('summary.md' in names) != bad_summary
        assert 'Πρώτο.' in zipped.read('transcript.txt').decode('utf-8')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(archive)['imported'] == 1
    assert library.get(job.id) == saved
