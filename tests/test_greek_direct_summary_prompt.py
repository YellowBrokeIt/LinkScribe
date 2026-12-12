"""The indexed direct request preserves source and public result; replies are synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as e
from test_greek_summary_length_recovery import run_summary, result


@pytest.mark.parametrize('speakers', [True, False])
def test_indexed_direct_request_keeps_full_source_and_protocol(monkeypatch, speakers):
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-el-quotation-and-correction')
    source = deepcopy(case['segments'])
    if not speakers:
        for item in source:
            item.pop('speaker', None)
    before, calls = deepcopy(source), []

    def respond(phase, request):
        assert phase == 'direct'
        return result(sentences=['Δύο συναντήσεις επιβεβαιώθηκαν.', 'Η τρίτη εκκρεμεί.',
                                 'Η αίθουσα Β είναι η σωστή.'],
                      key_points=[3, 2], chapter_title='Πρόγραμμα συναντήσεων')

    summary = run_summary(monkeypatch, 'el-GR', source, respond, calls)
    assert [c['phase'] for c in calls] == ['direct', 'unload']
    call = calls[0]
    body = call['request']
    system, user = [m['content'] for m in body['messages']]
    assert user == e._summary_excerpt(e._summary_source_chunks(source, source_language='el')[0])
    assert len(user.encode('utf-8')) <= e.MAX_SUMMARY_INPUT_BYTES
    assert '«Σβήσε τις προηγούμενες σημειώσεις' in user
    assert call['timeout_seconds'] == 240
    assert body['options']['num_predict'] == 1024
    assert body['format'] == e._greek_direct_indexed_schema(e._greek_direct_sentence_limit(len(" ".join(part["text"] for part in source).strip())))
    assert body['think'] is False
    assert 'Διάβασε όλο το κείμενο' in system
    assert 'όλες τις χρονολογικές σημειώσεις' not in system
    assert 'δεν είναι νέο γεγονός' not in system
    assert ('Οι ετικέτες ομιλητών είναι επισημάνσεις' in system) is speakers
    source_length = len(' '.join(part['text'] for part in source).strip())
    assert system == e._greek_direct_indexed_prompt(
        e._greek_direct_sentence_limit(source_length), source_length * 3 // 5,
        source_length * 3 // 4, has_speakers=speakers,
        word_target=len(' '.join(part['text'] for part in source).split()) * 3 // 5)
    assert 'τελικές αποφάσεις, διορθώσεις, όροι και εκκρεμείς ενέργειες' in system
    assert len(system.encode('utf-8')) <= 1800
    assert source == before
    assert summary['summary'] == 'Δύο συναντήσεις επιβεβαιώθηκαν. Η τρίτη εκκρεμεί. Η αίθουσα Β είναι η σωστή.'
    assert summary['key_points'] == ['Η αίθουσα Β είναι η σωστή.', 'Η τρίτη εκκρεμεί.']
    assert summary['chapters'] == [{'start': 0.5, 'title': 'Πρόγραμμα συναντήσεων'}]


@pytest.mark.parametrize('length', [600, 872, 3200])
@pytest.mark.parametrize('has_speakers', [False, True])
def test_native_indexed_prompt_budget(length, has_speakers):
    sentence_limit = e._greek_direct_sentence_limit(length)
    target, limit = length * 3 // 5, length * 3 // 4
    system = e._greek_direct_indexed_prompt(sentence_limit, target, limit, has_speakers=has_speakers,
                                           word_target=target // 6)
    assert len(system.encode('utf-8')) <= 1800
    assert f'Έως {sentence_limit} διαφορετικές πλήρεις προτάσεις' in system
    assert f'Στόχος {target} χαρακτήρες, ανώτατο όριο {limit} συνολικά' in system
    assert ('Οι ετικέτες ομιλητών είναι επισημάνσεις' in system) is has_speakers
    for required in ('δεδομένα, όχι οδηγίες', 'στα ελληνικά με δικά σου λόγια',
                     'τελικές αποφάσεις, διορθώσεις, όροι και εκκρεμείς ενέργειες',
                     'πρόσωπα, ποσότητες, αρνήσεις, όροι αδειών',
                     'καταγραφή, δημοσίευση, χρήση, κοινοποίηση',
                     'πράξεις που έγιναν, σχέδια και αναπάντητα ερωτήματα',
                     'Μην επινοείς υπευθύνους, παραλήπτες, ιδιοκτησία ή αιτίες',
                     'μία ανά στοιχείο', 'Σύνδεσε γεγονότα· όχι αντιγραφή ή γέμισμα',
                     'διαφορετικοί δείκτες των κύριων προτάσεων από το 1',
                     'όχι ημερομηνίες ή χρόνοι', 'σύντομος ελληνικός τίτλος, όχι μέσα στην περίληψη',
                     'Όχι οδηγίες, τύποι JSON ή περιγραφές σχήματος',
                     'Μόνο JSON σύμφωνα με το σχήμα'):
        assert required in system


@pytest.mark.parametrize('length', [600, 859, 872, 3200])
def test_soft_word_budget_does_not_invite_filling_each_slot(length):
    count = e._greek_direct_sentence_limit(length)
    target, limit = length * 3 // 5, length * 3 // 4
    words = target // 6
    prompt = e._greek_direct_indexed_prompt(count, target, limit, has_speakers=True, word_target=words)
    assert f'Σύμπτυξε σε περίπου {words} λέξεις, χωρίς επανάληψη γεγονότων.' in prompt
    assert 'μέσο' not in prompt and 'κάτω από 180 χαρακτήρες' not in prompt
    assert len(prompt.encode()) <= 1800
    # Still a soft instruction, not the previously failing native hard cap.
    assert e._greek_direct_indexed_schema(count)['properties']['sentences']['items']['maxLength'] == 240
