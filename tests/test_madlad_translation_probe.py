"""Controlled adapter tests; fake native outputs are not model evidence."""
import hashlib
from types import SimpleNamespace

import pytest
import enhancements as app
import evaluate_translation_quality as qa
import probe_madlad_translation as probe


class Tokenizer:
    unk_token_id = 0
    eos_token_id = 2
    all_special_ids = [0, 1, 2]

    def encode(self, text, add_special_tokens=True):
        tag, _, body = text.partition(' ')
        ids = [{' <2en>': 10, ' <2el>': 11}[' ' + tag]]
        return ids + [ord(c) + 100 for c in body] + ([2] if add_special_tokens else [])

    def convert_ids_to_tokens(self, ids):
        return ['</s>' if i == 2 else str(i) for i in ids]

    def convert_tokens_to_ids(self, tokens):
        return [0 if x == '<unk>' else int(x) for x in tokens]

    def decode(self, ids, **kwargs):
        return ''.join(chr(i - 100) for i in ids)


class Engine:
    def __init__(self, output):
        self.output = output
        self.calls = []

    def translate_batch(self, tokens, **options):
        self.calls.append((tokens, options))
        return [SimpleNamespace(hypotheses=[self.output])]


def hypothesis(text):
    return [str(ord(c) + 100) for c in text] + ['</s>']


@pytest.mark.parametrize('target,tag', [('en', '10'), ('el', '11')])
def test_exact_prefixed_input_and_eos(target, tag):
    tok = Tokenizer()
    model = Engine(hypothesis('translated'))
    records = []
    assert probe.translate_one(model, tok, 'original', target, records, lambda: None) == 'translated'
    assert model.calls[0][0][0] == [tag] + [str(ord(c) + 100) for c in 'original'] + ['</s>']
    assert model.calls[0][1]['max_input_length'] == 0
    assert records[0]['response_tokens'] == [[hypothesis('translated')]]
    assert records[0]['decoded'] == 'translated'


def test_lossless_split_counts_real_tokens_and_separators():
    text = ('Sentence one. Sentence two.\n\n' * 28) + 'End.'
    pieces = list(probe.pieces(Tokenizer(), text, 'el'))
    assert len(pieces) > 1 and ''.join(pieces) == text
    assert all(len(probe.encoded(Tokenizer(), p.strip(), 'el')) <= probe.INPUT_LIMIT for p in pieces if p.strip())


@pytest.mark.parametrize('bad', [['202'], ['</s>'], ['<unk>', '</s>'], hypothesis('x' * 512)])
def test_reject_incomplete_unknown_or_saturated_native_result(bad):
    engine = Engine(bad)
    records = []
    with pytest.raises(app.EnhancementError):
        probe.translate_one(engine, Tokenizer(), 'original', 'el', records, lambda: None)
    assert records[0]['response_tokens'] == [[bad]] and records[0]['error']


@pytest.mark.parametrize('text', ['Literal <2en> tag', 'Literal </s> token'])
def test_reject_control_before_native_inference(text):
    engine = Engine(hypothesis('translated'))
    with pytest.raises(app.EnhancementError):
        probe.translate_one(engine, Tokenizer(), text, 'el', [], lambda: None)
    assert not engine.calls


def test_real_plain_pipeline_keeps_source_metadata_and_restores_patch():
    saved = app._translate_plain_fragment, qa.observe_requests, qa.runtime_identity
    source = [{'start': 0.0, 'end': 1.0, 'speaker': 'Speaker 1', 'text': '  Hello.  '}]
    expected = [{**source[0], 'text': '  Γεια.  '}]
    records = []
    engine = Engine(hypothesis('Γεια.'))
    with probe.experiment(engine, Tokenizer(), {'backend': 'test'}):
        assert qa.runtime_identity() == {'backend': 'test'}
        with qa.observe_requests(records, lambda: None):
            assert app.translate_segments(source, 'el', 'en') == expected
        assert source[0]['text'] == '  Hello.  ' and len(records) == 1
    assert saved == (app._translate_plain_fragment, qa.observe_requests, qa.runtime_identity)


def test_copy_rejected_by_real_pipeline_and_context_restored():
    old = app._translate_plain_fragment
    source = [{'start': 0, 'end': 1, 'text': 'This is English prose.'}]
    with pytest.raises(app.EnhancementError), probe.experiment(Engine(hypothesis(source[0]['text'])), Tokenizer(), {}):
        with qa.observe_requests([], lambda: None):
            app.translate_segments(source, 'el', 'en')
    assert app._translate_plain_fragment is old


def test_verify_public_lfs_and_git_blob_metadata(tmp_path):
    path = tmp_path / 'model.bin'
    data = b'public model sample'
    path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    blob = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
    assert probe.verify_file(path, {'size': len(data), 'lfs_sha256': sha})['sha256'] == sha
    assert probe.verify_file(path, {'size': len(data), 'git_blob': blob})['sha256'] == sha
    path.write_bytes(b'X' * len(data))
    with pytest.raises(ValueError, match='checksum mismatch'):
        probe.verify_file(path, {'size': len(data), 'lfs_sha256': sha})
    with pytest.raises(ValueError, match='blob mismatch'):
        probe.verify_file(path, {'size': len(data), 'git_blob': blob})
