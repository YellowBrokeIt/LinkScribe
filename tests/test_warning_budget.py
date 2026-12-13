"""Warning budget controls plus full worker/backup regressions."""
from copy import deepcopy
from pathlib import Path

import pytest

import app
import library
import library_backup


@pytest.mark.parametrize('kind', ['count', 'bytes', 'nodes'])
def test_reserve(kind):
    if kind == 'count':
        metadata, warnings = {}, ['ok'] * 94
    elif kind == 'bytes':
        metadata, warnings = {'asr': {'note': ['x' * 4096] * 7 + ['x' * 3900]}}, []
    else:
        metadata, warnings = {'asr': {'notes': [[0] * 100 for _ in range(10)]}}, ['x'] * 8
    library._processing_metadata_json({**metadata, 'warnings': warnings})
    with pytest.raises(ValueError):
        app._validate_warning_budget(metadata, warnings, 7)


@pytest.mark.parametrize('detail', ['x' * 4097, '\ud800', 'α' * 4096, 'ordinary detail'],
                         ids=['length', 'unicode', 'bytes', 'ordinary'])
def test_append(detail):
    metadata = {'asr': {'note': ['x' * 4096] * 7}}
    warnings = ['ordinary timing']
    app._validate_warning_budget(metadata, warnings, 7)
    app._append_optional_warning(metadata, warnings, detail, 'fallback', 6)
    assert warnings[-1] == ('ordinary detail' if detail == 'ordinary detail' else 'fallback')
    library._processing_metadata_json({**metadata, 'warnings': warnings + ['x' * 256] * 6})


def test_sequential():
    metadata = {'asr': {'engine': 'fake'}}
    warnings = ['timing'] * 93
    app._validate_warning_budget(metadata, warnings, 7)
    for reserve in (6, 5, 4, 3):
        app._append_optional_warning(metadata, warnings, 'x' * 4097, 'optional result unavailable', reserve)
    final = warnings + ['x' * 256] * 3
    assert len(final) == 100
    library._processing_metadata_json({**metadata, 'warnings': final})


def setup_job(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, '_release_audio_models', lambda **kw: None)
    return app._new_job('uploaded:fixture.wav', 'Greek dialogue')


def fail_with(exc):
    def fail(*args, **kwargs):
        raise exc
    return fail


def verify_restore(tmp_path, monkeypatch, job):
    saved = library.get(job.id)
    assert saved is not None
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(job.id) == saved


def test_bad_warning_details_do_not_destroy_recognition(tmp_path, monkeypatch):
    job = setup_job(tmp_path, monkeypatch)
    source = [{'start': 0.0001, 'end': 0.0002, 'text': 'Πρώτο.'}]
    monkeypatch.setattr(app, 'select_highlights', fail_with(ValueError('x' * 4097)))
    monkeypatch.setattr(app, 'translate_segments', fail_with(app.EnhancementError('\ud800')))
    monkeypatch.setattr(app, 'summarize_segments', fail_with(library_backup.BackupError('α' * 4097)))
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', None,
                          False, 'en', True, highlights_enabled=True)
    assert job.status == 'done'
    saved = library.get(job.id)
    assert saved['segments'] == source and not saved['translations'] and not saved['summary']
    assert len(job.warnings) == 4
    for prefix in ('Source highlights', 'Translation', 'Summary', 'transcript.srt'):
        assert any(w.startswith(prefix) for w in job.warnings)
    assert saved['processing_metadata']['warnings'] == job.warnings
    verify_restore(tmp_path, monkeypatch, job)


@pytest.mark.parametrize('count', [94, 100])
def test_speaker_report_keeps_room_for_later_notices(tmp_path, monkeypatch, count):
    job = setup_job(tmp_path, monkeypatch)
    source = [{'start': 0.0001, 'end': 0.0002, 'text': 'Πρώτο.'}]
    labels = [{**source[0], 'speaker': 'Speaker 1'}]
    report = {'segments': labels, 'warnings': ['estimate'] * count,
              'provenance': {'backend': 'synthetic'}}
    monkeypatch.setattr(app, 'assign_speakers', lambda *a, **kw: deepcopy(report))
    monkeypatch.setattr(app, 'select_highlights', fail_with(ValueError('no highlights')))
    monkeypatch.setattr(app, 'summarize_segments', fail_with(app.EnhancementError('no summary')))
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', Path('fixture.wav'),
                          True, 'el', True, highlights_enabled=True)
    assert job.status == 'done'
    saved = library.get(job.id)
    expected = labels if count == 94 else source
    assert saved['segments'] == expected and saved['translations']['el'] == expected
    warnings = saved['processing_metadata']['warnings']
    assert ('speakers' in saved['processing_metadata']) == (count == 94)
    assert any(w.startswith('Source highlights:') for w in warnings)
    assert any(w.startswith('Summary:') for w in warnings)
    assert any(w.startswith('transcript.srt') for w in warnings)
    assert any(w.startswith('translation_el.srt') for w in warnings)
    assert library.append_processing_warning(job.id, 'Some temporary media could not be removed.')
    verify_restore(tmp_path, monkeypatch, job)
