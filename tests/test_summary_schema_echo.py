"""Reject schema echoes and visibly cut-off compact notes from retained model evidence."""
import pytest
import enhancements as e


@pytest.mark.parametrize('response', [
    {'notes': 'array of strings', 'chapter_title': 'string'},
    {'notes': 'Η ομάδα συμφώνησε.', 'chapter_title': ' STRING '},
    {'notes': 'ARRAY OF STRINGS', 'chapter_title': 'Συνάντηση'},
    {'summary': 'string', 'key_points': ['Η ομάδα συμφώνησε.']},
    {'summary': 'Η ομάδα συμφώνησε.', 'key_points': ['array of strings']},
])
def test_schema_echo_absent_from_source_is_rejected(monkeypatch, response):
    monkeypatch.setattr(e, '_ollama', lambda payload: response)
    with pytest.raises(e.EnhancementError, match='schema placeholder'):
        e._summary_call('Summarize', '[0.0s] Η ομάδα συζήτησε το φωτογραφικό αρχείο.')


def test_literal_source_terms_and_longer_factual_text_survive(monkeypatch):
    response = {'notes': 'An array of strings was decoded.', 'chapter_title': 'String'}
    monkeypatch.setattr(e, '_ollama', lambda payload: response)
    assert e._summary_call('Summarize', '[0.0s] String decoding was discussed.') == response


@pytest.mark.parametrize('suffix', ['κι', 'ο', 'τελική', 'αντικαταστ', 'ήκ'])
def test_compact_note_at_limit_without_sentence_end_is_rejected(suffix):
    note = 'α' * (220 - len(suffix) - 1) + ' ' + suffix
    with pytest.raises(e.EnhancementError, match='possibly truncated'):
        e._validate_compact_summary_response({'notes': note, 'chapter_title': 'Αρχείο'}, include_chapter=True)


@pytest.mark.parametrize('note', ['α' * 219 + '.', 'Αποφασίστηκε νέα συνάντηση', 'α' * 218 + '.»'])
def test_complete_or_below_limit_compact_note_preserved(note):
    e._validate_compact_summary_response({'notes': note, 'chapter_title': 'Αρχείο'}, include_chapter=True)


def test_greek_prompt_leaves_room_below_compact_cap(monkeypatch):
    calls = []
    def respond(payload):
        calls.append(payload)
        if 'notes' in payload['response_schema']['properties']:
            return {'notes': 'Η ομάδα συμφώνησε.', 'chapter_title': 'Αρχείο'}
        return {'summary': 'Η ομάδα συμφώνησε.', 'key_points': ['Η ομάδα συμφώνησε.']}
    monkeypatch.setattr(e, '_ollama', respond)
    e.summarize_segments([{'start': 0, 'text': 'Πηγή ' * 500}, {'start': 30, 'text': 'Πηγή ' * 500}], 'el')
    maps = [p for p in calls if 'notes' in p['response_schema']['properties']]
    assert maps and all('150 χαρακτήρες' in p['messages'][0]['content'] for p in maps)
    assert all('ονόματα τύπων JSON' in p['messages'][0]['content'] for p in maps)


def test_native_greek_intermediate_instructions_keep_source_and_speaker_contract(monkeypatch):
    calls = []
    def respond(payload):
        calls.append(payload)
        if 'notes' in payload['response_schema']['properties']:
            return {'notes': 'Η ομάδα συμφώνησε.', 'chapter_title': 'Αρχείο'}
        return {'summary': 'Η ομάδα συμφώνησε.', 'key_points': ['Η ομάδα συμφώνησε.']}
    monkeypatch.setattr(e, '_ollama', respond)
    source = [{'start': 0, 'text': 'Πηγή ' * 500, 'speaker': 'Ομιλητής 1'},
              {'start': 30, 'text': 'Πηγή ' * 500, 'speaker': 'Ομιλητής 2'}]
    e.summarize_segments(source, 'el-GR')
    maps = [p for p in calls if 'chapter_title' in p['response_schema']['properties']
            and 'notes' in p['response_schema']['properties']]
    assert maps
    for p in maps:
        system = p['messages'][0]['content']
        assert '22 λέξεις' in system and 'Σταμάτησε στο τέλος της πρότασης' in system
        assert 'όσα σχεδιάζονται και όσα εκκρεμούν' in system
        assert 'όροι αδειών' in system and 'απόδοση λόγου' in system
        assert 'Μην επαναλαμβάνεις οδηγίες' in system
        assert p['num_predict'] == 384
        assert len(p['messages'][1]['content'].encode('utf-8')) <= 3200
    assert [p['messages'][1]['content'] for p in maps] == [e._summary_excerpt(c) for c in e._summary_source_chunks(source, source_language="el")]
