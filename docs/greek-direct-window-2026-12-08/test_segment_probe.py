"""Local controls for the isolated request strategy (synthetic transport)."""
from copy import deepcopy
import pytest
from segment_probe import collect, PROMPT

GROUP = [dict(text='Αρχείο 96.', speaker='Speaker 2', start=0.5),
         dict(text='Διπλότυπα 24.', speaker='Speaker 1', start=45.5),
         dict(text='Φωτογραφίες 72.', speaker='Speaker 1', start=90.5)]


def schema():
    return {'properties': {'facts': {'minItems': 3, 'maxItems': 10}}}


def harness(replies):
    calls, checks = [], []
    def call(prompt, text, **kwargs):
        calls.append((prompt, text, kwargs))
        return {'facts': replies[len(calls)-1]}
    def admit(response, group, minimum=3, maximum=10):
        checks.append((group, minimum, maximum))
        facts = response['facts']
        if not minimum <= len(facts) <= maximum:
            raise ValueError('Invalid count.')
        return facts
    return call, admit, calls, checks


def test_exact_source_and_budgets():
    before = deepcopy(GROUP)
    replies = [['Αρχείο 96.', 'Η ομάδα.'], ['Διπλότυπα 24.', 'Ο έλεγχος.'],
               ['Φωτογραφίες 72.', 'Οι άδειες.']]
    call, admit, calls, checks = harness(replies)
    assert collect(GROUP, call, admit, schema, 3000) == sum(replies, [])
    assert GROUP == before
    assert [item[1] for item in calls] == [part['text'] for part in GROUP]
    assert all(item[0] == PROMPT for item in calls)
    assert sum(item[2]['num_predict'] for item in calls) == 1920
    assert all(item[2]['response_schema']['properties']['facts'] == {'minItems': 2, 'maxItems': 4} for item in calls)
    assert checks == [([part], 2, 4) for part in GROUP] + [(GROUP, 3, 10)]


@pytest.mark.parametrize('bad', ['Speaker 2: Γεγονός.', 'Ομιλητής 1: Γεγονός.', 'ΟΜΙΛΗΤΡΙΑ 3: Γεγονός.'])
def test_generated_label_rejected_before_next_call(bad):
    call, admit, calls, _ = harness([[bad, 'Γεγονός.']])
    with pytest.raises(ValueError, match='speaker identifier'):
        collect(GROUP, call, admit, schema, 3000)
    assert len(calls) == 1


@pytest.mark.parametrize('group, limit', [(GROUP[:2], 3000), (GROUP, 1), ([dict(text=' '), *GROUP[1:]], 3000)])
def test_invalid_source_before_inference(group, limit):
    call, admit, calls, _ = harness([])
    with pytest.raises(ValueError):
        collect(group, call, admit, schema, limit)
    assert not calls


def test_individual_and_aggregate_counts_still_enforced():
    call, admit, calls, _ = harness([['Μία.']])
    with pytest.raises(ValueError, match='Invalid count'):
        collect(GROUP, call, admit, schema, 3000)
    assert len(calls) == 1
    call, admit, calls, checks = harness([['Α.', 'Β.', 'Γ.', 'Δ.']] * 3)
    with pytest.raises(ValueError, match='Invalid count'):
        collect(GROUP, call, admit, schema, 3000)
    assert len(calls) == 3 and checks[-1] == (GROUP, 3, 10)
