"""Acoustic timestamps must remain numeric and retain observed word extents."""
from copy import deepcopy

import enhancements
import pytest


@pytest.mark.parametrize('bad', ['0', '1', False, True, 10**400, None, float('nan'), float('inf')], ids=['zero-string','one-string','false','true','overflow','null','nan','infinity'])
@pytest.mark.parametrize('field', ['start','end'])
def test_invalid_turn_timestamps_fail_closed(bad, field):
    source = [{'start': 0, 'end': 2, 'text': 'Πρώτο'}]
    turn = {'start': 0, 'end': 2, 'speaker': 'a'}
    turn[field] = bad
    with pytest.raises(enhancements.EnhancementError, match='invalid timestamps'):
        enhancements._speaker_alignment(source, [turn])
    assert source == [{'start': 0, 'end': 2, 'text': 'Πρώτο'}]


@pytest.mark.parametrize('label', ['voice', None])
@pytest.mark.parametrize('last_end', [1.0004, 1.0008, 1.001])
def test_same_label_word_group_preserves_maximum_observed_end(label, last_end):
    source = [{'start': 0.9, 'end': 1.1, 'text': 'Ναι συμφωνώ', '_words': [
        {'start': 0.99, 'end': 1.0008, 'word': 'Ναι'},
        {'start': 1.0002, 'end': last_end, 'word': ' συμφωνώ'}]}]
    before = deepcopy(source)
    result, warnings, timed = enhancements._word_speaker_alignment(source,
        [{'start': 0.9, 'end': 1.1, 'speaker': label}])
    assert source == before and timed == 1
    assert result == [{'start': 0.99, 'end': max(1.0008, last_end), 'text': 'Ναι συμφωνώ',
                       'speaker': 'Speaker 1' if label else 'Unknown speaker'}]
    assert bool(warnings) is (label is None)


def test_numeric_turns_remain_supported():
    source = [{'start': 0, 'end': 2.0, 'text': 'yes'}]
    assert enhancements._speaker_alignment(source, [{'start': 0.0, 'end': 2, 'speaker': 'a'}]) == (
        [{**source[0], 'speaker': 'Speaker 1'}], [])


@pytest.mark.parametrize('bad_turn', [False, True])
def test_saved_timing_and_invalid_turn_fallback_survive_restore(tmp_path, monkeypatch, bad_turn):
    import app
    import library
    import library_backup
    from fastapi.testclient import TestClient

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setenv('LINKSCRIBE_SPEAKER_BACKEND', 'speechbrain')
    source = [{'start': 0.9, 'end': 1.1, 'text': 'Ναι συμφωνώ'}]
    timed_source = [{**source[0], '_words': [
        {'start': 0.99, 'end': 1.0008, 'word': 'Ναι'},
        {'start': 1.0002, 'end': 1.0004, 'word': ' συμφωνώ'}]}]
    recognition = app.RecognitionResult(source, 'el', speaker_segments=timed_source)
    turns = [{'start': '0.9' if bad_turn else 0.9, 'end': 1.1, 'speaker': 'a'}]
    monkeypatch.setattr(enhancements, '_public_speaker_analysis', lambda path: {
        'turns': turns, 'backend': 'synthetic', 'model': {'id': 'fixture'}, 'settings': {}})
    job = app._new_job('uploaded:fixture.wav', 'Greek dialogue')
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', tmp_path / 'fixture.wav',
                          True, 'none', False, recognition, highlights_enabled=True)
    assert job.status == 'done'
    saved = library.get(job.id)
    expected = source if bad_turn else [dict(start=0.99, end=1.0008, text='Ναι συμφωνώ', speaker='Speaker 1')]
    assert saved['segments'] == expected
    assert source == [{'start': 0.9, 'end': 1.1, 'text': 'Ναι συμφωνώ'}]
    if bad_turn:
        assert any('invalid timestamps' in w for w in saved['processing_metadata']['warnings']), saved['processing_metadata']['warnings']
        assert 'speakers' not in saved['processing_metadata']
    else:
        assert saved['processing_metadata']['speakers']['backend'] == 'synthetic'
    with TestClient(app.app) as client:
        root = f'/api/library/{job.id}'
        assert client.get(root).json()['segments'] == expected
        assert 'Ναι συμφωνώ' in client.get(root + '/download/txt').text
        assert client.get(root + '/download/json').json()['segments'] == expected
    payload, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(payload)['imported'] == 1
    assert library.get(job.id) == saved
