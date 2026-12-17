"""Search actual saved bilingual content without indexing damaged enhancements."""
import hashlib
import json
import os
import sqlite3
import zipfile
from pathlib import Path

import pytest

import library
import library_backup


ID = 'a' * 32
OTHER = 'b' * 32
SOURCE = [{'start': 0, 'end': 1, 'text': 'Original source.'}]
EL = [{**SOURCE[0], 'text': 'Η Αθήνα είναι όμορφη.', 'speaker': 'Hidden label'}]
EN = [{**SOURCE[0], 'text': 'Separate English rendering.'}]


def ids(query):
    return [row['id'] for row in library.list_items(query)]


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def saved(tmp_path, monkeypatch, request):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'source.sqlite3')
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
        db.execute('CREATE TABLE encoding_probe (value TEXT)')
    library.save(ID, 'uploaded:meeting.wav', 'Title', 'en', 'saved', SOURCE, {'el': EL, 'en': EN})
    library.save(OTHER, 'uploaded:other.wav', 'Other', 'en', 'saved', SOURCE)


def test_translation_search_literal_and_paged(saved):
    for query in ('ΑΘΗΝΑ', 'Αθήνα', 'αθη\u0301να', 'English rendering'):
        assert ids(query) == [ID]
    for query in ('Αθηνά', 'Hidden label', 'translations', 'όμορφη. Separate', '"text"', 'not found'):
        assert ids(query) == []
    page = library.list_page('Original source', 1)
    cursor = page['next_cursor']
    assert cursor
    following = library.list_page('Original source', 1, before=(cursor['created_at'], cursor['id']))
    assert {page['items'][0]['id'], following['items'][0]['id']} == {ID, OTHER}
    assert library.get(ID)['translations'] == {'el': EL, 'en': EN}


def test_search_after_restore_rename_and_source_edit(saved, tmp_path, monkeypatch):
    payload, count = library_backup.make_backup()
    assert count == 2
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(payload)['imported'] == 2
    assert ids('ΑΘΗΝΑ') == [ID]
    assert library.update(ID, 'Renamed', SOURCE)
    assert ids('ΑΘΗΝΑ') == [ID]
    assert library.update(ID, 'Renamed', [{**SOURCE[0], 'text': 'Edited source.'}])
    assert ids('ΑΘΗΝΑ') == []
    assert ids('Edited source') == [ID]


def test_damaged_target_is_not_searchable_and_healthy_target_survives(saved):
    bad = {'el': [{**EL[0], 'end': 2}], 'en': EN}
    with library._transaction() as db:
        db.execute('UPDATE transcripts SET translations=? WHERE id=?', (json.dumps(bad), ID))
        before = db.execute('SELECT hex(translations) FROM transcripts WHERE id=?', (ID,)).fetchone()[0]
    assert ids('ΑΘΗΝΑ') == []
    assert ids('English rendering') == [ID]
    assert library.get(ID)['translations'] == {'en': EN}
    with library._transaction() as db:
        assert db.execute('SELECT hex(translations) FROM transcripts WHERE id=?', (ID,)).fetchone()[0] == before


@pytest.mark.parametrize('bad', ['{"el":[],"el":[]}', '{', '{"fr":[]}', '{"el":null}'])
def test_bad_translation_does_not_break_source_search(saved, bad):
    with library._transaction() as db:
        db.execute('UPDATE transcripts SET translations=? WHERE id=?', (bad, ID))
    assert ids('ΑΘΗΝΑ') == []
    assert set(ids('Original source')) == {ID, OTHER}


def test_actual_retained_translation_search(tmp_path, monkeypatch):
    path = os.environ.get('LINKSCRIBE_SEARCH_TRANSLATION_ARTIFACT')
    if not path:
        pytest.skip('Exact retained native artifact not supplied')
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == '6de7ea817f94f3826616388c6d4a97acc3c7dc1a67b86a751d6c24f0c62b53c2'
    with zipfile.ZipFile(path) as archive:
        report = json.loads(archive.read('translation-evaluation.json'))
    assert report['source']['git_commit'] == 'e6e90932ca3e5be61986dd9f2b96098f5188df39'
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'actual.sqlite3')
    available = 0
    for case in report['cases']:
        identifier = hashlib.sha256(case['id'].encode()).hexdigest()[:32]
        translated = case['translation']
        library.save(identifier, 'uploaded:owned.wav', case['id'], case['source_language'], 'saved', case['segments'],
                     {case['target_language']: translated} if translated else {})
        if translated:
            available += 1
            assert identifier in ids(translated[0]['text'][:30].strip())
        else:
            assert library.get(identifier)['translations'] == {}
    assert available == 10
    payload, count = library_backup.make_backup()
    assert count == 12
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'actual-restored.sqlite3')
    assert library_backup.restore_backup(payload)['imported'] == 12
    for case in report['cases']:
        if case['translation']:
            identifier = hashlib.sha256(case['id'].encode()).hexdigest()[:32]
            assert identifier in ids(case['translation'][0]['text'][:30].strip())


def test_translation_search_browser(bilingual, browser_page):
    job, source, outputs = bilingual
    client, page, pw = browser_page
    search = page.locator('#library-search')
    search.fill('ΕΛΛΗΝΙΚΟ ΚΕΙΜΕΝΟ 1.')
    search.press('Enter')
    row = page.locator('.library-item')
    pw.expect(row).to_have_count(1)
    pw.expect(row).to_contain_text('Bilingual record')
    row.get_by_role('button', name='Open / edit').click()
    pw.expect(page.get_by_role('region', name='Saved Greek output for segment 1', exact=True)).to_contain_text(outputs['el'][0]['text'].split('\n')[0])
    page.locator('#editor-close').click()
    for width in (320, 390):
        page.set_viewport_size({'width': width, 'height': 800})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert library.get(job.id)['translations'] == outputs


# Reuse the existing actual Chromium/API bridge, not a simulated DOM.
from test_bilingual_saved_exports import bilingual, browser_page  # noqa: E402,F401
