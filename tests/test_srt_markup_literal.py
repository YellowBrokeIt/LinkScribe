"""Literal markup-shaped speech must not be interpreted by SRT readers."""
import io
import json
import shutil
import sqlite3
import subprocess
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
import library_backup

ID = 'a' * 32
URL = '/api/library/' + ID + '/download/'
MESSAGE = 'SRT cue text contains a literal tag that subtitle readers may interpret as markup. Use VTT when available, or TXT/JSON for the original text.'
NOTE = 'transcript.srt unavailable: ' + MESSAGE
BAD = ['Greek <b>Καλημέρα</b> τέλος', 'English <i>literal</i>', '<u>test</u>',
       '<font color="red">word</font>', '<foo>bar</foo>', '<foo bar>', '</foo>',
       '<5>', '<>', '</>', '<b/>', '<br>', '<foo_bar>', '<foo/bar>']
SAFE = ['a < 5 > b', 'x < y', 'x > y', '<α>', '<x-y>', '<https://example.com>',
        '<b unfinished', '&amp;', 'Καλημέρα']


def segments(text, speaker=None):
    first = {'start': 0, 'end': 1, 'text': text}
    if speaker is not None:
        first['speaker'] = speaker
    return [first, {'start': 1, 'end': 2, 'text': 'Second cue.'}]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    site = FastAPI()
    site.get('/api/library/{item_id}/download/{file_type}')(app.library_download)
    with TestClient(site) as client:
        yield client


def save(source, translations=None, warnings=None):
    library.save(ID, 'uploaded:clip.wav', 'Subtitle test', 'en', 'local_audio_ai', source,
                 translations, processing_metadata={'warnings': warnings or []})


def archive(client):
    response = client.get(URL + 'zip')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        assert bundle.testzip() is None
        return {name: bundle.read(name) for name in bundle.namelist()}


@pytest.mark.parametrize('text', BAD)
@pytest.mark.parametrize('in_speaker', [False, True])
def test_affected_export_is_explicit_and_lossless(client, text, in_speaker):
    original = segments('Original', text) if in_speaker else segments(text)
    save(original)
    srt = client.get(URL + 'srt')
    assert srt.status_code == 422 and MESSAGE in srt.json()['detail']
    vtt = client.get(URL + 'vtt')
    escaped = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    assert vtt.status_code == 200 and escaped in vtt.text
    assert client.get(URL + 'json').json()['segments'] == original
    assert text in client.get(URL + 'txt').text
    files = archive(client)
    assert 'transcript.srt' not in files
    assert files['transcript.vtt'] == vtt.content
    assert files['export-notes.txt'].decode().splitlines() == [NOTE]
    assert library.get(ID)['processing_metadata']['warnings'] == [NOTE]
    assert library.get_processing_warnings([ID]) == {ID: [NOTE]}
    assert library.get(ID)['segments'] == original


@pytest.mark.parametrize('text', SAFE)
def test_ordinary_payload_still_exports(client, text):
    save(segments(text))
    assert client.get(URL + 'srt').status_code == 200
    assert library.get_processing_warnings([ID]) == {ID: []}
    assert library.get(ID)['processing_metadata']['warnings'] == []
    assert 'export-notes.txt' not in archive(client)


@pytest.mark.parametrize('opener', ['<', r'\u003c', r'\u003C'])
@pytest.mark.parametrize('closer', ['>', r'\u003e', r'\u003E'])
@pytest.mark.parametrize('target', ['source', 'translation', 'both'])
def test_legacy_escape_spellings(client, opener, closer, target):
    source = segments('<b>literal</b>' if target != 'translation' else 'Original')
    translations = {'el': segments('<i>Καλημέρα</i>' if target != 'source' else 'Καλημέρα')}
    save(source, translations, ['History'])
    raw_source = json.dumps(source, ensure_ascii=False).replace('<', opener).replace('>', closer)
    raw_translations = json.dumps(translations, ensure_ascii=False).replace('<', opener).replace('>', closer)
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute('UPDATE transcripts SET segments=?, translations=? WHERE id=?',
                   (raw_source, raw_translations, ID))
    expected = ['History']
    if target != 'translation':
        expected.append(NOTE)
    if target != 'source':
        expected.append('translation_el.srt unavailable: ' + MESSAGE)
    assert library.get_processing_warnings([ID]) == {ID: expected}
    assert library.get(ID)['processing_metadata']['warnings'] == expected
    with sqlite3.connect(library.DB_FILE) as db:
        assert db.execute('SELECT segments,translations FROM transcripts WHERE id=?', (ID,)).fetchone() == (raw_source, raw_translations)


def test_escape_lookalikes_and_comparison_do_not_warn(client):
    save(segments(r'Literal \u003c and a < 5 > b'), {'el': segments(r'Κείμενο \u003C')})
    assert library.get_processing_warnings([ID]) == {ID: []}
    assert client.get(URL + 'srt').status_code == 200


def test_translation_isolated_backup_and_edit(client, tmp_path, monkeypatch):
    source = segments('Original')
    translations = {'el': segments(BAD[0]), 'en': segments('English')}
    note = 'translation_el.srt unavailable: ' + MESSAGE
    save(source, translations, ['History', note])
    assert client.get(URL + 'translation_el_srt').status_code == 422
    assert client.get(URL + 'translation_el_vtt').status_code == 200
    files = archive(client)
    assert 'translation_el.srt' not in files
    assert {'transcript.srt', 'transcript.vtt', 'translation_en.srt', 'translation_en.vtt',
            'translation_el.vtt', 'translation_el.txt', 'translation_el.json'} <= set(files)
    assert files['export-notes.txt'].decode().splitlines() == [note]
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(ID)['translations'] == translations
    assert archive(client) == files
    revision = library.get(ID)['updated_at']
    revision = library.update_revision(ID, 'Changed', segments(BAD[1]), expected_updated_at=revision)
    assert library.get_processing_warnings([ID]) == {ID: ['History', NOTE]}
    library.update_revision(ID, 'Repaired', segments('Fixed'), expected_updated_at=revision)
    assert library.get_processing_warnings([ID]) == {ID: ['History']}
    assert client.get(URL + 'srt').status_code == 200


@pytest.mark.parametrize('first,second,expected', [
    (BAD[0], '00:00:05,000 --> 00:00:06,000', MESSAGE),
    ('00:00:05,000 --> 00:00:06,000', BAD[0], library.SRT_TIMING_TEXT_MESSAGE),
    (r'English \N literal', BAD[0], library.SRT_ASS_TEXT_MESSAGE),
])
def test_first_srt_collision_matches_zip_and_library(client, first, second, expected):
    original = segments(first)
    original[1]['text'] = second
    save(original)
    note = 'transcript.srt unavailable: ' + expected
    assert expected in client.get(URL + 'srt').json()['detail']
    assert archive(client)['export-notes.txt'].decode().splitlines() == [note]
    assert library.get_processing_warnings([ID]) == {ID: [note]}


def test_ffmpeg_reproduces_legacy_interpretation():
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        pytest.skip('FFmpeg not installed')
    for payload in BAD:
        raw = f'1\n00:00:00,000 --> 00:00:01,000\n{payload}\n\n2\n00:00:01,000 --> 00:00:02,000\nSecond cue.\n'
        decoded = subprocess.run([ffmpeg, '-v', 'error', '-f', 'srt', '-i', 'pipe:0', '-f', 'ass', 'pipe:1'],
                                 input=raw.encode(), capture_output=True, check=True).stdout.decode()
        assert payload not in decoded and 'Second cue.' in decoded


def test_live_batch_warning_repaired(client, tmp_path, monkeypatch):
    batch_id = 'b' * 32
    source = 'https://www.youtube.com/watch?v=abcdefghijk'
    save(segments('Fixed'), warnings=['History'])
    job = app.Job(ID, tmp_path, source, status='done', library_id=ID,
                  warnings=[NOTE, 'Live cleanup notice'])
    saved = {'status': 'done', 'options': {}, 'jobs': [{'id': ID, 'title': 'Fixed', 'source': source,
             'status': 'done', 'error': '', 'library_id': ID}]}
    monkeypatch.setattr(app, 'jobs', {ID: job})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, '_cleanup_expired', lambda: None)
    monkeypatch.setattr(app.batch_store, 'get', lambda identifier: saved)
    result = app.batch_status(batch_id)
    assert result['jobs'][0]['warnings'] == ['Live cleanup notice', 'History']
    assert result['with_warnings'] == 1
    assert NOTE in job.warnings
