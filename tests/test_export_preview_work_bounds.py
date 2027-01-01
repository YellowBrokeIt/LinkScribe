"""A save with unavailable subtitles must not render unaffected exports twice."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library


@pytest.mark.parametrize('defect', ['clean', 'source-nul', 'translation-nul', 'source-tag'])
def test_save_renders_subtitles_once_and_keeps_exports(tmp_path, monkeypatch, defect):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    source = [{'start': 0, 'end': 2, 'text': 'First paragraph.\n\nSecond paragraph.', 'speaker': 'Alice'},
              {'start': 3, 'end': 4, 'text': 'The final decision.'}]
    translation = [{**source[0], 'text': 'Πρώτη παράγραφος.\n\nΔεύτερη παράγραφος.'},
                   {**source[1], 'text': 'Η τελική απόφαση.'}]
    if defect == 'source-nul':
        source[1]['text'] += '\x00 literal'
    elif defect == 'translation-nul':
        translation[1]['text'] += '\x00 κυριολεκτικό'
    elif defect == 'source-tag':
        source[1]['text'] += ' <b>literal</b>'
    summary = {'summary': 'A final decision.', 'key_points': ['A decision.'],
               'chapters': [{'start': 0, 'title': 'Introduction'}]}
    highlights = app.select_highlights(source, source_language='en')
    metadata = {'warnings': ['Earlier recognition needs review.']}
    job = app._new_job('uploaded:fixture.wav', 'Bilingual fixture')
    record = {'source': job.source, 'title': job.title, 'language': 'en', 'method': 'saved',
              'segments': source, 'translations': {'el': translation}, 'summary': summary,
              'processing_metadata': metadata, 'highlights': highlights}
    render = app._render_subtitles
    calls = []

    def counted(segments, fmt):
        calls.append((segments is source, fmt))
        return render(segments, fmt)

    monkeypatch.setattr(app, '_render_subtitles', counted)
    expected = app._exports(record, include_zip=False)
    single_pass = list(calls)
    calls.clear()
    if 'export-notes.txt' in expected:
        warnings = metadata['warnings'] + expected['export-notes.txt'].decode().splitlines()
        record = {**record, 'processing_metadata': {'warnings': warnings}}
        expected = app._exports(record, include_zip=False)
        calls.clear()
    app._write_exports(job.id, source, 'en', 'saved', translations={'el': translation},
                       summary=summary, processing_metadata=metadata, highlights=highlights)
    assert calls == single_pass
    assert metadata == {'warnings': ['Earlier recognition needs review.']}
    assert library.get(job.id)['processing_metadata'] == record['processing_metadata']
    for name, payload in expected.items():
        assert (job.workdir / name).read_bytes() == payload
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert archive.namelist() == list(expected)
        assert {name: archive.read(name) for name in archive.namelist()} == expected
    # The same bytes must remain available when live job state is gone.
    app.jobs.clear()
    client = TestClient(app.app)
    response = client.get(f'/api/library/{job.id}/download/zip')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert {name: archive.read(name) for name in archive.namelist()} == expected
    assert json.loads(expected['transcript.json'])['segments'] == source


@pytest.mark.parametrize('first_length', [0, 10998, 10999, 11000, 11001])
def test_job_preview_stops_after_visible_prefix(tmp_path, monkeypatch, first_length):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    segments = [{'start': 0, 'end': 1, 'text': 'α' * first_length}]
    segments += [{'start': i, 'end': i + 1, 'text': 'Γεια\n\nκόσμε 😀' * 100, 'speaker': 'Αλίκη'}
                 for i in range(1, 100)]
    job = app._new_job('uploaded:fixture.wav', 'Preview fixture')
    original = app._shown_text
    expected = '\n'.join(original(s, single_line=False) for s in segments)[:11000]
    calls = []

    def counted(segment, **kwargs):
        calls.append(segment)
        return original(segment, **kwargs)

    monkeypatch.setattr(app, '_shown_text', counted)
    app._complete_job(job.id, {'title': job.title, 'language': 'el', 'method': 'saved',
                               'segments': segments})
    assert job.preview == expected
    assert len(calls) < 20
    assert job.segment_count == len(segments)
    assert job.extras['speakers'] is True
