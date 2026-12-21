from types import SimpleNamespace
import pytest
from probe_marian_negation_native import capture, SOURCE, FIRST

GOOD = FIRST + ' She did not change the recording.'


class Tokenizer:
    def encode(self, text, out_type=str):
        return text.split()

    def decode(self, tokens):
        return ' '.join(tokens)


class TranslationError(Exception):
    pass


def make_module(fail):
    def retry(engine, source_sp, target_sp, texts, continuation_prefix):
        assert texts == [SOURCE] and continuation_prefix == FIRST
        output = engine.translate_batch([source_sp.encode(SOURCE)], num_hypotheses=4)
        if fail:
            raise TranslationError('no bounded alternative')
        return [target_sp.decode(output[0].hypotheses[0][:-1])]
    return SimpleNamespace(_negative_context_omission=lambda *a: True,
        _translate_batch=retry, _extends_with_negation=lambda first, text: text.startswith(first) and 'not' in text,
        TranslationError=TranslationError, MAX_SOURCE_TOKENS=128, MAX_TARGET_TOKENS=1024, MAX_OUTPUT_BYTES=16384)


@pytest.mark.parametrize('fail', [False, True])
def test_probe_separates_actual_retry_from_experiment(fail):
    tok = Tokenizer()
    def infer(tokens, **options):
        assert tokens == [tok.encode(SOURCE)]
        if 'target_prefix' in options:
            assert options['target_prefix'] == [tok.encode(FIRST)]
            assert options['max_input_length'] == 0 and options['num_hypotheses'] == 4
        return [SimpleNamespace(hypotheses=[tok.encode(GOOD) + ['</s>'], tok.encode(GOOD)])]
    report = capture(make_module(fail), SimpleNamespace(translate_batch=infer), tok, tok)
    assert len(report['calls']) == 2
    assert report['production_retry_pass'] is not fail
    assert report['experimental_prefix_candidates'][0]['passes_lexical_guard']
    assert not report['experimental_prefix_candidates'][1]['passes_lexical_guard']
    assert report['semantic_quality'] == 'unreviewed'
