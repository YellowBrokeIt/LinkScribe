"""Bound staging by the already validated manifest record count."""
import hashlib
import json
import tempfile

import pytest
import library_backup as backup


@pytest.fixture
def observed(monkeypatch):
    calls = []

    def validate(record):
        calls.append(record)
        return (record['id'], record['text'])

    monkeypatch.setattr(backup, '_validated_record', validate)
    return calls


def records(n):
    return [{'id': str(i), 'text': 'Hello / Γεια σου'} for i in range(n)]


def document(items, version=2):
    return json.dumps({'format': backup.FORMAT, 'version': version, 'records': items},
                      ensure_ascii=False)


def staged_bytes(items):
    return b''.join(backup._encode((r['id'], r['text'])) + b'\n' for r in items)


@pytest.mark.parametrize('declared,actual', [(0, 1), (1, 2), (2, 10), (0, 1000)])
def test_extra_records_not_validated_or_staged(observed, declared, actual):
    items = records(actual)
    with tempfile.TemporaryFile(mode='w+b') as spool:
        with pytest.raises(backup.BackupError, match='manifest does not match'):
            backup._stage_restore_records(document(items), {'version': 2, 'records': declared}, spool)
        assert observed == items[:declared]
        spool.seek(0)
        assert spool.read() == staged_bytes(items[:declared])


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('n', [0, 1, 3])
def test_exact_count_unchanged(observed, version, n):
    items = records(n)
    with tempfile.TemporaryFile(mode='w+b') as spool:
        count, digest = backup._stage_restore_records(document(items, version),
                                                       {'version': version, 'records': n}, spool)
        spool.seek(0)
        assert spool.read() == staged_bytes(items)
    assert observed == items
    assert count == n and digest == hashlib.sha256(staged_bytes(items)).hexdigest()


def test_missing_records_still_rejected(observed):
    with tempfile.TemporaryFile(mode='w+b') as spool:
        with pytest.raises(backup.BackupError, match='manifest does not match'):
            backup._stage_restore_records(document(records(1)), {'version': 2, 'records': 2}, spool)
    assert observed == records(1)


def test_global_record_cap_retained(monkeypatch, observed):
    monkeypatch.setattr(backup, 'MAX_RECORDS', 1)
    with tempfile.TemporaryFile(mode='w+b') as spool:
        with pytest.raises(backup.BackupError, match='too many records'):
            backup._stage_restore_records(document(records(2)), {'version': 2, 'records': 2}, spool)
    assert observed == records(1)
