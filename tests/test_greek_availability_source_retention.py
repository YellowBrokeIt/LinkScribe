"""Development replay of the exact 2026-12-11 map requests, not fresh inference."""
from copy import deepcopy
import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import run_summary, result, length_failure, evaluator
from test_greek_summary_omitted_permission import MAPS, digest
from test_greek_summary_quote_truncation import OBSERVED_NOTE

CONTRAST = ('Δύο εθελοντές είχαν επιβεβαιώσει ότι μπορούσαν να βοηθήσουν στην υποδοχή. '
            'Άλλοι τρεις είχαν εκφράσει ενδιαφέρον αλλά δεν είχαν απαντήσει για συγκεκριμένη ώρα.')
BOUND = '[speaker="Speaker 1"] ' + CONTRAST

@pytest.mark.parametrize('bad', [CONTRAST[:-1], CONTRAST.split('. ')[0] + '.',
    CONTRAST.replace('δεν είχαν απαντήσει', 'είχαν απαντήσει'),
    CONTRAST.replace('μπορούσαν', 'δεν μπορούσαν'),
    CONTRAST.replace('τρεις', 'πολλοί'), CONTRAST.replace('Δύο', 'Κάποιοι')])
def test_incomplete_or_unqualified_source_is_not_protected(bad):
    assert not e._availability_count_source_note(bad, bad)
    assert not evaluator.expected_availability_count_contrast(bad)


def test_unique_unquoted_source_and_explicit_digits():
    assert e._availability_count_source_note(CONTRAST, CONTRAST)
    assert not e._availability_count_source_note(CONTRAST, CONTRAST + ' ' + CONTRAST)
    assert not e._availability_count_source_note(CONTRAST, '«παράδειγμα» ' + CONTRAST)
    other = CONTRAST.replace('Δύο εθελοντές', '4 μέλη').replace('Άλλοι τρεις', 'Άλλα 4')
    assert e._availability_count_source_note(other, other)
    assert evaluator.expected_availability_count_contrast(other)


def test_actual_selected_availability_survives_reduction(monkeypatch):
    # Artifact 16564495784, actual map event 12 selected both headcounts.
    # Event 19 dropped them in the reducer; event 30 timed out without them.
    # These 12 map request hashes are identical to the earlier MAPS capture;
    # actual titles differ at three positions. Later replies below are synthetic.
    segments = exposed_case()['segments']
    before = deepcopy(segments)
    events, maps, reductions = [], [], []
    titles = {2: 'Προσωπικές άδειες και στοιχεία επικοινωνίας',
              6: 'Επαναλαμβανόμενη ανάλυση λεζάντες',
              7: 'Προσαρμογή εμφάνισης για καλύτερη πρόσβαση'}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    def respond(phase, request):
        user = request['messages'][-1]['content']
        assert len(user.encode()) <= e.MAX_SUMMARY_INPUT_BYTES
        if phase == 'map':
            i = len(maps)
            expected, choice, title = MAPS[i]
            assert digest(request) == expected
            maps.append(user)
            if title is None:
                return length_failure()
            note = OBSERVED_NOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            if i == 8:
                assert e._compact_selected_note_text(note) == BOUND
            return result(notes=note, chapter_title=titles.get(i, title))
        if phase == 'reduce':
            assert BOUND not in user, 'Selected confirmed/pending headcounts entered lossy reducer'
            reductions.append(user)
            return result(notes=['Σύντομη δοκιμή.'])
        assert phase == 'synthesis'
        assert user.count(BOUND) == 1
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])
    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    assert len(maps) == 12 and reductions and segments == before
    assert [c['start'] for c in answer['chapters']] == [g[0]['start'] for g in e._summary_source_chunks(segments, source_language='el')]
    assert events[-1]['phase'] == 'unload'
    case = exposed_case()
    chunks = e._summary_source_chunks(segments, source_language='el')
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('', BOUND.replace('τρεις', 'πέντε'), BOUND.replace('Speaker 1', 'Speaker 2')):
        tampered = deepcopy(effective)
        last = tampered[-1]['request']['messages'][-1]
        last['content'] = last['content'].replace(BOUND, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, tampered)
