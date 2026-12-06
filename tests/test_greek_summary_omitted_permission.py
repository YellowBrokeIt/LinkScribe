"""Source-grounded recovery of omitted consent contrast, not new model inference."""
from copy import deepcopy
import hashlib
import json

import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_permission_recompression import CONTRAST
from test_greek_summary_quote_truncation import OBSERVED_NOTE

# Actual ee3e77a QA 47660603284, artifact 15994070148,
# summary-evaluation.json SHA256 2b4aef7bc99de664eb3980a51c926069ff2555ff55f3c7f57d5c237aadc3434a.
# Full request hashes normalize only the model identifier to unit-model.
MAPS = [
    ('a940780a5e7eed3e2ce959e22e1fc7d060c61d4a7d7d6eb8b23da805817b97e0', None, None),
    ('af60dc10ccb41886c53cd6c8645ef5f118faf074dededbcea52e7060fe1c22cb', 9, 'Προσδιορισμός ψηφιακού φωτογραφικού αρχείου αθλητικού συλλόγ'),
    ('971606f79837ac85db65424c38d82f7d3b00ba9b75e18257c0117e738b6947c1', 0, 'Απαιτήσεις άδειας χρήσης'),
    ('97e26cae0fb82335e14fb5296f5fbaf9050a3c24e2e71e41d341059850585d4b', 9, 'Ασφαλής χρονολογία στις εικόνες'),
    ('5b361087bfa3c764939752b2048cb25ab646cc733dd9d1d3841016164d3d26b5', 10, 'Προσφορά και όρια εκτυπώσεων'),
    ('1b41fcf4874523ba66cbcac68558694f263d2fa9ac3631a370e07b8e8c29a354', 0, 'Περιγραφή λεζάντας με βάση την εικόνα'),
    ('000a38cc9c1d90b05ac6c67445aa1ba322cc05fbad0f93e07eb9cdb5219eb16a', None, 'Επαναφορά κριτικής στο παράδειγμα'),
    ('549198458b1a78cecda99fba4a025467c917e19a86c09a65c579d6baec715afb', 8, 'Προσαρμογή εμφάνισης υλικού για καλύτερη πρόσβαση'),
    ('ca0ebccb9b6b0cfe168bd838c55486bfd83912794030e4d8df4b01b8f2a40a24', 9, 'Επιβεβαίωση διαθεσιμότητας εθελοντών'),
    ('cd171adcdb59d26bf411092cb8f3e52c806c27b598eff3c0651583e95af93f86', 0, 'Εκκρεμείς αποφάσεις και ανακοίνωση'),
    ('2c29240115b1e384655c222870fd90072e0c44b66042c8482ce8ff3da300ecec', 5, 'Επιβεβαίωση αίθουσας ανάγνωσης'),
    ('e692a47ee1e1974330e5a18bde484f998b26484354d45bd55d4a2d87a7cd6a35', 0, 'Επιλογή εικόνων για δημόσια χρήση'),
]
REDUCERS = [
    ('2c5c4ca7a435c54e25be3afa4880d9a2fb5725631a5cd4b1195ee12b8f684bba',
     ['Κλειώ άνοιξε συνάντηση για ψηφιακό φωτογραφικό αρχείο αθλητικού συλλόγου.',
      'Ομάδα παραλάβει 96 αρχεία από παλιές συλλογές και θέλει δημόσια παρουσίαση.']),
    ('585b8c0564eb3f601207e52f2b00a1f63ddd77498843c70854b682e3ed4b920d',
     ['Ομάδα ζητάει ανάγνωση υλικού χωρίς πλησιάζει υπερβολικά οθόνης.',
      'Συζήτηση μεγαλύτερων γραμμάτων και εντύπων για χρήση στην υποδοχή.']),
    ('debbd4972a0b2bbbe3df545bb999473a8cd05ae14c13a8bb36e793dbc3273a13',
     ['Τελική δημόσια επιλογή: 54 εικόνες.', 'Ιδιωτικό αρχείο: 72 διαφορετικές φωτογραφίες.']),
]


def digest(request):
    return hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode()).hexdigest()


def options():
    case = exposed_case()
    group = e._summary_source_chunks(case['segments'], source_language='el')[8]
    return group, e._compact_map_choices(group, case['segments'])


@pytest.mark.parametrize('index,expected', [(0, [0, 10]), (5, [10]), (6, [10]),
                                            (10, [10]), (8, [10, 8])])
def test_exact_contrast_and_selected_evidence_remain_in_source_order(index, expected):
    group, choices = options()
    actual = e._compact_bound_source_selections(choices[index], choices, group)
    assert [entry[0] for entry in actual] == [e._compact_selected_note_text(choices[i]) for i in expected]
    assert all(original.count(excerpt) == 1 and note.endswith(excerpt)
               for note, excerpt, original in actual)


def test_ambiguous_contrasts_and_invalid_choice_do_not_add_evidence():
    group, choices = options()
    extra = {**group[1], 'start': 780.0,
             'text': CONTRAST.replace('72', '80').replace('54', '60').replace('12', '14')}
    alternative = e._summary_prefix(extra) + extra['text']
    actual = e._compact_bound_source_selections(choices[0], (*choices, alternative), [*group, extra])
    assert [entry[0] for entry in actual] == [e._compact_selected_note_text(choices[0])]
    assert not e._compact_bound_source_selections('invented', choices, group)
    # The same exact selection with identical metadata at two source positions
    # cannot be unambiguously bound; it must not introduce another excerpt.
    assert not e._compact_bound_source_selections(choices[0], choices, [*group, group[0]])


@pytest.mark.parametrize('original', ['«παράδειγμα» ' + CONTRAST, CONTRAST + ' ' + CONTRAST])
def test_quoted_or_repeated_original_contrast_is_not_promoted(original):
    group, choices = options()
    altered = [group[0], {**group[1], 'text': original}]
    actual = e._compact_bound_source_selections(choices[0], choices, altered)
    assert [entry[0] for entry in actual] == [e._compact_selected_note_text(choices[0])]


def test_actual_omitted_permission_contrast_survives_bounded_pipeline(monkeypatch):
    case = exposed_case()
    segments, events, reductions, selected = case['segments'], [], [], []
    original = deepcopy(segments)
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')

    def respond(phase, request):
        user = request['messages'][-1]['content']
        assert len(user.encode()) <= 3200
        if phase == 'map':
            index = len([event for event in events if event['phase'] == 'map'])
            expected, choice, title = MAPS[index]
            assert digest(request) == expected and request['options']['num_predict'] == 384
            if title is None:
                return length_failure()  # same observed length-stop condition
            note = OBSERVED_NOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            if index == 9:
                assert note.startswith('[720.5s]') and CONTRAST not in note
            selected.append(note)
            return result(notes=note, chapter_title=title)
        if phase == 'reduce':
            i = len(reductions)
            reductions.append(user)
            assert CONTRAST not in user and request['options']['num_predict'] == 384
            if i < len(REDUCERS):
                expected, facts = REDUCERS[i]
                assert digest(request) == expected
                return result(notes=facts)
            # Controlled counterfactual replies only for new bounded requests.
            if i == 3:
                assert user == ' '.join(REDUCERS[0][1])
                return result(notes=['Παραλήφθηκαν 96 αρχεία, σχεδιαζόταν παρουσίαση.'])
            assert i == 4 and user == e._compact_selected_note_text(selected[4])
            return result(notes=['Λεζάντες με στοιχεία από την εικόνα.'])
        assert phase == 'synthesis'
        assert user.count('[speaker="Speaker 1"] ' + CONTRAST) == 1
        assert len(user.encode()) == 3186
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert segments == original and len(reductions) == 5
    assert [c['start'] for c in answer['chapters']] == [g[0]['start'] for g in chunks]
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('', CONTRAST.replace('άρνηση', 'έγκριση'), CONTRAST.replace('12', '6')):
        bad = deepcopy(effective)
        final = bad[-1]['request']['messages'][-1]
        final['content'] = final['content'].replace(CONTRAST, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)
