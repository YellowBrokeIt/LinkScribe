"""Literal timing-shaped speech must not disappear as an SRT timing line."""
import io
import shutil
import subprocess
import zipfile

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import library
import library_backup

ID = 'a' * 32
URL = '/api/library/' + ID
COLLISION = '00:00:05,000 --> 00:00:06,000'
MESSAGE = 'SRT cue text resembles a subtitle timing line. Use VTT when available, or TXT/JSON for the original text.'
NOTE = 'transcript.srt unavailable: ' + MESSAGE


def segments(text, speaker=None):
    first = {'start': 0, 'end': 1, 'text': text}
    if speaker is not None:
        first['speaker'] = speaker
    return [first, {'start': 1, 'end': 2, 'text': 'Καλημέρα, second cue.'}]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    site = FastAPI()
    site.get('/api/library/{item_id}/download/{file_type}')(app.library_download)
    site.put('/api/library/{item_id}')(app.edit_library_item)
    with TestClient(site) as client:
        yield client


def save(source, translations=None, warnings=None):
    library.save(ID, 'uploaded:clip.wav', 'Subtitle test', 'en', 'local_audio_ai', source,
                 translations, processing_metadata={'warnings': warnings or []})


def download(client, suffix):
    return client.get(URL + '/download/' + suffix)


def archive(client):
    response = download(client, 'zip')
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        assert bundle.testzip() is None
        return {name: bundle.read(name) for name in bundle.namelist()}


@pytest.mark.parametrize('text', [COLLISION, '00:00:05.000 --> 00:00:06.000',
                                 '1:2:3,4 --> 1:2:3,5', '00:00:05,000-->00:00:06,000',
                                 '00:00:05,000\t-->\t00:00:06,000',
                                 '+00:00:05,000 --> -00:00:06,000', COLLISION + ' παράδειγμα'])
def test_collision_reports_only_srt_unavailable(client, text):
    original = segments(text)
    save(original)
    rejected = download(client, 'srt')
    assert rejected.status_code == 422 and MESSAGE in rejected.json()['detail']
    vtt = download(client, 'vtt')
    assert vtt.status_code == 200
    assert text.replace('>', '&gt;') in vtt.text
    assert download(client, 'json').json()['segments'] == original
    assert download(client, 'txt').text.startswith(text + '\n')
    files = archive(client)
    assert 'transcript.srt' not in files
    assert files['transcript.vtt'] == vtt.content
    assert files['export-notes.txt'].decode().splitlines() == [NOTE]
    assert library.get(ID)['processing_metadata']['warnings'] == [NOTE]
    assert library.get_processing_warnings([ID]) == {ID: [NOTE]}
    assert library.get(ID)['segments'] == original


@pytest.mark.parametrize('text,speaker', [
    ('Example ' + COLLISION, None), ('00:00:05,000 --> not a time', None),
    (COLLISION, 'Speaker 1'), ('A --> B', None), ('Κόσμε', None),
])
def test_non_collision_remains_exportable(client, text, speaker):
    original = segments(text, speaker)
    save(original)
    srt = download(client, 'srt')
    assert srt.status_code == 200
    expected = f'{speaker}: {text}' if speaker else text
    assert expected in srt.text
    assert 'export-notes.txt' not in archive(client)
    assert library.get(ID)['processing_metadata']['warnings'] == []
    assert library.get_processing_warnings([ID]) == {ID: []}


def test_translation_only_collision_and_roundtrip(client, tmp_path, monkeypatch):
    original = segments('Original')
    translations = {'el': segments(COLLISION), 'en': segments('English')}
    save(original, translations, ['History'])
    note = 'translation_el.srt unavailable: ' + MESSAGE
    assert download(client, 'translation_el_srt').status_code == 422
    assert download(client, 'translation_el_vtt').status_code == 200
    files = archive(client)
    assert 'translation_el.srt' not in files
    assert {'transcript.srt', 'transcript.vtt', 'translation_en.srt', 'translation_en.vtt',
            'translation_el.vtt', 'translation_el.txt', 'translation_el.json'} <= set(files)
    assert files['export-notes.txt'].decode().splitlines() == [note]
    assert library.get_processing_warnings([ID]) == {ID: ['History', note]}
    assert library.get(ID)['processing_metadata']['warnings'] == ['History', note]
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(ID)['segments'] == original
    assert library.get(ID)['translations'] == translations
    assert archive(client) == files


def test_edit_repairs_warning_and_restores_srt(client):
    save(segments('Original'), warnings=['History'])
    original = library.get(ID)
    changed = segments(COLLISION)
    revision = library.update_revision(ID, 'Changed', changed, expected_updated_at=original['updated_at'])
    assert library.get(ID)['processing_metadata']['warnings'] == ['History', NOTE]
    assert library.get_processing_warnings([ID]) == {ID: ['History', NOTE]}
    assert download(client, 'srt').status_code == 422
    # Rename without changing source does not clear a current warning.
    revision = library.update_revision(ID, 'Renamed', changed, expected_updated_at=revision)
    assert library.get(ID)['processing_metadata']['warnings'] == ['History', NOTE]
    repaired = segments('Corrected')
    library.update_revision(ID, 'Repaired', repaired, expected_updated_at=revision)
    assert library.get(ID)['processing_metadata']['warnings'] == ['History']
    assert library.get_processing_warnings([ID]) == {ID: ['History']}
    assert download(client, 'srt').status_code == 200
    assert 'export-notes.txt' not in archive(client)


def test_nul_still_refuses_both_formats(client):
    original = segments(COLLISION)
    original[1]['text'] += '\x00'
    save(original)
    assert download(client, 'srt').status_code == 422
    assert download(client, 'vtt').status_code == 422
    files = archive(client)
    assert 'transcript.srt' not in files and 'transcript.vtt' not in files
    assert 'NUL' in files['export-notes.txt'].decode()
    assert files['export-notes.txt'].decode().count('unavailable') == 1
    assert download(client, 'json').json()['segments'] == original


@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='optional real subtitle reader')
def test_real_ffmpeg_reader_keeps_safe_srt_cues(client, tmp_path):
    save(segments('Example ' + COLLISION))
    path = tmp_path / 'source.srt'
    path.write_bytes(download(client, 'srt').content)
    result = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-i', str(path),
                             '-f', 'webvtt', '-'], capture_output=True, check=True, timeout=15)
    output = result.stdout.decode()
    assert '00:00.000 --> 00:01.000' in output
    assert 'Example ' + COLLISION in output
    assert 'Καλημέρα, second cue.' in output


def test_source_edit_clears_stored_translation_note(client):
    note = 'translation_el.srt unavailable: ' + MESSAGE
    save(segments('Original'), {'el': segments(COLLISION)}, ['History', note])
    current = library.get(ID)
    library.update_revision(ID, 'Corrected', segments('Edited'), expected_updated_at=current['updated_at'])
    result = library.get(ID)
    assert result['translations'] == {}
    assert result['processing_metadata']['warnings'] == ['History']
    assert library.get_processing_warnings([ID]) == {ID: ['History']}
    assert 'export-notes.txt' not in archive(client)


def test_saturated_warning_history_is_preserved(client):
    history = [f'Historical diagnostic {i}' for i in range(100)]
    save(segments('Original'), warnings=history)
    current = library.get(ID)
    library.update_revision(ID, 'Edited', segments(COLLISION), expected_updated_at=current['updated_at'])
    # The current note is derived without exceeding the stored history cap.
    assert library.get(ID)['processing_metadata']['warnings'] == history + [NOTE]
    assert library.get_processing_warnings([ID]) == {ID: history + [NOTE]}
    assert download(client, 'srt').status_code == 422
    assert download(client, 'vtt').status_code == 200
    current = library.get(ID)
    library.update_revision(ID, 'Repaired', segments('Restored'), expected_updated_at=current['updated_at'])
    assert library.get(ID)['processing_metadata']['warnings'] == history
    assert library.get_processing_warnings([ID]) == {ID: history}
