"""Validate optional speaker reports before publishing a completed source.

Constructed adapter responses; actual worker, library and backup/ZIP paths.
"""
from copy import deepcopy
from pathlib import Path
import zipfile

import pytest

import app
import library
import library_backup
from source_highlights import validate_highlights

SOURCE = [{'start': 0.0, 'end': 3.0, 'text': 'Πρώτο δεύτερο.'},
          {'start': 4.0, 'end': 6.0, 'text': 'Τρίτο.'}]
LABELS = [{'start': 0.1, 'end': 1.0, 'text': 'Πρώτο', 'speaker': 'Speaker 1'},
          {'start': 1.1, 'end': 2.9, 'text': 'δεύτερο.', 'speaker': 'Speaker 2'},
          {**SOURCE[1], 'speaker': 'Speaker 1'}]

@pytest.mark.parametrize('defect', ['valid', 'empty', 'backwards', 'lost-text', 'changed-text',
                                    'nested-nan', 'unicode', 'warning-string', 'warning-object',
                                    'provenance-secret', 'provenance-list', 'provenance-budget',
                                    'malformed-segment', 'missing-provenance', 'shifted-source',
                                    'cross-source-merge', 'zero-duration', 'changed-whitespace'])
def test_speaker_report_preserves_source_and_restore(tmp_path, monkeypatch, defect):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, '_release_audio_models', lambda **kw: None)
    source = deepcopy(SOURCE)
    report = {'segments': deepcopy(LABELS), 'warnings': ['Labels are estimates.'],
              'provenance': {'backend': 'synthetic', 'settings': {'cpu_threads': 2}}}
    if defect == 'empty': report['segments'] = []
    elif defect == 'backwards': report['segments'][1]['start'] = 0.05
    elif defect == 'lost-text': report['segments'].pop()
    elif defect == 'changed-text': report['segments'][0]['text'] = 'Λάθος'
    elif defect == 'nested-nan': report['segments'][0]['extra'] = {'bad': float('nan')}
    elif defect == 'unicode': report['segments'][0]['speaker'] = '\ud800'
    elif defect == 'warning-string': report['warnings'] = 'Labels are estimates.'
    elif defect == 'warning-object': report['warnings'] = [{'bad': 'not text'}]
    elif defect == 'provenance-secret': report['provenance']['token'] = 'not-a-real-secret'
    elif defect == 'provenance-list': report['provenance'] = []
    elif defect == 'provenance-budget': report['provenance']['oversized'] = 'x' * 4097
    elif defect == 'malformed-segment': report['segments'][0] = None
    elif defect == 'missing-provenance': del report['provenance']
    elif defect == 'shifted-source': report['segments'][1].update(start=3.5, end=3.9)
    elif defect == 'cross-source-merge':
        report['segments'][1].update(end=6.0, text='δεύτερο. Τρίτο.')
        report['segments'].pop()
    elif defect == 'zero-duration': report['segments'][0]['end'] = report['segments'][0]['start']
    elif defect == 'changed-whitespace': report['segments'][0]['text'] = 'Πρώ το'
    monkeypatch.setattr(app, 'assign_speakers', lambda *a, **kw: deepcopy(report))
    recognition = app.RecognitionResult(source, 'el', warnings=['Timing estimate.'],
                                        asr_provenance={'engine': 'synthetic'})
    job = app._new_job('uploaded:fixture.wav', 'Greek dialogue')
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', Path('fixture.wav'),
                          True, 'el', False, recognition, highlights_enabled=True)
    assert job.status == 'done' and source == SOURCE
    saved = library.get(job.id)
    expected = LABELS if defect == 'valid' else SOURCE
    assert saved['segments'] == expected
    assert saved['translations']['el'] == expected
    validate_highlights(saved['highlights'], expected)
    metadata = saved['processing_metadata']
    assert metadata['asr'] == {'engine': 'synthetic'}
    assert metadata['warnings'][0] == 'Timing estimate.'
    if defect == 'valid':
        assert metadata['speakers'] == report['provenance']
        assert metadata['warnings'] == ['Timing estimate.', 'Labels are estimates.']
    else:
        assert 'speakers' not in metadata
        assert len(metadata['warnings']) == 2
        assert 'original transcript retained' in metadata['warnings'][1]
        assert not job.extras['speakers']
    assert job.warnings == metadata['warnings']
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert 'Πρώτο' in archive.read('transcript.txt').decode()
        assert 'Τρίτο.' in archive.read('transcript.txt').decode()
        assert 'not-a-real-secret' not in archive.read('transcript.json').decode()
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(job.id) == saved


def test_projection_admits_fixed_timing_and_existing_word_jitter(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, '_release_audio_models', lambda **kw: None)
    source = deepcopy(SOURCE)
    # The validated fixed-text pass can move an interval away from the
    # baseline. Bind labeled groups to that pass, not the old timestamps.
    adjusted = [{**source[0], 'start': 0.5, 'end': 3.5}, source[1]]
    labels = [{**LABELS[0], 'start': 0.46}, {**LABELS[1], 'end': 3.54}, LABELS[2]]
    report = {'segments': labels, 'warnings': [], 'provenance': {'backend': 'synthetic'}}
    monkeypatch.setattr(app, 'assign_speakers', lambda *a, **kw: deepcopy(report))
    recognition = app.RecognitionResult(source, 'el', speaker_segments=adjusted)
    job = app._new_job('uploaded:fixture.wav', 'Adjusted Greek dialogue')
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', Path('fixture.wav'),
                          True, 'none', False, recognition)
    assert library.get(job.id)['segments'] == labels
    assert source == SOURCE and not job.warnings
