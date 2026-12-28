"""A bare remaining-count cue must retain the preceding count's context."""
from copy import deepcopy
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

import pytest
import source_highlights as h


def split_archive_source():
    # The exposed development source used for the retained 24 December model
    # evaluation. Simulate an ASR cue boundary at its actual sentence boundary;
    # the split timing is synthetic, not an observed native timing result.
    raw = (Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == '0b241fc12d8a86e4fab50ecb8a3371588c6e8bc67754c782fcc5ef996001c830'
    source = next(c['segments'] for c in json.loads(raw)['cases']
                  if c['id'] == 'summary-long-el-photo-archive')
    turn = source[14]
    first, separator, remaining = turn['text'].partition('. ')
    assert separator and remaining.startswith('Άλλοι τρεις ')
    cut = turn['start'] + 5
    source[14:15] = [{**turn, 'end': cut, 'text': first + '.'},
                     {**turn, 'start': cut, 'text': remaining}]
    assert ' '.join(s['text'] for s in source[14:16]) == turn['text']
    return source


def test_split_confirmed_and_interested_counts_remain_together():
    source = split_archive_source()
    original = deepcopy(source)
    result = h.select_highlights(source, 'el')
    h.validate_highlights(result, source)
    selected = {i for e in result['excerpts'] for i in e['segment_indices']}
    # Keep the original ranking anchor, both volunteer counts, dependent
    # permission-change passage, and full closing interval.
    assert {3, *range(14, 21)} <= selected
    assert any({14, 15} <= set(e['segment_indices']) for e in result['excerpts'])
    assert source == original and result == h.select_highlights(source, 'el')
    budget = min(h.MAX_EXCERPT_BYTES, max(3000, math.ceil(sum(len(s['text'].encode()) for s in source) * .4)))
    assert sum(len(e['text'].encode()) for e in result['excerpts']) <= budget
    assert h.WHOLE_NOTICE not in result['warnings']


@pytest.mark.parametrize('text', [
    'Άλλοι τρεις είχαν εκφράσει ενδιαφέρον.', 'Άλλες δύο περιμένουν.',
    'Άλλα 4 δεν είχαν εγκριθεί.', 'Υπόλοιποι πέντε δεν είχαν απαντήσει.',
    'Another three expressed interest.', 'Another 2 remained undecided.',
])
def test_bare_additional_count_is_a_dependency(text):
    assert h._depends_on_previous([{'text': text}], 0, 0)


@pytest.mark.parametrize('text', [
    'Άλλοι άνθρωποι είχαν απαντήσει.', 'Άλλες εργασίες συζητήθηκαν.',
    'Another issue remains.', 'Two other bicycles arrived.',
    'Οι υπόλοιπες εργασίες είναι απλές.',
])
def test_bare_noncount_topic_not_new_dependency(text):
    assert not h._depends_on_previous([{'text': text}], 0, 0)


def test_count_context_survives_http_exports_and_backup(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import app
    import library
    import library_backup

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    source = split_archive_source()
    result = h.select_highlights(source, 'el')
    job = app._new_job('owned-fixture', 'Photo archive split counts')
    app._write_exports(job.id, source, 'el', 'saved', highlights=result)
    saved = library.get(job.id)
    assert saved['segments'] == source and saved['highlights'] == result
    prefix = f'/api/library/{job.id}/download'
    with TestClient(app.app) as client:
        md = client.get(prefix + '/highlights_md')
        assert md.status_code == 200
        assert source[14]['text'] in md.text and source[15]['text'] in md.text
        assert client.get(prefix + '/highlights_json').json() == result
        with zipfile.ZipFile(io.BytesIO(client.get(prefix + '/zip').content)) as z:
            assert json.loads(z.read('highlights.json')) == result
        backup, count = library_backup.make_backup()
        assert count == 1 and library.delete(job.id)
        monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
        assert library_backup.restore_backup(backup)['imported'] == 1
        assert library.get(job.id) == saved
        assert client.get(prefix + '/highlights_md').text == md.text
