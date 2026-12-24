"""Ordered source admission; preserve genuine overlaps and native sub-ms intervals."""
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup
from source_highlights import select_highlights, validate_highlights
from test_caption_admission import Track, cue, install as install_captions
from test_asr_admission import segment, install as install_asr


@pytest.fixture(params=['captions', 'asr'])
def acquire(request, monkeypatch):
    def run(intervals):
        if request.param == 'captions':
            install_captions(monkeypatch, Track('el', [cue(text, start, end - start)
                                                      for text, start, end in intervals]))
            return app._captions('example', 'el')[0]
        install_asr(monkeypatch, [segment(text, start, end) for text, start, end in intervals])
        return app._recognize('unused', 'el', 'tiny').segments
    return run


def test_backwards_source_start_rejected_before_publication(acquire):
    with pytest.raises(app.ReadableError, match='chronological order'):
        acquire([('Πρώτο.', 1.0, 1.5), ('Δεύτερο.', 0.5, 0.9)])


def test_backwards_start_hidden_by_rounding_is_still_rejected(acquire):
    with pytest.raises(app.ReadableError, match='chronological order'):
        acquire([('Πρώτο.', 1.0004, 1.5), ('Δεύτερο.', 1.0001, 1.6)])


def test_equal_starts_and_overlapping_intervals_are_preserved(acquire):
    intervals = [('Πρώτο.', 0.25, 1.5), ('Δεύτερο.', 0.25, 0.75), ('Τρίτο.', 0.5, 1.9)]
    assert acquire(intervals) == [dict(text=text, start=start, end=end) for text, start, end in intervals]


def test_rounding_cannot_reverse_an_ordered_native_sequence(acquire):
    # The long first cue rounds upward to 1.001, but the tiny second cue
    # must keep native precision because rounding would erase its duration.
    # Captions enforce a 0.1s minimum, so their ordinary rounded result is
    # already ordered; both acquisition paths must support highlights.
    intervals = [('Πρώτο.', 1.0006, 1.5), ('Δεύτερο.', 1.0007, 1.0008)]
    result = acquire(intervals)
    assert result[0]['start'] <= result[1]['start']
    assert [item['text'] for item in result] == [text for text, _, _ in intervals]
    validate_highlights(select_highlights(result), result)


def test_caption_boundary_rounding_preserves_native_intervals(monkeypatch):
    install_captions(monkeypatch, Track('el', [cue('Πρώτο.', 7199.9996, 0.0),
                                               cue('Δεύτερο.', 7199.9997, 0.0)]))
    segments, _ = app._captions('example', 'el')
    # Both starts must remain before their physical end, not at 7200.
    assert segments == [{'start': 7199.9996, 'end': 7200, 'text': 'Πρώτο.'},
                        {'start': 7199.9997, 'end': 7200, 'text': 'Δεύτερο.'}]


def test_invalid_track_does_not_try_another_caption_track(monkeypatch):
    alternate = Track('el', [cue('Alternative.')], generated=True)
    install_captions(monkeypatch, Track('el', [cue('First.', 1), cue('Second.', 0)]), alternate)
    with pytest.raises(app.ReadableError, match='chronological order'):
        app._captions('example', 'el')
    assert alternate.calls == 0


@pytest.fixture
def site(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda func, *args: func(*args))
    monkeypatch.setattr(app, '_check_uploaded_duration', lambda *_: None)
    with TestClient(app.app) as client:
        yield client


def upload(site):
    response = site.post('/api/upload', files={'file': ('owned.wav', b'controlled media', 'audio/wav')},
                         data={'consent': 'true', 'highlights': 'true', 'language': 'el'})
    assert response.status_code == 200, response.text
    return response.json()['id']


def test_invalid_upload_never_publishes_partial_transcript(site, monkeypatch):
    install_asr(monkeypatch, [segment('First.', 1, 1.5), segment('Second.', 0, 0.5)])
    identifier = upload(site)
    result = site.get(f'/api/jobs/{identifier}').json()
    assert result['status'] == 'error' and 'chronological order' in result['error']
    assert library.get(identifier) is None
    assert not list(app.jobs[identifier].workdir.glob('input.*'))
    assert not list(app.jobs[identifier].workdir.glob('transcript.*'))


def test_ordered_native_precision_survives_upload_highlights_export_and_restore(site, monkeypatch):
    native = [{'start': 1.0006, 'end': 1.5, 'text': 'Πρώτο.'},
              {'start': 1.0007, 'end': 1.0008, 'text': 'Δεύτερο.'}]
    install_asr(monkeypatch, [segment(**item) for item in native])
    identifier = upload(site)
    result = site.get(f'/api/jobs/{identifier}').json()
    assert result['status'] == 'done' and result['extras']['highlights']
    original = library.get(identifier)
    assert original['segments'] == native
    validate_highlights(original['highlights'], native)
    root = f'/api/library/{identifier}/download/'
    assert site.get(root + 'json').json()['segments'] == native
    assert site.get(root + 'highlights_json').json() == original['highlights']
    assert site.get(root + 'srt').status_code == 422  # A genuinely sub-ms interval.
    with zipfile.ZipFile(io.BytesIO(site.get(root + 'zip').content)) as archive:
        assert {'transcript.txt', 'transcript.json', 'highlights.json', 'export-notes.txt'} <= set(archive.namelist())
    backup, count = library_backup.make_backup()
    assert count == 1 and library.delete(identifier)
    app.jobs.clear()
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(identifier) == original
