import json
import wave

import numpy as np
import pytest
from qa_asr_noise_gaps import RATE, digest, partition, prepare


@pytest.mark.parametrize('level', [0, .0005, .001])
def test_pause_under_floor(level):
    audio = np.r_[np.full(5*RATE, .02), np.full(2*RATE, level), np.full(5*RATE, .01)]
    original = audio.copy()
    assert partition(audio) == [(0, 6*RATE), (6*RATE, 12*RATE)]
    np.testing.assert_array_equal(audio, original)


@pytest.mark.parametrize('length', [1, 319, 320, 31*RATE+9, 91*RATE+3])
def test_exact_coverage_for_continuous_audio(length):
    audio = np.full(length, .004, dtype=np.float32)
    spans = partition(audio)
    assert spans[0][0] == 0 and spans[-1][1] == length
    assert all(0 < b-a <= 30*RATE for a, b in spans)
    assert all(b == c for (_, b), (c, _) in zip(spans, spans[1:]))
    np.testing.assert_array_equal(np.concatenate([audio[a:b] for a,b in spans]), audio)


def test_cap_does_not_infer_pause_in_loud_signal():
    assert partition(np.full(12*RATE, .01)) == [(0, 12*RATE)]


@pytest.mark.parametrize('audio', [np.array([]), np.array([np.nan]), np.zeros((2,2))])
def test_invalid(audio):
    with pytest.raises(ValueError):
        partition(audio)


def test_derived_noise_preserves_reference_and_samples(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    pcm = np.array([0, 0, 12, -32, 32767, -32768] * 100, dtype='<i2')
    wav = source / 'en.wav'
    with wave.open(str(wav), 'wb') as writer:
        writer.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        writer.writeframes(pcm.tobytes())
    old = digest(wav.read_bytes())
    (source / 'inputs.json').write_text(json.dumps({'en': {'sha256': old, 'samples': len(pcm), 'reference': 'unchanged'}}))
    target = tmp_path / 'derived'
    prepare(source, target)
    prepare(source, tmp_path / 'repeat')
    spec = json.loads((target / 'inputs.json').read_text())['en']
    assert spec['parent_sha256'] == old == digest(wav.read_bytes())
    assert spec['reference'] == 'unchanged' and spec['samples'] == len(pcm)
    assert spec['sha256'] == digest((target / 'en.wav').read_bytes())
    assert (target / 'en.wav').read_bytes() == (tmp_path / 'repeat/en.wav').read_bytes()
    with wave.open(str(target / 'en.wav'), 'rb') as reader:
        mixed = np.frombuffer(reader.readframes(reader.getnframes()), dtype='<i2')
    assert np.max(np.abs(mixed.astype(np.int32)-pcm)) <= 16
    assert np.all(mixed[pcm == 0] != 0)
    assert spec['decoded_sha256'] == digest((mixed.astype(np.float32)/32768).tobytes())
