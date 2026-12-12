"""Bounded request packing against the retained two-reader recognition output."""
import ast
import copy
import json
from pathlib import Path

import enhancements as ai
import pytest

# Read the literal native fixture without importing app/native dependencies.
_TREE = ast.parse(Path(__file__).with_name('test_combined_echo_worker_replay.py').read_text())
SOURCE = ast.literal_eval(next(node.value for node in _TREE.body if isinstance(node, ast.Assign)
                              and any(isinstance(t, ast.Name) and t.id == 'SOURCE' for t in node.targets)))


def entries(rows):
    return [(i, '', row['text'].strip(), '', False) for i, row in enumerate(rows)]


@pytest.mark.parametrize('enabled,counts', [('1', [9, 12]), ('0', [12, 9])])
def test_actual_native_source_packing_retains_each_entry(monkeypatch, enabled, counts):
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.setenv('LINKSCRIBE_EXPERIMENT_SPEAKER_BATCH_PACKING', enabled)
    calls = []
    # Synthetic replies test exact mapping and budgets, not translation quality.
    greek = ["Υπάρχει", "κανένας κίνδυνος οι σύγχρονοι σχολιαστές του Θιμαία να πέσουν στις παραλογίες",
             "των Νεοπλατωνικών.", "Ο Τζακ θα γινόταν ο ευτυχισμένος σύζυγος της Εύας", "και", "θα παρέμενε ανάμεσα",
             "στα", "βιαστικά καθήκοντα του", "ανυπόμονου κόσμου.", "Σήμερα,", "εμείς",
             "γνωρίζουμε καλά ότι ένας αρχαίος φιλόσοφος πρέπει να ερμηνεύεται", "από τον ίδιο και", "με...",
             "Κύριε Νέβερμπεντ", "άρχισε", "ο καπετάνιος, και παρατήρησα ότι μέχρι εκείνη τη στιγμή",
             "αυτός", "γενικά απευθυνόταν", "σε μένα ως", "πρόεδρο."]
    translated = dict(zip([row['text'] for row in SOURCE], greek))
    def respond(payload):
        wire = payload['messages'][1]['content'].split('JSON input: ', 1)[1]
        items = json.loads(wire)
        assert len(wire.encode('utf-8')) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
        assert len(items) <= ai.MAX_TRANSLATION_BATCH_ITEMS
        assert [item['id'] for item in items] == list(range(len(items)))
        assert payload['response_schema']['properties']['translations']['maxItems'] == len(items)
        calls.append([item['text'] for item in items])
        return {'translations': [translated[item['text']] for item in items]}
    monkeypatch.setattr(ai, '_ollama', respond)
    source = copy.deepcopy(SOURCE)
    result = ai.translate_segments(source, 'el', 'en')
    assert [len(call) for call in calls] == counts
    assert [text for call in calls for text in call] == [row['text'] for row in SOURCE]
    assert result == [{**row, 'text': text} for row, text in zip(SOURCE, greek)]
    assert source == SOURCE


def test_real_source_cut_is_last_complete_sentence():
    batch = entries(SOURCE)
    assert ai._speaker_fragment_batch_cut(batch[:12], batch[12], SOURCE, 'en', 'el') == 9


@pytest.mark.parametrize('defect', ['different-speaker', 'missing-label', 'long-gap', 'overlap',
                                    'invalid-time', 'nonwhole', 'paragraph', 'no-unknown', 'no-boundary'])
def test_do_not_carry_unqualified_fragment(defect):
    rows = copy.deepcopy(SOURCE)
    if defect == 'different-speaker': rows[12]['speaker'] = 'Speaker 2'
    elif defect == 'missing-label': rows[10].pop('speaker')
    elif defect == 'long-gap': rows[12]['start'] += 1
    elif defect == 'overlap': rows[12]['start'] -= 0.1
    elif defect == 'invalid-time': rows[12]['start'] = float('nan')
    elif defect == 'no-unknown': rows[10]['speaker'] = 'Speaker 1'
    elif defect == 'no-boundary':
        rows[8]['text'] = 'the eager world'
        rows[2]['text'] = 'of the Neoplatonists'
    batch = entries(rows)
    if defect == 'nonwhole': batch[11] = (11, '', 'not the complete original segment', '', False)
    if defect == 'paragraph': batch[11] = (*batch[11][:4], True)
    assert ai._speaker_fragment_batch_cut(batch[:12], batch[12], rows, 'en', 'el') == 12


@pytest.mark.parametrize('ending', ['Mr.', 'Dr.', 'A.', 'π.χ.'])
def test_abbreviation_is_not_a_completed_sentence(ending):
    rows = copy.deepcopy(SOURCE)
    rows[8]['text'] = ending
    batch = entries(rows)
    assert ai._speaker_fragment_batch_cut(batch[:12], batch[12], rows, 'en', 'el') == 12


def test_never_exceed_existing_byte_cap(monkeypatch):
    batch = entries(SOURCE)
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 50)
    assert ai._speaker_fragment_batch_cut(batch[:12], batch[12], SOURCE, 'en', 'el') == 12
