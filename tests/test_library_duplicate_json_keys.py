"""Ambiguous stored JSON must never be treated as trustworthy provenance."""
import json

import pytest
import library
from test_metadata_edit_damage import seed, snapshot, SEGMENTS, CHANGED
from test_highlight_read_damage import put, valid_highlights, raw_snapshot, RECOVERY


@pytest.mark.parametrize('raw', [
    '{"warnings":["first"],"warnings":["second"]}',
    '{"recognition":{"model":"small","model":"tiny"},"warnings":["keep"]}',
    '{"warnings":["first"],"warn\\u0069ngs":["second"]}',
])
def test_ambiguous_provenance_never_rewritten(tmp_path, monkeypatch, raw):
    seed(tmp_path, monkeypatch, raw)
    before = snapshot()
    metadata = library.get('a')['processing_metadata']
    assert metadata['warnings'][0].startswith('Saved processing metadata could not be fully read')
    assert 'recognition' not in metadata
    warnings = library.get_processing_warnings(['a'])['a']
    assert warnings == ['Saved processing warnings could not be fully read; the library record was not changed.']
    assert snapshot() == before
    revision = library.update_revision('a', 'Rename only', SEGMENTS, expected_updated_at=1)
    renamed = snapshot()
    assert renamed[0][2:] == before[0][2:]
    with pytest.raises(library.EditConflict, match='metadata is damaged'):
        library.update_revision('a', 'No save', CHANGED, expected_updated_at=revision)
    assert snapshot() == renamed
    with pytest.raises(ValueError):
        library.append_processing_warning('a', 'new warning')
    assert snapshot() == renamed


@pytest.mark.parametrize('raw', ['duplicate', 'empty'])
def test_ambiguous_highlights_not_presented_as_valid(tmp_path, monkeypatch, raw):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    if raw == 'duplicate':
        healthy = json.dumps(valid_highlights(), ensure_ascii=False)
        raw = '{"source_sha256":"forged",' + healthy[1:]
    else:
        raw = ''
    put(raw)
    before = raw_snapshot()
    record = library.get('a')
    assert record['highlights'] is None
    assert RECOVERY in record['processing_metadata']['warnings']
    assert record['segments'] and record['translations'] and record['summary']
    assert raw_snapshot() == before
