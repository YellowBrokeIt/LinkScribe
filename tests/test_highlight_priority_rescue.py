"""Regression from the exposed Greek summary source, not a fresh holdout."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import library
import library_backup
import source_highlights as h


def archive_source():
    corpus = Path(__file__).with_name('fixtures') / 'summary_quality_cases.json'
    raw = corpus.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
    return next(case['segments'] for case in json.loads(raw)['cases']
                if case['id'] == 'summary-long-el-photo-archive')


def test_priority_core_reclaims_only_optional_context():
    source = archive_source()
    original = deepcopy(source)
    result = h.select_highlights(source, 'el')
    h.validate_highlights(result, source)
    selected = {i for excerpt in result['excerpts'] for i in excerpt['segment_indices']}
    # The volunteer commitment and its dependent permission-change turn must
    # survive; retain the scan-quality anchor and the complete closing interval.
    assert {3, 14, 15, 16, 17, 18, 19} <= selected
    assert source == original and result == h.select_highlights(source, 'el')
    budget = min(h.MAX_EXCERPT_BYTES, max(3000, math.ceil(sum(len(s['text'].encode()) for s in source) * .4)))
    assert sum(len(excerpt['text'].encode()) for excerpt in result['excerpts']) <= budget
    assert h.WHOLE_NOTICE not in result['warnings']
    assert h.NOTICE in result['warnings']


def test_priority_rescue_persists_and_restores_exact_source(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    source = archive_source()
    result = h.select_highlights(source, 'el')
    identifier = 'a' * 32
    library.save(identifier, 'owned-fixture', 'Photo archive', 'el', 'upload', source, highlights=result)
    original = library.get(identifier)
    assert original['segments'] == source and original['highlights'] == result
    assert 14 in {i for excerpt in result['excerpts'] for i in excerpt['segment_indices']}
    backup, count = library_backup.make_backup()
    assert count == 1 and library.delete(identifier)
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(identifier) == original
    edited = deepcopy(source)
    edited[14]['text'] += ' Έγινε νέα διόρθωση.'
    assert library.update(identifier, 'Photo archive', edited)
    assert library.get(identifier)['highlights'] is None
    fresh = h.select_highlights(edited, 'el')
    assert library.set_highlights(identifier, fresh)
    assert library.get(identifier)['highlights'] == fresh
    assert fresh['source_sha256'] != result['source_sha256']
