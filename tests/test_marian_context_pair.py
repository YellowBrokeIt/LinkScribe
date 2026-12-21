"""Bounded Greek context-pair trial: no source/reference insertion or actor rewrite."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import marian_translation as mt


class Characters:
    def encode(self, text, out_type=str):
        return list(text)

    def decode(self, tokens):
        return ''.join(tokens)


def inputs(monkeypatch, text, language='el', *, limit=128):
    seen = []
    tokenizer = Characters()
    monkeypatch.setattr(mt, 'MAX_SOURCE_TOKENS', limit)

    def infer(tokens, **options):
        seen.extend(''.join(value) for value in tokens)
        assert all(0 < len(value) <= limit for value in tokens)
        assert options['max_input_length'] == 0
        return [SimpleNamespace(hypotheses=[['translated', '</s>']]) for _ in tokens]

    engine = SimpleNamespace(translate_batch=infer)
    monkeypatch.setattr(mt, '_load_model', lambda *args: (engine, tokenizer, tokenizer))
    source = [{'start': 0.75, 'end': 15.25, 'speaker': 'Speaker 6', 'text': text}]
    before = deepcopy(source)
    output = mt.translate_segments(source, language, 'en' if language == 'el' else 'el')
    assert source == before
    assert {k: v for k, v in output[0].items() if k != 'text'} == {k: v for k, v in source[0].items() if k != 'text'}
    return seen, output[0]['text']


@pytest.mark.parametrize('case_id', ['v2-holdout-el-en-pottery-transcript', 'v2-long-el-en-model-railway'])
def test_actual_exposed_actor_conflict_is_sent_with_context(monkeypatch, case_id):
    corpus = json.loads((Path(__file__).parent / 'fixtures/translation_quality_validation_v2.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == case_id)
    text = case['segments'][0]['text']
    # The character tokenizer is deliberately more restrictive than normal
    # subword tokenization. Set a synthetic limit sufficient for these pairs.
    seen, _ = inputs(monkeypatch, text, limit=256)
    if 'pottery' in case_id:
        pair = 'Η Νεφέλη διόρθωσε μια λέξη στο κείμενο απομαγνητοφώνησης του μαθήματος κεραμικής. Δεν άλλαξε την ηχογράφηση.'
    else:
        pair = 'Στο τέλος, ο Χρήστος επέτρεψε να αναρτηθεί μια φωτογραφία της μακέτας στο ενημερωτικό δελτίο. Δεν επέτρεψε να δημοσιευτεί το προσωπικό του τηλέφωνο που φαινόταν σε ένα πρόχειρο χαρτί δίπλα της.'
    assert pair in seen


@pytest.mark.parametrize('text,language,limit', [
    ('Η Μαρία μίλησε.\n\nΔεν απάντησε.', 'el', 128),
    ('Η Μαρία μίλησε.\nΔεν απάντησε.', 'el', 128),
    ('Η Μαρία μίλησε. Δεν απάντησε.', 'en', 128),
    ('Η Μαρία μίλησε. Δεν απάντησε.', 'el', 20),
    ('Οι επισκέπτες έφυγαν. Δεν επέστρεψαν.', 'el', 128),
    ('Η Μαρία μίλησε. Ο Πέτρος δεν απάντησε.', 'el', 128),
    ('Η Μαρία είπε «Η Άννα μίλησε. Δεν απάντησε.»', 'el', 128),
    ('Η Μαρία μίλησε. «Δεν απάντησε.»', 'el', 128),
    ('Η Μαρία μίλησε; Δεν απάντησε.', 'el', 128),
    ('Η Μαρία μίλησε. Δεν πρέπει να απαντήσει.', 'el', 128),
])
def test_unrelated_or_ambiguous_boundaries_stay_separate(monkeypatch, text, language, limit):
    seen, _ = inputs(monkeypatch, text, language, limit=limit)
    assert all(not ('μίλησε.' in part and 'Δεν' in part) for part in seen)
    if 'επισκέπτες' in text:
        assert len(seen) == 2


def test_exact_whitespace_and_quotes_survive_grouping(monkeypatch):
    text = '  Η Μαρία μίλησε.   Δεν απάντησε.\n\n«Η Άννα μίλησε. Δεν απάντησε.»  '
    pieces = list(mt._context_text_units(text, 'el', Characters()))
    assert ''.join(unit for _, unit in pieces) == text
    assert [unit for translate, unit in pieces if not translate] == ['«', '»']
    assert any('μίλησε.   Δεν απάντησε.' in unit for translate, unit in pieces if translate)
    assert not any('Άννα' in unit and 'Δεν απάντησε' in unit for translate, unit in pieces if translate)
