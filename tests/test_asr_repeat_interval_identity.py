"""Repeated identical time intervals are not independent acoustic evidence."""
import json
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from asr_coverage_review import RATE, review_warning


def cue(a, b, text='Repeated phrase in the recording.'):
    return dict(start=a, end=b, text=text)


def warning(rows, scores=None):
    audio = np.full(20 * RATE, 0.001, np.float32)
    before = audio.tobytes(), json.dumps(rows)
    result = review_warning(audio, rows, no_speech_scores=scores if scores is not None else [0.87] * len(rows))
    assert (audio.tobytes(), json.dumps(rows)) == before
    return result


@pytest.mark.parametrize('rows', [
    [cue(1, 8) for _ in range(4)],
    [cue(1, 3), cue(1, 3), cue(3, 5), cue(5, 7)],
    [cue(1, 7), cue(1, 5), cue(1, 7), cue(1, 5)],
    [cue(1, 8), cue(1, 8, ' REPEATED  PHRASE in the recording. '), cue(1, 8), cue(1, 8)],
])
def test_duplicate_bounds_cannot_supply_four_independent_cues(rows):
    assert warning(rows) is None


@pytest.mark.parametrize('rows', [
    [cue(1, 3), cue(3, 5), cue(5, 7), cue(7, 9)],
    [cue(1, 3), cue(1, 3), cue(3, 5), cue(5, 7), cue(7, 9), cue(7, 9)],
    [cue(1, 3.1), cue(3, 5.1), cue(5, 7.1), cue(7, 9)],
    [cue(1, 3), cue(3, 5), cue(5, 7), cue(7, 9)] + [cue(7, 10)],
])
def test_four_distinct_intervals_still_warn(rows):
    assert '00:00:01–' in warning(rows)


def test_low_score_still_breaks_repeat_run():
    rows = [cue(1, 3), cue(3, 5), cue(3, 5), cue(5, 7), cue(7, 9)]
    assert warning(rows, [0.87, 0.87, 0.1, 0.87, 0.87]) is None


def test_worker_keeps_duplicate_source_cues_and_exports(monkeypatch, tmp_path):
    import app
    import library
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    audio = np.full(20 * RATE, 0.001, np.float32)
    rows = [cue(0, 0.8, 'A real introduction.'), *[cue(1, 8) for _ in range(4)]]
    scores = [0.1, 0.87, 0.87, 0.87, 0.87]
    job = app._new_job('uploaded:owned.wav')
    media = job.workdir / 'input.wav'
    media.write_bytes(b'controlled native boundary')
    native = [SimpleNamespace(**row, no_speech_prob=score) for row, score in zip(rows, scores)]
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **k: audio)
    monkeypatch.setattr(app, '_whisper_model', lambda *_: SimpleNamespace(transcribe=lambda *a, **k:
        (iter(native), SimpleNamespace(language='en'))))
    monkeypatch.setattr(app, '_check_uploaded_duration', lambda *_: None)
    app._guarded_worker(job.id, app._process_upload, media, 'en', 'small')
    assert job.status == 'done' and not media.exists()
    saved = library.get(job.id)
    assert saved['segments'] == rows
    assert not job.warnings and not saved['processing_metadata'].get('warnings')
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert archive.read('transcript.txt') == ''.join(s['text'] + '\n' for s in rows).encode()
        assert json.loads(archive.read('transcript.json'))['segments'] == rows
