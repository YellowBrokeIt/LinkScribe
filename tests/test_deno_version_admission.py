"""Exercise the runtime decision with real executable version responses."""
import os

import pytest
import runtime_check as runtime


def executable(path, output):
    octal = ''.join('\\%03o' % byte for byte in output)
    path.write_text(f"#!/bin/sh\nprintf '{octal}'\n", encoding='ascii')
    path.chmod(0o755)


@pytest.mark.skipif(os.name == 'nt', reason='POSIX executable fixtures')
@pytest.mark.parametrize('output,expected', [
    (b'deno 2.3.0\n', (2, 3, 0)),
    (b'deno 2.3.0 (release, x86_64)\n\xff\n', (2, 3, 0)),
    (b'deno 2.9.10 (stable, release, x86_64-unknown-linux-gnu)\r\n', (2, 9, 10)),
    (b'deno 2.9.10 (lts, release, aarch64-apple-darwin)\n', (2, 9, 10)),
    (b'deno 2.3.0 (release)\n', (2, 3, 0)),
    (b'deno 2.2.9\n', (2, 2, 9)),
    (b'deno 02.3.0\n', None),
    (b'deno 2.03.0\n', None),
    (b'deno 2.3.00\n', None),
    (b'deno 2.3.0\rdeno 1.0.0\n', None),
    (b'deno 2.3.0 arbitrary trailing text\n', None),
    (b'deno 2.3.0 (canary, release, x86_64)\n', None),
    (b'deno 2.3.0 (rc, release, x86_64)\n', None),
    (b'deno 2.3.0-rc.1\n', None),
    (b'deno 2.3.0 (stable, release, x86_64) extra\n', None),
])
def test_actual_deno_version(tmp_path, output, expected):
    binary = tmp_path / 'deno'
    executable(binary, output)
    assert runtime._version_output('deno', str(binary)) == expected


@pytest.mark.skipif(os.name == 'nt', reason='POSIX executable fixtures')
@pytest.mark.parametrize('node,expected', [(b'v24.24.0\n', 'node'), (b'v24.23.9\n', None),
                                                   (b'v24.22.1\n', None), (b'v24.22.0\n', None)])
def test_malformed_deno_does_not_preempt_node(tmp_path, monkeypatch, node, expected):
    executable(tmp_path / 'deno', b'deno 02.3.0\n')
    executable(tmp_path / 'node', node)
    monkeypatch.setenv('PATH', str(tmp_path))
    details = runtime.runtime_details()
    assert details['runtime'] == expected
    assert details['detected']['deno'] == 'unreadable version'
    options = {} if expected is None else {'node': {'path': str(tmp_path / 'node')}}
    assert runtime.yt_dlp_js_options() == {'js_runtimes': options}
