"""Repeated high-nonspeech cues remain intact but get bounded review advice."""
import json
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from asr_coverage_review import RATE, review_warning


def cue(a, b, text='Repeated phrase in the recording.'):
    return dict(start=a, end=b, text=text)


def rows():
    return [cue(0, 2, 'An actual spoken introduction.')] + [cue(i, i+2) for i in range(4, 12, 2)]


def warn(segments, scores, duration=30):
    # Continuous nonzero PCM: the earlier exact-zero island heuristic cannot help.
    audio = np.full(duration*RATE, 0.001, np.float32)
    before = json.dumps(segments), audio.tobytes()
    result = review_warning(audio, segments, no_speech_scores=scores)
    assert (json.dumps(segments), audio.tobytes()) == before
    return result


def test_exact_high_score_repetition_is_reviewable():
    result = warn(rows(), [0.1]+[0.87]*4)
    assert '00:00:04–00:00:12' in result and 'Original recognized text retained' in result


def test_punctuation_and_case_space_variants():
    segments = rows()
    for segment in segments[1:]:
        segment['text'] = ' ... '
    assert '00:00:04–00:00:12' in warn(segments, [0.1]+[0.89]*4)
    segments = rows()
    segments[2]['text'] = ' REPEATED  phrase in the recording. '
    assert '00:00:04–00:00:12' in warn(segments, [0.1]+[0.89]*4)


@pytest.mark.parametrize('bad', [0.79, None, float('nan'), float('inf'), True, 1.01, '0.9'])
def test_invalid_or_low_scores_break_run(bad):
    assert warn(rows(), [0.1, 0.9, bad, 0.9, 0.9]) is None


def test_legitimate_repetition_and_misaligned_scores():
    assert warn(rows(), [0.1]*5) is None
    assert warn(rows(), [0.9]*4) is None
    assert warn(rows(), None) is None
    assert warn(rows()[:4], [0.1]+[0.9]*3) is None
    altered = rows(); altered[2]['text'] = 'Different phrase.'
    assert warn(altered, [0.1]+[0.9]*4) is None
    altered = rows(); altered[3]['start'] += 0.6
    assert warn(altered, [0.1]+[0.9]*4) is None
    altered = [cue(0, 2) for _ in range(4)]
    assert warn(altered, [0.9]*4) is None


def test_chronological_warning_cap():
    segments = [cue(4*i+j*0.8, 4*i+j*0.8+0.8, str(i)) for i in range(5) for j in range(4)]
    # These are too short even if repeated, and separate runs cannot accumulate.
    assert warn(segments, [0.9]*20) is None
    segments = [cue(i*10+j*2, i*10+j*2+2, str(i)) for i in range(5) for j in range(4)]
    result = warn(segments, [0.9]*20, 50)
    assert '00:00:00–00:00:08, 00:00:10–00:00:18, 00:00:20–00:00:28' in result
    assert 'More possible review areas are not listed.' in result
    assert len(result.encode()) <= 256


def test_real_worker_and_saved_exports(monkeypatch, tmp_path):
    import app
    import library
    monkeypatch.setattr(library, 'DB_FILE', tmp_path/'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path/'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    audio = np.full(30*RATE, 0.001, np.float32)
    segments = rows()
    scores = [0.1]+[0.87]*4
    job = app._new_job('uploaded:owned.wav')
    media = job.workdir/'input.wav'; media.write_bytes(b'controlled media boundary')
    calls = []
    def transcribe(value, **options):
        assert value is audio
        calls.append(options)
        native = [SimpleNamespace(**s, no_speech_prob=p) for s,p in zip(segments,scores)]
        native.insert(2, SimpleNamespace(start=5,end=5.1,text=' ',no_speech_prob=0.1))
        return iter(native), SimpleNamespace(language='en')
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **k: audio)
    monkeypatch.setattr(app, '_whisper_model', lambda *_: SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app, '_check_uploaded_duration', lambda *_: None)
    app._guarded_worker(job.id, app._process_upload, media, 'en', 'small')
    assert calls == [dict(language='en', beam_size=5, vad_filter=False, no_speech_threshold=0.6,
                          condition_on_previous_text=False, word_timestamps=False)]
    assert job.status == 'done' and not media.exists()
    saved = library.get(job.id)
    assert saved['segments'] == segments
    assert len(job.warnings) == 1 and '00:00:04–00:00:12' in job.warnings[0]
    warning = review_warning(audio, segments, no_speech_scores=scores)
    assert warning and saved['processing_metadata']['warnings'] == job.warnings == [warning]
    with zipfile.ZipFile(job.workdir/'transcript.zip') as archive:
        assert archive.read('transcript.txt') == ''.join(s['text']+'\n' for s in segments).encode()
        assert json.loads(archive.read('transcript.json'))['processing_metadata'] == saved['processing_metadata']
