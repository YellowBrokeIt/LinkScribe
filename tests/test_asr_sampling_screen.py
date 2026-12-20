import pytest
from qa_asr_sampling_screen import SamplingProxy, comparison, fallback_counts, prefix_plan, word_errors


@pytest.mark.parametrize('reference,observed,errors', [
    ('a b c', 'a b c', (0, 0, 0, 0)), ('a b c', 'a c', (1, 0, 1, 0)),
    ('a b c', 'a x c', (1, 1, 0, 0)), ('a b', 'a b b', (1, 0, 0, 1)),
    ('a a a', 'a', (2, 0, 2, 0)), ('', 'a b', (2, 0, 0, 2)),
    ('a b', '', (2, 0, 2, 0)),
])
def test_word_errors(reference, observed, errors):
    result = word_errors(reference.split(), observed.split())
    assert tuple(result[key] for key in ('errors','substitutions','deletions','insertions')) == errors


def test_native_log_count():
    log = ('Processing segment at 00:00.000\nCompression ratio threshold is not met with temperature 0.0 (3 > 2.4)\n'
           'Compression ratio threshold is not met with temperature 0.2 (3 > 2.4)\n'
           'Processing segment at 00:30.000\nLog probability threshold is not met with temperature 0.0')
    assert fallback_counts(log) == {'windows_started': 2, 'compression_failures': 2,
        'compression_by_temperature': {'0.0': 1, '0.2': 1}, 'log_probability_failures': 1}


def test_exact_utterance_boundary():
    count, samples = prefix_plan(16000, 48000, 176000)
    assert count == 15 and samples == 2736000
    assert samples <= 180 * 16000 < samples + 176000


@pytest.mark.parametrize('rate,marker,filler', [(0, 2, 3), (16000, 0, 3), (16000, 2, 0), (1, 180, 2), (1, 5, 200)])
def test_invalid_prefix(rate, marker, filler):
    with pytest.raises(ValueError):
        prefix_plan(rate, marker, filler)


def test_proxy_only_changes_sampling_fanout():
    class Engine:
        def transcribe(self, audio, **kw):
            return audio, kw
    a, b = SamplingProxy(Engine(), None), SamplingProxy(Engine(), 1)
    kw = dict(beam_size=5, vad_filter=False, condition_on_previous_text=False)
    assert a.transcribe('audio', **kw) == ('audio', kw)
    assert b.transcribe('audio', **kw) == ('audio', {**kw, 'best_of': 1})
    assert a.calls == b.calls == [kw]
    with pytest.raises(ValueError):
        b.transcribe('audio', best_of=5)


def test_screen_does_not_accept_speed_at_cost_of_words():
    from copy import deepcopy
    a = dict(source_sha256='same', seed=173, production_calls=[{'beam_size': 5}],
             best_of_override=None, word_errors={'reference_words': 100, 'errors': 2, 'deletions': 1},
             elapsed_seconds=100, scope_pass=True, marker_ok=True, language='en', warnings=[],
             peak_rss_bytes=1024, fallbacks={'compression_failures': 5})
    b = deepcopy(a)
    b.update(best_of_override=1, elapsed_seconds=80)
    assert comparison(a, b)['screen_pass']
    for key, value in [('errors', 3), ('deletions', 2)]:
        worse = deepcopy(b)
        worse['word_errors'][key] = value
        assert not comparison(a, worse)['screen_pass']
    for key, value in [('marker_ok', False), ('scope_pass', False), ('elapsed_seconds', 90),
                       ('source_sha256', 'different'), ('peak_rss_bytes', 7 * 1024**3)]:
        assert not comparison(a, {**b, key: value})['screen_pass']
