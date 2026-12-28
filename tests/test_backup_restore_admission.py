"""A restore must never count a skipped new transcript as an existing one."""

import pytest

import library
import library_backup as backup


IDS = ('a' * 32, 'b' * 32, 'c' * 32)


def save(identifier, title):
    segments = [{'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα Bitcoin', 'speaker': 'Ομιλητής 1'}]
    library.save(identifier, 'uploaded:clip.wav', title, 'el', 'whisper', segments,
                 {'en': [dict(segments[0], text='Good morning Bitcoin')]},
                 {'summary': 'Καλημέρα', 'key_points': ['Bitcoin'],
                  'chapters': [{'start': 0.0, 'title': 'Αρχή'}]})


def snapshot():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute('SELECT * FROM transcripts ORDER BY id')]


@pytest.fixture
def archive(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'source.db')
    save(IDS[0], 'Πρώτο')
    save(IDS[1], 'Δεύτερο')
    data, count = backup.make_backup()
    assert count == 2
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'target.db')
    save(IDS[2], 'Existing unrelated')
    return data


@pytest.mark.parametrize('action', ['ignore', 'delete'])
def test_destination_silent_rejection_is_atomic(archive, action):
    with library._transaction() as db:
        db.execute('CREATE TABLE restore_audit (id TEXT)')
        db.execute('CREATE TRIGGER audit_insert AFTER INSERT ON transcripts '
                   'BEGIN INSERT INTO restore_audit VALUES (NEW.id); END')
        if action == 'ignore':
            db.execute(f"""CREATE TRIGGER reject_second BEFORE INSERT ON transcripts
                       WHEN NEW.id = '{IDS[1]}' BEGIN SELECT RAISE(IGNORE); END""")
        else:
            db.execute(f"""CREATE TRIGGER reject_second AFTER INSERT ON transcripts
                       WHEN NEW.id = '{IDS[1]}' BEGIN DELETE FROM transcripts WHERE id=NEW.id; END""")
    before = snapshot()
    with pytest.raises(backup.BackupInconsistent, match='No records were changed'):
        backup.restore_backup(archive)
    assert snapshot() == before
    with library._transaction() as db:
        assert db.execute('SELECT count(*) FROM restore_audit').fetchone()[0] == 0
        db.execute('DROP TRIGGER reject_second')
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 2, 'already_present': 0}
    assert len(snapshot()) == 3


def test_duplicate_never_fires_insert_trigger(archive):
    save(IDS[0], 'My local edit')
    existing = library.get(IDS[0])
    with library._transaction() as db:
        db.execute(f"""CREATE TRIGGER reject_existing BEFORE INSERT ON transcripts
                   WHEN NEW.id = '{IDS[0]}' BEGIN SELECT RAISE(ABORT, 'unexpected duplicate insert'); END""")
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 1, 'already_present': 1}
    assert library.get(IDS[0]) == existing
    assert library.get(IDS[1])['title'] == 'Δεύτερο'
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 0, 'already_present': 2}


def test_existing_edit_and_normal_audit_trigger(archive):
    save(IDS[0], 'My local edit')
    existing = library.get(IDS[0])
    with library._transaction() as db:
        db.execute('CREATE TABLE restore_audit (id TEXT)')
        db.execute('CREATE TRIGGER audit_insert AFTER INSERT ON transcripts '
                   'BEGIN INSERT INTO restore_audit VALUES (NEW.id); END')
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 1, 'already_present': 1}
    assert library.get(IDS[0]) == existing
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 0, 'already_present': 2}
    with library._transaction() as db:
        assert [row[0] for row in db.execute('SELECT id FROM restore_audit')] == [IDS[1]]


def test_concurrent_restore_counts_each_identity_once(archive):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    barrier = Barrier(2)

    def restore():
        barrier.wait(timeout=5)
        return backup.restore_backup(archive)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(restore), pool.submit(restore)
        results = [first.result(timeout=15), second.result(timeout=15)]
    assert sorted(result['imported'] for result in results) == [0, 2]
    assert sorted(result['already_present'] for result in results) == [0, 2]
    assert len(snapshot()) == 3
