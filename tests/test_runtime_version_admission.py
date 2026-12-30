"""Only an unambiguous canonical Node version may establish patch status."""
import os

import pytest
import runtime_check as runtime


def executable(tmp_path, output):
    path = tmp_path / 'node'
    octal = ''.join('\\%03o' % byte for byte in output)
    path.write_text(f"#!/bin/sh\nprintf '{octal}'\n", encoding='ascii')
    path.chmod(0o755)
    return path


@pytest.mark.skipif(os.name == 'nt', reason='POSIX executable fixtures')
@pytest.mark.parametrize('output', [
    b'v24.22.1 (unpatched development build)\n',
    b'v24.22.1 beta\n',
    b'v24.22.1\t-nightly\n',
    b'v024.22.1\n',
    b'v24.022.1\n',
    b'v24.22.001\n',
    b'v24.22.1\rv24.0.0\n',
    b'v24.22.1\x0bnot a version\n',
])
def test_ambiguous_node_version_never_permitted(monkeypatch, tmp_path, output):
    node = executable(tmp_path, output)
    monkeypatch.setenv('PATH', str(tmp_path))
    assert runtime._version_output('node', str(node)) is None
    assert runtime.yt_dlp_js_options() == {'js_runtimes': {}}
    assert runtime.runtime_details()['detected']['node'] == 'unreadable version'


@pytest.mark.skipif(os.name == 'nt', reason='POSIX executable fixtures')
@pytest.mark.parametrize('output,expected', [
    (b'v24.22.1\n', (24, 22, 1)),
    (b'v22.23.4\r\n', (22, 23, 4)),
    (b'v26.12.1', (26, 12, 1)),
    (b'v24.22.1\n\xff diagnostic\n', (24, 22, 1)),
    (b'v24.22.0\n', (24, 22, 0)),
    (b'v25.99.99\n', (25, 99, 99)),
])
def test_canonical_node_version_still_obeys_existing_minimum(monkeypatch, tmp_path, output, expected):
    node = executable(tmp_path, output)
    monkeypatch.setenv('PATH', str(tmp_path))
    assert runtime._version_output('node', str(node)) == expected
    allowed = runtime.node_version_supported(expected)
    assert runtime.yt_dlp_js_options() == {'js_runtimes': {'node': {'path': str(node)}} if allowed else {}}
