from copy import deepcopy
import itertools
import pytest
import summary_index_reduction_screen as s


def test_exact_actual_notes_and_every_feasible_maximal_subset():
    case, chunks, notes, plan = s.reconstruct()
    assert len(chunks) == 11 and len(notes) == 11
    assert len(s.join_notes(notes, range(11)).encode()) == 4186
    assert plan['mandatory'] == [5, 9, 10] and plan['hidden'] == [5]
    assert len(plan['choices']) == 45
    assert len(plan['source'].encode()) <= 3200
    assert notes[5] not in plan['source']
    assert notes[9] in plan['source'] and notes[10] in plan['source']
    for key, ids in plan['choices'].items():
        selected, value = s.apply_selection(notes, plan, {'selection': key})
        assert selected == ids == sorted(ids)
        assert set(plan['mandatory']) <= set(ids)
        assert value == '\n\n'.join(notes[i] for i in ids)
        assert len(value.encode()) <= 3200
        for i in set(range(11)) - set(ids):
            assert len(s.join_notes(notes, set(ids) | {i}).encode()) > 3200
    # Independent exhaustive enumeration verifies the option list is complete.
    optional = sorted(set(range(11)) - set(plan['mandatory']))
    fit = []
    for mask in itertools.product((False, True), repeat=len(optional)):
        subset = {i for i, flag in zip(optional, mask) if flag}
        ids = subset | set(plan['mandatory'])
        if subset and len(s.join_notes(notes, ids).encode()) <= 3200:
            fit.append(subset)
    maximal = {','.join(map(str, sorted(x))) for x in fit if not any(x < y for y in fit)}
    assert set(plan['choices']) == maximal


@pytest.mark.parametrize('bad', [None, [], {}, {'selection': 1}, {'selection': '0,0'},
    {'selection': '5'}, {'selection': '0,1,2,3,4,6,7,8'}, {'selection': '0', 'extra': 1}])
def test_invalid_or_nonmaximal_reply_is_rejected(bad):
    _, _, notes, plan = s.reconstruct()
    with pytest.raises(ValueError):
        s.apply_selection(notes, plan, bad)


def test_invalid_capacity_and_scope_fail_closed():
    for notes, mandatory, hidden in [(['a'], [], []), (['a'] * 14, [0], []),
            (['α' * 1700, 'b'], [0], []), (['a', 'b'], [0], [1]),
            (['a', ''], [0], []), (['a' * 3199, 'b' * 10], [0], [])]:
        with pytest.raises(ValueError):
            s.selection_plan(notes, mandatory, hidden)


def test_real_source_not_mutated_and_transport_contract(monkeypatch, tmp_path):
    case, chunks, notes, plan = s.reconstruct()
    original = deepcopy(case)
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        if 'selection' in payload['response_schema']['properties']:
            return {'selection': next(iter(plan['choices']))}
        return {'summary': 'Συνθετική δοκιμή.', 'key_points': ['Συνθετικό σημείο.']}
    monkeypatch.setattr(s.e, '_ollama', respond)
    path = tmp_path / 'result.json'
    assert s.main(path) == 0
    import json
    report = json.loads(path.read_text())
    assert report['semantic_quality'] == 'unreviewed' and report['complete']
    assert len(calls) == 2 and calls[0]['num_predict'] == 384
    assert calls[1]['messages'][-1]['content'] == report['synthesis_input']
    assert report['omitted_ids'] and case == original
