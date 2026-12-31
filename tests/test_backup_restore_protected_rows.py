"""A library-only restore must not alter existing library or journal records."""
import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
import library_backup as backup

FIRST, SECOND, EXISTING, UNRELATED, BATCH, JOB, RECEIPT = (c * 32 for c in 'abcdef1')
SOURCE = 'https://vimeo.com/12345678'


def save(identifier, title):
    library.save(identifier, 'uploaded:clip.wav', title, 'el', 'whisper', [
        {'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα Bitcoin', 'speaker': 'Αλίκη'},
    ])


def snapshot():
    with library._transaction() as db:
        return {table: [tuple(row) for row in db.execute(f'SELECT * FROM {table} ORDER BY 1')]
                for table in ('transcripts', 'batch_queue', 'batch_queue_items',
                              'submission_receipts', 'restore_audit')}


@pytest.fixture
def archive(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'source.db')
    for identifier, title in ((FIRST, 'Πρώτο'), (SECOND, 'Δεύτερο'), (EXISTING, 'Archive edit')):
        save(identifier, title)
    data, count = backup.make_backup()
    assert count == 3
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'target.db')
    save(EXISTING, 'My local edit')
    save(UNRELATED, 'Unrelated local transcript')
    batch_store.create(BATCH, [dict(id=JOB, source=SOURCE, title='Pending')], {}, request_key=RECEIPT)
    with library._transaction() as db:
        db.execute('CREATE TABLE restore_audit (id TEXT)')
        db.execute('CREATE TRIGGER restore_log AFTER INSERT ON transcripts '
                   'BEGIN INSERT INTO restore_audit VALUES (NEW.id); END')
    return data


@pytest.mark.parametrize('nested', [False, True])
@pytest.mark.parametrize('mutation', [
    f"UPDATE transcripts SET title='Lost edit' WHERE id='{EXISTING}'",
    f"UPDATE transcripts SET plain_text='Lost search text' WHERE id='{UNRELATED}'",
    f"DELETE FROM transcripts WHERE id='{UNRELATED}'",
    f"INSERT OR REPLACE INTO transcripts(id,source,title,language,method,segments,plain_text,created_at,updated_at) "
    f"SELECT id,source,'Overwritten',language,method,segments,plain_text,created_at,updated_at FROM transcripts WHERE id='{EXISTING}'",
    f"UPDATE batch_queue SET status='done' WHERE id='{BATCH}'",
    f"DELETE FROM batch_queue_items WHERE job_id='{JOB}'",
    f"UPDATE submission_receipts SET kind='link' WHERE request_key='{RECEIPT}'",
])
def test_restore_rejects_trigger_writes_to_protected_rows(archive, mutation, nested):
    table = "restore_audit" if nested else "transcripts"
    with library._transaction() as db:
        db.execute(f"""CREATE TRIGGER mutate_protected AFTER INSERT ON {table}
                    WHEN NEW.id = '{SECOND}' BEGIN {mutation}; END""")
    before = snapshot()
    client = TestClient(app.app)
    response = client.post('/api/library/restore', files={'file': ('backup.zip', archive)})
    assert response.status_code == 409, response.text
    assert 'No records were changed' in response.json()['detail']
    assert snapshot() == before
    with library._transaction() as db:
        db.execute('DROP TRIGGER mutate_protected')
    response = client.post('/api/library/restore', files={'file': ('backup.zip', archive)})
    assert response.json() == {'ok': True, 'total': 3, 'imported': 2, 'already_present': 1}
    after = snapshot()
    assert after['restore_audit'] == [(FIRST,), (SECOND,)]
    for table in ('batch_queue', 'batch_queue_items', 'submission_receipts'):
        assert after[table] == before[table]
    assert library.get(EXISTING)['title'] == 'My local edit'
    assert library.get(UNRELATED)['title'] == 'Unrelated local transcript'
    assert library.get(FIRST)['segments'][0]['text'] == 'Καλημέρα Bitcoin'
    # The duplicate-only restore must not execute even a protected-write trigger.
    with library._transaction() as db:
        db.execute(f'CREATE TRIGGER mutate_protected AFTER INSERT ON {table} BEGIN {mutation}; END')
    assert client.post('/api/library/restore', files={'file': ('backup.zip', archive)}).json() == {
        'ok': True, 'total': 3, 'imported': 0, 'already_present': 3}
    assert snapshot() == after
