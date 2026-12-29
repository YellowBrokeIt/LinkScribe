"""A save between the initial recovery read and claim must not restart media."""
import pytest

import app
import batch_store
import library
from test_batch_saved_record_recovery import IDS, BID, recovery, raw_record


@pytest.mark.parametrize('state', ['queued', 'working'])
@pytest.mark.parametrize('kind', ['valid', 'mismatch', 'damaged'])
def test_late_saved_record(recovery, monkeypatch, state, kind):
    run, processed, save, items = recovery
    if state == 'working':
        batch_store.mark_item(IDS[0], 'working')
    original_claim = batch_store.claim_item
    saved = []

    def claim(identifier, **kwargs):
        if identifier == IDS[0]:
            save(identifier, items[0 if kind != 'mismatch' else 2]['source'])
            if kind == 'damaged':
                with library._transaction() as conn:
                    conn.execute("UPDATE transcripts SET segments='[]' WHERE id=?", (identifier,))
            saved.append(raw_record(identifier))
        return original_claim(identifier, **kwargs)

    monkeypatch.setattr(batch_store, 'claim_item', claim)
    run()
    stored = batch_store.get(BID)
    assert processed == [IDS[2]]
    assert stored['status'] == 'done'
    first = stored['jobs'][0]
    assert first['status'] == ('done' if kind == 'valid' else 'error')
    assert first['library_id'] == (IDS[0] if kind == 'valid' else '')
    if kind == 'mismatch':
        assert first['error'] == batch_store.SOURCE_MISMATCH_ERROR
    elif kind == 'damaged':
        assert 'library record was not changed' in first['error']
    assert raw_record(IDS[0]) == saved[0]
    assert [j['status'] for j in stored['jobs'][1:]] == ['done', 'done']
