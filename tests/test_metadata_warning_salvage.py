"""One damaged saved warning must not erase valid warnings on detail/exports."""
import json

import pytest

import library
from test_metadata_read_damage import seed, raw_snapshot, NOTICE, WARN, SEGMENTS
import batch_store


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('invalid', ['x' * 4097, 'α' * 4097, '\ud800'],
                         ids=['oversized-ascii', 'oversized-greek', 'surrogate'])
def test_individual_invalid_warning_isolated(tmp_path, monkeypatch, encoding, invalid):
    seed(tmp_path, monkeypatch, encoding)
    kept = [WARN, 'Original English warning.']
    raw = json.dumps({'recognition': {'model': 'tiny'},
                      'warnings': [kept[0], invalid, kept[1]]})
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET processing_metadata=? WHERE id='a'", (raw,))
    before = raw_snapshot()
    record = library.get('a')
    assert record['processing_metadata'] == {'recognition': {'model': 'tiny'},
                                             'warnings': kept + [NOTICE]}
    assert record['segments'] == SEGMENTS
    assert record['translations'] and record['summary']
    with batch_store.archive_snapshot('batch') as (_, read):
        assert read('a') == record
        assert read('b')['processing_metadata']['warnings'] == [WARN]
    # The batch history and the detail/exports must retain the same valid warnings.
    batch = library.get_processing_warnings(['a', 'b'])
    assert batch['a'][:-1] == kept
    assert 'could not be fully read' in batch['a'][-1]
    assert batch['b'] == [WARN]
    assert raw_snapshot() == before
    json.dumps(record, ensure_ascii=False, allow_nan=False).encode('utf-8')
