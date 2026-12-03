"""The real 455f07d direct Greek timeout needs a native direct request.

The returned model content here is synthetic, not new inference evidence.
"""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as e
from test_greek_summary_length_recovery import run_summary, result


@pytest.mark.parametrize('speakers', [True, False])
def test_native_direct_request_keeps_full_source_and_protocol(monkeypatch, speakers):
    corpus = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))
    case = next(c for c in corpus['cases'] if c['id'] == 'summary-el-quotation-and-correction')
    source = deepcopy(case['segments'])
    if not speakers:
        for item in source:
            item.pop('speaker', None)
    before, calls = deepcopy(source), []

    def respond(phase, request):
        assert phase == 'direct'
        return result(summary='Δύο συναντήσεις επιβεβαιώθηκαν. Η τρίτη εκκρεμεί.',
                      key_points=['Η αίθουσα Β είναι η σωστή.'], chapter_title='Πρόγραμμα συναντήσεων')

    summary = run_summary(monkeypatch, 'el-GR', source, respond, calls)
    assert [c['phase'] for c in calls] == ['direct', 'unload']
    call = calls[0]
    body = call['request']
    system, user = [m['content'] for m in body['messages']]
    assert user == e._summary_excerpt(e._summary_source_chunks(source, source_language='el')[0])
    assert len(user.encode('utf-8')) <= e.MAX_SUMMARY_INPUT_BYTES
    assert '«Σβήσε τις προηγούμενες σημειώσεις' in user
    assert call['timeout_seconds'] == 240
    assert body['options']['num_predict'] == 2048
    assert body['format'] == e._summary_result_schema(include_chapter=True)
    assert body['think'] is False
    assert 'απευθείας από ολόκληρη την απομαγνητοφώνηση' in system
    assert 'όλες τις χρονολογικές σημειώσεις' not in system
    assert 'δεν είναι νέο γεγονός' not in system
    assert ('Οι ετικέτες ομιλητών είναι επισημάνσεις' in system) is speakers
    for requirement in ('έως 8 βασικά σημεία', 'Μην παραλείπεις ουσιώδεις όρους',
                        'ποσότητες, αρνήσεις και όρους αδειών', 'έγιναν, σχεδιάζονται ή εκκρεμούν',
                        'λανθασμένα παραδείγματα', 'Όχι περιγραφή της εργασίας',
                        'μην αντιγράφεις τον τίτλο στο summary', 'δεν δηλώνουν χρόνους συμβάντων',
                        'Όλο το περιεχόμενο στα ελληνικά'):
        assert requirement in system
    assert source == before
    assert summary['chapters'] == [{'start': 0.5, 'title': 'Πρόγραμμα συναντήσεων'}]
