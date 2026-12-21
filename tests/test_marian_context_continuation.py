"""Source-bound contextual translation controls, without native quality claims."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import marian_translation as mt


class Characters:
    def encode(self, text, out_type=str):
        return list(text)

    def decode(self, tokens):
        return ''.join(tokens)


def observed_inputs(monkeypatch, text, language='el', limit=256):
    seen = []
    tokenizer = Characters()
    monkeypatch.setattr(mt, 'MAX_SOURCE_TOKENS', limit)

    def infer(tokens, **options):
        seen.extend(''.join(value) for value in tokens)
        assert all(0 < len(value) <= limit for value in tokens)
        assert options['max_input_length'] == 0
        # Preserve a negative marker in this synthetic transport-only reply.
        return [SimpleNamespace(hypotheses=[[('not translated' if 'Δεν' in ''.join(value) else 'translated'), '</s>']])
                for value in tokens]

    engine = SimpleNamespace(translate_batch=infer)
    monkeypatch.setattr(mt, '_load_model', lambda *args: (engine, tokenizer, tokenizer))
    source = [{'start': 0.75, 'end': 15.25, 'speaker': 'Speaker 6', 'text': text}]
    before = deepcopy(source)
    result = mt.translate_segments(source, language, 'en' if language == 'el' else 'el')
    assert source == before
    assert {k: v for k, v in result[0].items() if k != 'text'} == {k: v for k, v in source[0].items() if k != 'text'}
    return seen


@pytest.mark.parametrize('text', [
    'Η Νεφέλη διόρθωσε μια λέξη στο κείμενο απομαγνητοφώνησης του μαθήματος κεραμικής. Δεν άλλαξε την ηχογράφηση.',
    'Στο τέλος, ο Χρήστος επέτρεψε να αναρτηθεί μια φωτογραφία της μακέτας στο ενημερωτικό δελτίο. Δεν επέτρεψε να δημοσιευτεί το προσωπικό του τηλέφωνο που φαινόταν σε ένα πρόχειρο χαρτί δίπλα της.',
    'Η Ηλέκτρα έλεγξε την απομαγνητοφώνηση και εντόπισε ένα λάθος στο όνομα ενός φυτού. Διόρθωσε τη λέξη στο γραπτό κείμενο, χωρίς να ισχυριστεί ότι η ηχογράφηση είχε ήδη αντικατασταθεί.',
    'Η ομάδα ήθελε να διατηρήσει ολόκληρη τη φράση στο εκπαιδευτικό κείμενο, μαζί με την κριτική της. Δεν ήθελε να κρυφτεί πραγματικά η πινακίδα ή να χαθεί η εξήγηση από τη μετάφραση.',
    'Η Μαρία μίλησε. Έγραψε ένα μήνυμα.',
    'Ο οδηγός σταμάτησε. Έκλεισε την πόρτα.',
])
def test_source_context_is_present_in_native_request(monkeypatch, text):
    assert observed_inputs(monkeypatch, text) == [text]


@pytest.mark.parametrize('text,language,limit', [
    ('Η Μαρία μίλησε.\n\nΔιόρθωσε τη λέξη.', 'el', 256),
    ('Η Μαρία μίλησε.\nΔεν απάντησε.', 'el', 256),
    ('Η Μαρία μίλησε. Δεν απάντησε.', 'en', 256),
    ('Η Μαρία μίλησε. Δεν απάντησε.', 'el', 20),
    ('Οι επισκέπτες έφυγαν. Δεν επέστρεψαν.', 'el', 256),
    ('Η Μαρία μίλησε. Ο Πέτρος δεν απάντησε.', 'el', 256),
    ('Η Μαρία μίλησε. Το παιδί απάντησε.', 'el', 256),
    ('Η Μαρία είπε «Η Άννα μίλησε. Δεν απάντησε.»', 'el', 256),
    ('Η Μαρία είπε «Η Άννα μίλησε. Διόρθωσε τη λέξη.', 'el', 256),
    ('Η Μαρία μίλησε. «Δεν απάντησε.»', 'el', 256),
    ('Η Μαρία μίλησε; Δεν απάντησε.', 'el', 256),
    ('Η Μαρία μίλησε. Δεν πρέπει να απαντήσει.', 'el', 256),
    ('Η Μαρία μίλησε. Δεν υπάρχει πρόβλημα.', 'el', 256),
    ('Η Μαρία μίλησε. Αυτό δεν συνέβη.', 'el', 256),
])
def test_ambiguous_or_separated_context_is_not_joined(monkeypatch, text, language, limit):
    seen = observed_inputs(monkeypatch, text, language, limit)
    assert len(seen) >= 2
    assert all(not ('μίλησε.' in part and ('Δεν' in part or 'Διόρθωσε' in part)) for part in seen)


def test_exact_source_characters_and_quotes_preserved():
    text = '  Η Μαρία μίλησε.   Έγραψε κάτι.\n\n«Η Άννα μίλησε. Δεν απάντησε.»  '
    units = list(mt._context_text_units(text, 'el', Characters()))
    assert ''.join(unit for _, unit in units) == text
    assert [unit for translated, unit in units if not translated] == ['«', '»']


def test_three_sentences_do_not_form_unbounded_context():
    text = 'Η Μαρία μίλησε. Έγραψε κάτι. Δεν απάντησε.'
    units = list(mt._context_text_units(text, 'el', Characters()))
    assert units == [(True, 'Η Μαρία μίλησε. Έγραψε κάτι. '), (True, 'Δεν απάντησε.')]
