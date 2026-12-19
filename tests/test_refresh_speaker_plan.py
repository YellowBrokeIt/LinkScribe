import json
import pytest
from refresh_speaker_plan import digest, refresh


def fixture(tmp_path):
    (tmp_path / 'app.py').write_bytes(b'new')
    (tmp_path / 'stable.py').write_bytes(b'stable')
    plan = {'fixture': {'sha256': digest(b'audio')}, 'rss_limit_bytes': 6144,
            'source_files': [{'path': 'app.py', 'sha256': digest(b'old')},
                             {'path': 'stable.py', 'sha256': digest(b'stable')}]}
    return (json.dumps(plan, indent=2) + '\n').encode()


def test_exact_refresh_preserves_frozen_fields(tmp_path):
    raw = fixture(tmp_path)
    result, changes = refresh(raw, tmp_path, digest(raw), ['app.py'])
    assert result == raw.replace(digest(b'old').encode(), digest(b'new').encode())
    assert changes == {'app.py': (digest(b'old'), digest(b'new'))}
    assert refresh(result, tmp_path, digest(result), [])[0] == result


@pytest.mark.parametrize('allowed', [[], ['stable.py'], ['app.py', 'stable.py']])
def test_requires_explicit_exact_changed_paths(tmp_path, allowed):
    raw = fixture(tmp_path)
    with pytest.raises(ValueError, match='Unexpected source changes'):
        refresh(raw, tmp_path, digest(raw), allowed)


def test_rejects_stale_plan_lease(tmp_path):
    raw = fixture(tmp_path)
    with pytest.raises(ValueError, match='Plan identity changed'):
        refresh(raw, tmp_path, digest(raw + b' '), ['app.py'])


@pytest.mark.parametrize('name', ['../app.py', '/app.py', './app.py', 'a\\b', 'app.py'])
def test_rejects_bad_or_duplicate_binding(tmp_path, name):
    plan = json.loads(fixture(tmp_path))
    plan['source_files'].append({'path': name, 'sha256': digest(b'old')})
    raw = json.dumps(plan).encode()
    with pytest.raises(ValueError, match='Invalid source binding'):
        refresh(raw, tmp_path, digest(raw), ['app.py'])


def test_rejects_symlink(tmp_path):
    raw = fixture(tmp_path)
    (tmp_path / 'app.py').unlink()
    try:
        (tmp_path / 'app.py').symlink_to(tmp_path / 'stable.py')
    except (OSError, NotImplementedError):
        pytest.skip('Symlinks not available')
    with pytest.raises(ValueError, match='Unsafe source binding'):
        refresh(raw, tmp_path, digest(raw), ['app.py'])
