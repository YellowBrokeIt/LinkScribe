"""Keep a remaining-count reference with its adjacent quantitative context."""
import copy
import json
from pathlib import Path

import pytest

import source_highlights as h


def workshop_source():
    # The exact source turns also used by native run 50464959098.
    cases = json.loads((Path(__file__).parent / 'fixtures/summary_quality_cases.json').read_text(encoding='utf-8'))['cases']
    turns = next(c['segments'] for c in cases if c['id'] == 'summary-el-workshop-counts')
    # Force selection rather than the short-source full-retention path.
    texts = ([f'Inventory record {i}.' for i in range(12)]
             + ['Routine warehouse inventory details. ' * 40]
             + [s['text'] for s in turns]
             + ['Routine warehouse inventory details. ' * 40]
             + [f'Archive record {i}.' for i in range(12)])
    return [dict(start=i * 3.25, end=i * 3.25 + 3, text=t,
                 speaker=f'Speaker {i % 2 + 1}') for i, t in enumerate(texts)]


def test_captured_workshop_source_keeps_the_count_antecedent():
    source = workshop_source()
    original = copy.deepcopy(source)
    result = h.select_highlights(source, 'el')
    h.validate_highlights(result, source)
    assert {13, 14} <= {i for e in result['excerpts'] for i in e['segment_indices']}
    assert result == h.select_highlights(source, 'el')
    assert source == original


@pytest.mark.parametrize('text', [
    'The other two need cables.', 'The remaining 2 require repairs.',
    'Τα άλλα δύο χρειάζονται καλώδια.', 'Τα υπόλοιπα 2 χρειάζονται επισκευή.',
    'Οι άλλες τρεις δεν έχουν εγκριθεί.', 'Οι υπόλοιποι τέσσερις περιμένουν.',
])
def test_explicit_remaining_count_opening_is_dependent(text):
    assert h._depends_on_previous([{'text': text}], 0, 0)


@pytest.mark.parametrize('text', [
    'The other issue is scheduling.', 'The remaining budget is 100 euros.',
    'Τα άλλα θέματα είναι ανεξάρτητα.', 'Οι υπόλοιπες εργασίες είναι απλές.',
    'The two repairs need cables.', 'Two other bicycles arrived.',
])
def test_unrelated_openings_are_not_new_dependencies(text):
    assert not h._depends_on_previous([{'text': text}], 0, 0)


@pytest.mark.parametrize('mark', [';', '\u037e'])
def test_greek_question_mark_boundary_preserves_exact_source(mark):
    texts = [f'Πότε θα γίνει η συνάντηση{mark}', 'Η Αμαλία περιμένει απάντηση.']
    source = [dict(start=i, end=i + 1, text=t) for i, t in enumerate(texts)]
    assert h._passages(source) == [(0, 0), (1, 1)]
    result = h.select_highlights(source, 'el')
    h.validate_highlights(result, source)
    assert result['excerpts'][0]['text'] == '\n'.join(texts)


def test_workshop_context_survives_saved_exports_and_backup(monkeypatch, tmp_path):
    import io
    import zipfile
    from fastapi.testclient import TestClient
    import app
    import library
    import library_backup

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    app.jobs.clear()
    app.batches.clear()
    try:
        source = workshop_source()
        job = app._new_job('owned', 'Workshop context')
        highlights = h.select_highlights(source, 'el')
        app._write_exports(job.id, source, 'el', 'saved', highlights=highlights)
        stored = library.get(job.id)
        assert stored['segments'] == source and stored['highlights'] == highlights
        with TestClient(app.app) as client:
            prefix = f'/api/library/{job.id}'
            assert client.get(prefix + '/download/highlights_json').json() == highlights
            md = client.get(prefix + '/download/highlights_md').text
            assert source[13]['text'] in md and source[14]['text'] in md
            with zipfile.ZipFile(io.BytesIO(client.get(prefix + '/download/zip').content)) as bundle:
                assert json.loads(bundle.read('highlights.json')) == highlights
            backup, count = library_backup.make_backup()
            assert count == 1
            app.jobs.clear()
            assert library.delete(job.id)
            assert library_backup.restore_backup(backup)['imported'] == 1
            assert library.get(job.id) == stored
            assert client.get(prefix + '/download/highlights_md').text == md
    finally:
        app.jobs.clear()
        app.batches.clear()
