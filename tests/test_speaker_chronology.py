"""Optional word-level speaker alignment must keep saved source chronology."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

import app
import enhancements
import library
import library_backup


def _segment(start, end, text, words=None):
    item = {'start': start, 'end': end, 'text': text}
    if words is not None:
        item['_words'] = [{'start': a, 'end': b, 'word': t} for a,b,t in words]
    return item


def _turn(start, end, speaker):
    return {'start': start, 'end': end, 'speaker': speaker}


def _jitter_fixture():
    # Segment intervals do not overlap, but the permitted +/-50 ms word
    # evidence tolerance lets the second word group begin before the first.
    source = [_segment(0, 1, 'Πρώτο', [(0.99, 1, 'Πρώτο')]),
              _segment(1, 2, 'Δεύτερο', [(0.96, 1.8, 'Δεύτερο')]),
              _segment(3, 5, 'Τρίτο τέταρτο', [(3.1, 3.8, 'Τρίτο'), (4.1, 4.8, ' τέταρτο')])]
    turns = [_turn(0, 2, 'a'), _turn(3, 4, 'b'), _turn(4, 5, 'c')]
    return source, turns


def test_boundary_jitter_keeps_other_valid_word_evidence():
    source, turns = _jitter_fixture()
    before = deepcopy(source)
    result, warnings, timed = enhancements._word_speaker_alignment(source, turns)
    assert source == before
    assert [(s['start'], s['end'], s['text']) for s in result] == [
        (0.99, 1, 'Πρώτο'), (1, 2, 'Δεύτερο'),
        (3.1, 3.8, 'Τρίτο'), (4.1, 4.8, 'τέταρτο')]
    assert timed == 2
    assert any('chronological order' in warning for warning in warnings)
    library_backup._validate_timed_enhancements(result, {}, None)


def test_late_word_does_not_cross_following_original_start():
    source = [_segment(0, 5, 'First late', [(0.1, 0.8, 'First'), (4.1, 4.8, ' late')]),
              _segment(3, 6, 'Overlapping source'),
              _segment(7, 9, 'Next', [(7.2, 8.8, 'Next')])]
    turns = [_turn(0, 2, 'a'), _turn(2, 6, 'b'), _turn(7, 9, 'c')]
    result, warnings, timed = enhancements._word_speaker_alignment(source, turns)
    assert [(s['start'], s['end'], s['text']) for s in result] == [
        (0, 5, 'First late'), (3, 6, 'Overlapping source'), (7.2, 8.8, 'Next')]
    assert timed == 1
    assert any('chronological order' in warning for warning in warnings)
    library_backup._validate_timed_enhancements(result, {}, None)


def test_equal_word_starts_remain_valid():
    source = [_segment(0, 1, 'First', [(0.99, 1, 'First')]),
              _segment(1, 2, 'Second', [(0.99, 1.8, 'Second')])]
    result, warnings, timed = enhancements._word_speaker_alignment(source, [_turn(0, 2, 'a')])
    assert [s['start'] for s in result] == [0.99, 0.99]
    assert timed == 2 and not warnings


def test_submillisecond_reverse_word_start_is_not_sorted_or_shifted():
    source = [_segment(0, 1, 'First second', [(0.5002, 0.5004, 'First'), (0.5001, 0.9, ' second')])]
    result, warnings, timed = enhancements._word_speaker_alignment(source, [_turn(0, 1, 'a')])
    assert result == [{'start': 0, 'end': 1, 'text': 'First second', 'speaker': 'Speaker 1'}]
    assert timed == 0
    assert any('chronological order' in warning for warning in warnings)


def test_actual_save_export_and_backup_after_jitter(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setenv('LINKSCRIBE_SPEAKER_BACKEND', 'speechbrain')
    source, turns = _jitter_fixture()
    baseline = [{k:v for k,v in item.items() if k != '_words'} for item in source]
    recognition = app.RecognitionResult(baseline, 'el', speaker_segments=source)
    monkeypatch.setattr(enhancements, '_public_speaker_analysis', lambda path: {
        'turns': turns, 'backend': 'synthetic', 'model': {'id': 'fixture'}, 'settings': {}})
    job = app._new_job('uploaded:fixture.wav', 'Greek dialogue')
    app._enhance_and_save(job.id, baseline, 'el', 'local_audio_ai', tmp_path/'fixture.wav',
                          True, 'none', False, recognition)
    assert job.status == 'done'
    # Parent persisted backward starts successfully but could not read or back
    # up the record. Check the actual API and restored database, not just helper output.
    backup, count = library_backup.make_backup()
    assert count == 1
    saved = library.get(job.id)
    assert saved['segments'][1]['text'] == 'Δεύτερο'
    assert any('chronological order' in w for w in saved['processing_metadata']['warnings'])
    with TestClient(app.app) as client:
        root = f'/api/library/{job.id}'
        assert client.get(root).json()['segments'] == saved['segments']
        assert 'Δεύτερο' in client.get(root+'/download/txt').text
        assert client.get(root+'/download/vtt').status_code == 200
    monkeypatch.setattr(library, 'DB_FILE', tmp_path/'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(job.id) == saved
