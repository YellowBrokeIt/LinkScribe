"""Overlapping review evidence must not hide independent later areas."""
import json
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from asr_coverage_review import RATE, review_warning


def cue(a, b, text='Five words in a sentence'):
    return dict(start=a, end=b, text=text)


def fixture(*, extra=False):
    audio = np.zeros(60 * RATE, np.float32)
    for a, b in [(0, 3), (8, 12), (16, 20), (30, 33), (40, 43)] + ([(50, 53)] if extra else []):
        audio[a*RATE:b*RATE] = 0.001
    # Overlapping and equal starts are allowed by the ASR admission contract.
    rows = [cue(0, 3), cue(7, 21), cue(7, 21), cue(8, 22), cue(9, 23)]
    return audio, rows, [0.1] + [0.9]*4


@pytest.mark.parametrize('scores', [False, True])
@pytest.mark.parametrize('extra', [False, True])
def test_distinct_areas_have_priority_over_overlapping_evidence(scores, extra):
    audio, rows, probs = fixture(extra=extra)
    before = audio.tobytes(), json.dumps(rows)
    warning = review_warning(audio, rows, no_speech_scores=probs if scores else None)
    assert '00:00:07–00:00:23, 00:00:30–00:00:33, 00:00:40–00:00:43' in warning
    assert ('More possible review areas are not listed.' in warning) == extra
    assert len(warning.encode()) <= 256
    assert (audio.tobytes(), json.dumps(rows)) == before


def test_disjoint_repeats_touching_at_display_boundary_stay_separate():
    audio = np.full(20*RATE, 0.001, np.float32)
    rows = [cue(i, i+1.5, 'first') for i in (0, 1.5, 3, 4.5)]
    rows += [cue(i, i+1.5, 'second') for i in (6, 7.5, 9, 10.5)]
    warning = review_warning(audio, rows, no_speech_scores=[0.9]*8)
    assert '00:00:00–00:00:06, 00:00:06–00:00:12' in warning
    assert 'More possible' not in warning


def test_distinct_sample_spans_overlapping_after_display_rounding_are_one_area():
    audio = np.full(20*RATE, 0.001, np.float32)
    rows = [cue(i, i+1.5, 'first') for i in (0.1, 1.6, 3.1, 4.6)]
    rows += [cue(i, i+1.5, 'second') for i in (6.2, 7.7, 9.2, 10.7)]
    warning = review_warning(audio, rows, no_speech_scores=[0.9]*8)
    assert '00:00:00–00:00:13:' in warning
    assert 'More possible' not in warning


def test_upload_persists_distinct_navigation_without_changing_original(monkeypatch, tmp_path):
    import app
    import library
    monkeypatch.setattr(library, 'DB_FILE', tmp_path/'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path/'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    audio, rows, scores = fixture(extra=True)
    job = app._new_job('uploaded:owned.wav')
    media = job.workdir/'input.wav'
    media.write_bytes(b'controlled media boundary')
    calls = []
    def transcribe(value, **options):
        assert value is audio
        calls.append(options)
        return iter(SimpleNamespace(**s, no_speech_prob=p) for s,p in zip(rows,scores)), SimpleNamespace(language='en')
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **k: audio)
    monkeypatch.setattr(app, '_whisper_model', lambda *_: SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app, '_check_uploaded_duration', lambda *_: None)
    app._guarded_worker(job.id, app._process_upload, media, 'en', 'small')
    assert len(calls) == 1 and calls[0]['vad_filter'] is False
    assert job.status == 'done' and not media.exists()
    saved = library.get(job.id)
    assert saved['segments'] == rows
    assert len(job.warnings) == 1
    assert '00:00:07–00:00:23, 00:00:30–00:00:33, 00:00:40–00:00:43' in job.warnings[0]
    assert 'More possible review areas are not listed.' in job.warnings[0]
    assert saved['processing_metadata']['warnings'] == job.warnings
    with zipfile.ZipFile(job.workdir/'transcript.zip') as archive:
        assert archive.read('transcript.txt') == ''.join(s['text']+'\n' for s in rows).encode()
        assert json.loads(archive.read('transcript.json'))['processing_metadata'] == saved['processing_metadata']
