"""An optional package must not execute while checking its installation."""
import importlib
import json
import sys

import pytest
from fastapi.testclient import TestClient

import app
import diagnostics


@pytest.fixture
def isolated_pyannote(monkeypatch, tmp_path):
    # Use real import discovery, not a fake find_spec response. Ensure an
    # installed package elsewhere on sys.path cannot satisfy a missing child.
    for key in list(sys.modules):
        if key == 'pyannote' or key.startswith('pyannote.'):
            monkeypatch.delitem(sys.modules, key, raising=False)
    package = tmp_path / 'pyannote'
    package.mkdir()
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(diagnostics, 'local_ollama_json', lambda *_a, **_kw: {'models': []})
    monkeypatch.setattr(diagnostics, 'runtime_details', lambda: {'supported': True})
    monkeypatch.setenv('LINKSCRIBE_SPEAKER_BACKEND', 'pyannote')
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.setenv('HF_TOKEN', 'fixture-secret-not-for-display')
    yield package
    for key in list(sys.modules):
        if key == 'pyannote' or key.startswith('pyannote.'):
            sys.modules.pop(key, None)
    importlib.invalidate_caches()


@pytest.mark.parametrize('failure', ['RuntimeError', 'OSError'])
def test_broken_optional_parent_does_not_break_diagnostics(isolated_pyannote, failure):
    package = isolated_pyannote
    sentinel = package / 'executed'
    (package / '__init__.py').write_text(
        f'from pathlib import Path\nPath({str(sentinel)!r}).touch()\nraise {failure}("broken optional backend")\n',
        encoding='utf-8')
    response = TestClient(app.app, raise_server_exceptions=False).get('/api/diagnostics')
    assert response.status_code == 200
    result = response.json()
    assert result['ollama']['available']
    assert result['libraries']['pyannote'] is False
    assert result['speakers_configured'] is False
    assert result['speakers']['inference_verified'] is False
    assert 'fixture-secret-not-for-display' not in response.text
    assert not sentinel.exists()
    assert 'pyannote' not in sys.modules


@pytest.mark.parametrize('layout', ['package', 'module', 'namespace'])
def test_audio_package_discovered_without_importing_parent_or_child(isolated_pyannote, layout):
    package = isolated_pyannote
    sentinel = package / 'executed'
    (package / '__init__.py').write_text(
        f'from pathlib import Path\nPath({str(sentinel)!r}).touch()\n', encoding='utf-8')
    if layout == 'module':
        (package / 'audio.py').write_text('raise RuntimeError("must not execute")\n', encoding='utf-8')
    else:
        child = package / 'audio'
        child.mkdir()
        if layout == 'package':
            (child / '__init__.py').write_text('raise RuntimeError("must not execute")\n', encoding='utf-8')
    result = diagnostics.report()
    assert result['libraries']['pyannote'] is (layout != 'namespace')
    assert result['speakers']['inference_verified'] is False
    assert 'fixture-secret-not-for-display' not in json.dumps(result)
    assert not sentinel.exists()
    assert not any(key == 'pyannote' or key.startswith('pyannote.') for key in sys.modules)


def test_non_package_parent_does_not_count_as_audio_backend(isolated_pyannote):
    package = isolated_pyannote
    package.rmdir()
    (package.parent / 'pyannote.py').write_text('raise RuntimeError("must not execute")\n', encoding='utf-8')
    assert diagnostics._module_available('pyannote.audio') is False
    assert 'pyannote' not in sys.modules


def test_top_level_namespace_parent_is_discovered_without_import(isolated_pyannote, monkeypatch):
    package = isolated_pyannote
    (package / 'audio').mkdir()
    (package / 'audio' / '__init__.py').write_text('raise RuntimeError("must not execute")', encoding='utf-8')
    # Namespace packages can be shadowed by a regular installed package
    # elsewhere; isolate just this discovery call from the host installation.
    monkeypatch.setattr(sys, 'path', [str(package.parent)])
    assert diagnostics._module_available('pyannote.audio') is True
    assert 'pyannote' not in sys.modules
