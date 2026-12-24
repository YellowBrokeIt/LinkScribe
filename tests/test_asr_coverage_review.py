"""Coverage advice preserves source, recognition and durable export contracts."""
import json
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from asr_coverage_review import RATE, review_regions, review_warning


def pcm(*islands, duration=30):
    audio = np.zeros(duration*RATE, np.float32)
    for a,b in islands:
        audio[int(a*RATE):int(b*RATE)] = np.float32(0.001)
    return audio


def cue(a,b,text='Five words in a sentence'):
    return dict(start=a,end=b,text=text)


def test_stretched_repeat_and_uncovered_tail():
    audio = pcm((0,4),(7,10),(12,16),(18,21),(25,28))
    segments = [cue(0,4),cue(7,21)]
    before = audio.tobytes(), json.dumps(segments)
    assert review_regions(audio,segments) == [(7*RATE,21*RATE,'stretched_repeat'),(25*RATE,28*RATE,'uncovered_sound')]
    warning = review_warning(audio,segments)
    assert '00:00:07–00:00:21' in warning and '00:00:25–00:00:28' in warning
    assert 'may be non-speech' in warning and 'Original recognized text retained' in warning
    assert (audio.tobytes(),json.dumps(segments)) == before


@pytest.mark.parametrize('segments', [[cue(0,5),cue(8,12),cue(20,25)],
    [cue(0,5),cue(8,12),cue(19.8,25)], [cue(0,5),cue(8,10),cue(10,12),cue(20,25)]])
def test_fully_covered_and_legitimate_repetition(segments):
    assert review_regions(pcm((0,5),(8,12),(20,25)),segments) == []


def test_one_long_continuous_island_does_not_infer_speech():
    assert review_regions(pcm((0,29)),[cue(0,3)]) == []
    assert review_regions(np.zeros(30*RATE,np.float32),[cue(0,3)]) == []
    assert review_regions(pcm((0,4),(8,9)),[cue(0,4)]) == []


def test_nonzero_noise_disables_pause_based_review():
    audio = pcm((0,4),(8,12))
    audio[audio==0] = np.nextafter(np.float32(0),np.float32(1))
    assert review_regions(audio,[cue(0,4)]) == []


def test_overlapping_cues_are_merged_and_tolerance_is_bounded():
    audio = pcm((0,4),(8,12),(20,25))
    assert review_regions(audio,[cue(0,4),cue(8,11),cue(9,12),cue(20,25)]) == []
    assert review_regions(audio,[cue(0,4),cue(8,8.2),cue(20,25)]) == [(8*RATE,12*RATE,'uncovered_sound')]
    assert review_regions(audio,[cue(0,4),cue(8,8.4),cue(20,25)]) == []


def test_stretch_requires_same_text_and_multiple_substantial_groups():
    audio = pcm((0,4),(8,12),(20,25))
    assert review_regions(audio,[cue(0,4),cue(8,25,'Different passage of five words')]) == []
    assert review_regions(audio,[cue(0,4),cue(8,25,' FIVE  WORDS in a sentence ')]) == [(8*RATE,25*RATE,'stretched_repeat')]
    assert review_regions(pcm((0,4),(8,25)),[cue(0,4),cue(8,25)]) == []


@pytest.mark.parametrize('bad',[None,[],[cue(0,31)],[cue(3,4),cue(0,2)],
    [cue(0,float('nan'))],[cue(False,3)],[cue(0,3,None)],[{'start':0,'end':3}]])
def test_invalid_cues_are_not_assessed(bad):
    assert review_regions(pcm((0,4),(8,12)),bad) == []


def test_unsupported_pcm_and_nonfinite():
    audio = pcm((0,4),(8,12))
    assert review_regions(audio.astype(np.float64),[cue(0,4)]) == []
    assert review_regions(audio.reshape(1,-1),[cue(0,4)]) == []
    audio[-1] = np.nan
    assert review_regions(audio,[cue(0,4)]) == []


def test_bounded_ordered_warning_and_tail_partial_frame():
    audio = pcm((0,3),(5,8),(10,13),(15,18),(20,23),(25,28))
    assert [a//RATE for a,_,_ in review_regions(audio,[cue(0,3)])] == [5,10,15]
    assert len(review_warning(audio,[cue(0,3)])) < 256
    audio = pcm((0,3),(8,12),duration=12)
    audio = np.append(audio,np.ones(1,np.float32))
    assert review_regions(audio,[cue(0,3)]) == [(8*RATE,len(audio),'uncovered_sound')]


def test_application_persists_advice_without_changing_text_or_native_options(monkeypatch,tmp_path):
    import app
    import library
    monkeypatch.setattr(library,'DB_FILE',tmp_path/'library.sqlite3')
    monkeypatch.setattr(app,'DATA_DIR',tmp_path/'jobs')
    monkeypatch.setattr(app,'jobs',{})
    monkeypatch.setattr(app,'batches',{})
    audio = pcm((0,4),(8,12),(20,25))
    segments = [cue(0,4),cue(20,25)]
    job = app._new_job('uploaded:owned.wav')
    media = job.workdir/'input.wav'; media.write_bytes(b'controlled PCM')
    calls = []
    def transcribe(value,**options):
        assert value is audio
        calls.append(options)
        return iter(SimpleNamespace(**s,no_speech_prob=0.1) for s in segments),SimpleNamespace(language='en')
    monkeypatch.setattr(app,'_decode_bounded_audio',lambda *a,**k:audio)
    monkeypatch.setattr(app,'_whisper_model',lambda *_:SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app,'_check_uploaded_duration',lambda *_:None)
    app._guarded_worker(job.id,app._process_upload,media,'en','small')
    assert calls == [dict(language='en',beam_size=5,vad_filter=False,no_speech_threshold=0.6,
                          condition_on_previous_text=False,word_timestamps=False)]
    assert job.status=='done' and not media.exists()
    saved=library.get(job.id)
    assert saved['segments']==segments
    warnings=saved['processing_metadata']['warnings']
    assert warnings==job.warnings and len(warnings)==1 and '00:00:08–00:00:12' in warnings[0]
    with zipfile.ZipFile(job.workdir/'transcript.zip') as z:
        assert z.read('transcript.txt')==('Five words in a sentence\n'*2).encode()
        assert json.loads(z.read('transcript.json'))['processing_metadata']==saved['processing_metadata']


def test_advisory_failure_preserves_success(monkeypatch,tmp_path):
    import app
    import asr_coverage_review
    audio=pcm((0,4),(8,12))
    segments=[cue(0,4)]
    monkeypatch.setattr(app,'_decode_bounded_audio',lambda *a,**k:audio)
    monkeypatch.setattr(app,'_whisper_model',lambda *_:SimpleNamespace(transcribe=lambda *a,**k:
        (iter(SimpleNamespace(**s,no_speech_prob=0.1) for s in segments),SimpleNamespace(language='en'))))
    def broken(*_): raise RuntimeError('diagnostic unavailable')
    monkeypatch.setattr(asr_coverage_review,'review_warning',broken)
    result=app._recognize(tmp_path/'owned.wav','en','small')
    assert result.segments==segments and not result.warnings
