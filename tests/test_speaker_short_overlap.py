"""A short word must not get an arbitrary label when voices overlap."""
from copy import deepcopy

import pytest

import enhancements


def turn(start, end, speaker):
    return {'start': start, 'end': end, 'speaker': speaker}


@pytest.mark.parametrize('start,end', [(0, .1), (12.125, 12.25), (7199.9, 7200)])
def test_fully_overlapping_short_voices_are_unassigned(start, end):
    source = [{'start': start, 'end': end, 'text': 'Ναι'}]
    for labels in [('a', 'b'), ('b', 'a')]:
        output, warnings = enhancements._speaker_alignment(source, [turn(start, end, label) for label in labels])
        assert output == [{**source[0], 'speaker': 'Unknown speaker'}]
        assert any('multiple voices' in warning for warning in warnings)


def test_relative_secondary_coverage_abstains_but_tiny_boundary_jitter_does_not():
    source = [{'start': 0, 'end': .2, 'text': 'Yes'}]
    output, warnings = enhancements._speaker_alignment(source, [turn(0, .2, 'a'), turn(.14, .2, 'b')])
    assert output[0]['speaker'] == 'Unknown speaker'
    assert any('multiple voices' in warning for warning in warnings)
    output, warnings = enhancements._speaker_alignment(source, [turn(0, .2, 'a'), turn(.18, .2, 'b')])
    assert output[0]['speaker'] == 'Speaker 1' and not warnings


def test_union_of_other_voices_counts_overlapping_evidence_once():
    source = [{'start': 0, 'end': 1, 'text': 'Speech'}]
    main = turn(0, 1, 'a')
    output, warnings = enhancements._speaker_alignment(source, [main, turn(.1, .2, 'b'), turn(.3, .4, 'c')])
    assert output[0]['speaker'] == 'Unknown speaker'
    assert any('multiple voices' in warning for warning in warnings)
    output, warnings = enhancements._speaker_alignment(source, [main, turn(.1, .2, 'b'), turn(.1, .2, 'c')])
    assert output[0]['speaker'] == 'Speaker 1' and not warnings


def test_absolute_threshold_still_applies_to_long_utterances():
    source = [{'start': 0, 'end': 8, 'text': 'Speech'}]
    output, warnings = enhancements._speaker_alignment(source, [turn(0, 8, 'a'), turn(4, 4.3, 'b')])
    assert output[0]['speaker'] == 'Unknown speaker'
    assert any('multiple voices' in warning for warning in warnings)


def test_short_overlap_keeps_actual_word_text_timing_and_following_label():
    source = [{'start': 0, 'end': .8, 'text': 'Ναι συμφωνώ', '_words': [
        {'start': .1, 'end': .2, 'word': 'Ναι'}, {'start': .3, 'end': .8, 'word': ' συμφωνώ'}]}]
    original = deepcopy(source)
    output, warnings, timed = enhancements._word_speaker_alignment(source, [turn(0, .8, 'a'), turn(.1, .2, 'b')])
    assert output == [dict(start=.1, end=.2, text='Ναι', speaker='Unknown speaker'),
                      dict(start=.3, end=.8, text='συμφωνώ', speaker='Speaker 1')]
    assert source == original and timed == 1
    assert any('multiple voices' in warning for warning in warnings)


def test_unknown_overlapping_evidence_is_not_a_known_competing_voice():
    source = [{'start': 0, 'end': .1, 'text': 'Yes'}]
    output, warnings = enhancements._speaker_alignment(source, [turn(0, .1, 'a'), turn(0, .1, None)])
    assert output[0]['speaker'] == 'Speaker 1' and not warnings


def test_saved_short_overlap_retains_words_warning_and_provenance(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import app
    import library
    import library_backup

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setenv('LINKSCRIBE_SPEAKER_BACKEND', 'speechbrain')
    source = [{'start': 0, 'end': .8, 'text': 'Ναι συμφωνώ'}]
    timed_source = [{**source[0], '_words': [{'start': .1, 'end': .2, 'word': 'Ναι'},
                                            {'start': .3, 'end': .8, 'word': ' συμφωνώ'}]}]
    recognition = app.RecognitionResult(source, 'el', speaker_segments=timed_source)
    monkeypatch.setattr(enhancements, '_public_speaker_analysis', lambda path: {
        'turns': [turn(0, .8, 'a'), turn(.1, .2, 'b')], 'backend': 'synthetic',
        'model': {'id': 'fixture'}, 'settings': {}})
    job = app._new_job('uploaded:fixture.wav', 'Greek dialogue')
    app._enhance_and_save(job.id, source, 'el', 'local_audio_ai', tmp_path/'fixture.wav', True, 'none', False, recognition)
    assert job.status == 'done'
    saved = library.get(job.id)
    assert [s['speaker'] for s in saved['segments']] == ['Unknown speaker', 'Speaker 1']
    assert ' '.join(s['text'] for s in saved['segments']) == source[0]['text']
    assert any('multiple voices' in w for w in saved['processing_metadata']['warnings'])
    assert saved['processing_metadata']['speakers']['settings']['alignment']['secondary_voice_tolerance_observed_speech_share'] == .15
    with TestClient(app.app) as client:
        prefix = f'/api/library/{job.id}'
        assert client.get(prefix).json()['segments'] == saved['segments']
        assert 'Unknown speaker: Ναι' in client.get(prefix+'/download/txt').text
        assert client.get(prefix+'/download/vtt').status_code == 200
    payload, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path/'restored.sqlite3')
    assert library_backup.restore_backup(payload)['imported'] == 1
    assert library.get(job.id) == saved
