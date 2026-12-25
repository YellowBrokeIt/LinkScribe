"""Do not silently export subtitle cues that readers corrupt or discard."""
import io
import json
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app


def fixture_record():
    segments = [
        {'start': 0.125, 'end': 1.5, 'text': 'Hello <3 & κόσμε', 'speaker': 'Ομιλητής 1'},
        {'start': 1.5, 'end': 3.25, 'text': 'Next\nline &amp;', 'speaker': 'Speaker 2'},
    ]
    return {'source': 'uploaded:test.wav', 'title': 'Δοκιμή', 'language': 'en',
            'method': 'whisper', 'segments': segments,
            'translations': {
                'el': [dict(segments[0], text='Γεια σου κόσμε'), dict(segments[1], text='Επόμενη γραμμή')],
                'en': [dict(segment) for segment in segments],
            },
            'summary': {'summary': 'A bilingual test.', 'key_points': ['Test'],
                        'chapters': [{'start': 0.125, 'title': 'Αρχή'}]}}


@pytest.mark.parametrize('prefix', ['transcript', 'translation_el', 'translation_en'])
@pytest.mark.parametrize('field', ['text', 'speaker'])
def test_affected_subtitles_only_are_omitted(prefix, field):
    record = fixture_record()
    segments = record['segments'] if prefix == 'transcript' else record['translations'][prefix[-2:]]
    segments[0][field] += '\x00tail'
    expected = json.loads(json.dumps(record))
    contents = app._exports(record)
    assert f'{prefix}.srt' not in contents
    assert f'{prefix}.vtt' not in contents
    assert f'{prefix}.srt / {prefix}.vtt unavailable:' in contents['export-notes.txt'].decode()
    assert 'NUL character' in contents['export-notes.txt'].decode()
    assert b'\x00tail' in contents[f'{prefix}.txt']
    assert json.loads(contents[f'{prefix}.json'])['segments'] == segments
    for other in {'transcript', 'translation_el', 'translation_en'} - {prefix}:
        assert f'{other}.srt' in contents and f'{other}.vtt' in contents
    assert json.loads(contents['summary.json']) == record['summary']
    assert '00:00:00.125: Αρχή' in contents['summary.md'].decode()
    assert record == expected
    with zipfile.ZipFile(io.BytesIO(contents['transcript.zip'])) as archive:
        assert archive.testzip() is None
        assert {name: archive.read(name) for name in archive.namelist()} == {
            name: value for name, value in contents.items() if name != 'transcript.zip'}


@pytest.mark.parametrize('prefix', ['transcript', 'translation_el'])
@pytest.mark.parametrize('fmt', ['srt', 'vtt'])
def test_direct_download_reports_text_not_timing(prefix, fmt):
    record = fixture_record()
    segments = record['segments'] if prefix == 'transcript' else record['translations']['el']
    segments[1]['text'] += '\x00tail'
    application = FastAPI()
    @application.get('/download/{name}')
    def download(name: str):
        return app._transcript_download(record, name)
    with TestClient(application) as client:
        response = client.get(f'/download/{prefix}.{fmt}')
        assert response.status_code == 422
        assert 'NUL character' in response.json()['detail']
        assert 'timestamps' not in response.json()['detail']
        assert client.get(f'/download/{prefix}.txt').content.endswith(b'\x00tail\n')
        assert client.get(f'/download/{prefix}.json').json()['segments'] == segments
        with zipfile.ZipFile(io.BytesIO(client.get('/download/transcript.zip').content)) as archive:
            assert archive.testzip() is None
            assert f'{prefix}.{fmt}' not in archive.namelist()
            assert b'NUL character' in archive.read('export-notes.txt')


def test_healthy_bilingual_exports_and_existing_timing_warning():
    record = fixture_record()
    contents = app._exports(record)
    assert 'export-notes.txt' not in contents
    assert 'Ομιλητής 1: Hello &lt;3 &amp; κόσμε' in contents['transcript.vtt'].decode()
    assert 'Speaker 2: Next line &amp;amp;' in contents['transcript.vtt'].decode()
    assert 'Ομιλητής 1: Hello <3 & κόσμε' in contents['transcript.srt'].decode()
    assert 'Γεια σου κόσμε' in contents['translation_el.vtt'].decode()
    assert b'00:00:00.125 --> 00:00:01.500' in contents['transcript.vtt']
    record['segments'][0]['end'] = 0.1255
    contents = app._exports(record)
    assert 'transcript.vtt' not in contents
    assert b'timestamps are too close' in contents['export-notes.txt']
    assert 'translation_el.vtt' in contents
    with pytest.raises(app.HTTPException) as exc:
        app._transcript_download(record, 'transcript.vtt')
    assert exc.value.status_code == 422
    assert 'timestamps are too close' in exc.value.detail
