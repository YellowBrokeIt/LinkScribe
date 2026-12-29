"""Probe actual child output without assuming its locale matches Python's."""
import os

import pytest
import runtime_check as runtime


def _fixture(path, stdout, stderr, code=0):
    def octal(data):
        return "".join("\\%03o" % byte for byte in data)
    path.write_text(f"#!/bin/sh\nprintf '{octal(stdout)}'\nprintf '{octal(stderr)}' >&2\nexit {code}\n", encoding="ascii")
    path.chmod(0o755)


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable fixtures")
@pytest.mark.parametrize("name,stdout,stderr,code,expected", [
    ("node", b"v24.22.1\n", b"\xff\xfe warning\n", 0, (24, 22, 1)),
    ("deno", b"deno 2.3.0 (release, x86_64)\n\xff\n", b"", 0, (2, 3, 0)),
    ("node", b"v22.23.4\r\n", b"", 0, (22, 23, 4)),
    ("deno", b"deno 2.3.0 (release)\n", b"", 0, (2, 3, 0)),
    ("node", b"v24.22.1-rc.1\n", b"", 0, None),
    ("node", b"v24.22.1\xff\n", b"", 0, None),
    ("node", b"", b"v24.22.1\n", 0, None),
    ("node", b"v24.22.1\n", b"", 1, None),
    ("deno", b"\ndeno 2.3.0\n", b"", 0, None),
    ("node", "v２４.２２.１\n".encode(), b"", 0, None),
    ("node", b"v24.22.0\n", b"", 0, (24, 22, 0)),
    ("node", b"v25.99.99\n", b"", 0, (25, 99, 99)),
])
def test_actual_version_output(tmp_path, name, stdout, stderr, code, expected):
    binary = tmp_path / name
    _fixture(binary, stdout, stderr, code)
    assert runtime._version_output(name, str(binary)) == expected


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable fixtures")
@pytest.mark.parametrize("deno,node,chosen", [
    (b"deno 2.3.0\n", b"v24.22.1\n", "deno"),
    (b"deno 2.2.9\n", b"v24.22.1\n", "node"),
    (b"deno 2.2.9\n", b"v24.22.0\n", None),
    (b"deno 2.2.9\n", b"v25.99.99\n", None),
])
def test_dispatch_with_non_utf8_stderr(monkeypatch, tmp_path, deno, node, chosen):
    for name, output in [("deno", deno), ("node", node)]:
        binary = tmp_path / name
        _fixture(binary, output, b"\xff\n")
    monkeypatch.setenv("PATH", str(tmp_path))
    expected = {} if chosen is None else {chosen: {"path": str(tmp_path / chosen)}}
    assert runtime.yt_dlp_js_options() == {"js_runtimes": expected}
    assert runtime.runtime_details()["runtime"] == chosen
