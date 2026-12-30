"""Restore must not acknowledge newly inserted records with altered contents."""
import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup as backup

IDS = ('a' * 32, 'b' * 32, 'c' * 32)


def save(identifier, title):
    segments = [{'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα Bitcoin', 'speaker': 'Αλίκη'}]
    library.save(identifier, 'uploaded:clip.wav', title, 'el', 'whisper', segments,
                 {'en': [dict(segments[0], text='Good morning Bitcoin')]})


def snapshot():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute('SELECT * FROM transcripts ORDER BY id')]


@pytest.mark.parametrize('mutation', [
    "title='Changed'", "segments='[]'", "plain_text='wrong search text'",
    "updated_at=updated_at+10", "title=CAST(X'FF' AS TEXT)",
])
@pytest.mark.parametrize('later', [False, True])
def test_restore_rejects_changed_new_record(monkeypatch, tmp_path, mutation, later):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'source.db')
    save(IDS[0], 'Πρώτο')
    save(IDS[1], 'Δεύτερο')
    data, count = backup.make_backup()
    assert count == 2
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'destination.db')
    save(IDS[2], 'Existing edit')
    before = snapshot()
    # A real SQLite trigger changes a freshly inserted record, either on its
    # own insertion or on the subsequent insertion. It must not be reported
    # as a successful restore, even though its primary key remains present.
    with library._transaction() as db:
        db.execute(f"""CREATE TRIGGER alter_restored AFTER INSERT ON transcripts
                    WHEN NEW.id = '{IDS[int(later)]}' BEGIN
                    UPDATE transcripts SET {mutation} WHERE id='{IDS[0]}'; END""")
    client = TestClient(app.app)
    response = client.post('/api/library/restore', files={'file': ('backup.zip', data, 'application/zip')})
    assert response.status_code == 409, response.text
    assert 'No records were changed' in response.json()['detail']
    assert snapshot() == before
    with library._transaction() as db:
        db.execute('DROP TRIGGER alter_restored')
    response = client.post('/api/library/restore', files={'file': ('backup.zip', data, 'application/zip')})
    assert response.json() == {'ok': True, 'total': 2, 'imported': 2, 'already_present': 0}
    assert library.get(IDS[0])['title'] == 'Πρώτο'
    assert library.get(IDS[0])['segments'][0]['text'] == 'Καλημέρα Bitcoin'
    assert library.get(IDS[2])['title'] == 'Existing edit'
    assert client.post('/api/library/restore', files={'file': ('backup.zip', data)}).json() == {
        'ok': True, 'total': 2, 'imported': 0, 'already_present': 2}
