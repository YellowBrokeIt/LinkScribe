"""A runtime version probe must not buffer arbitrary stdout in the app."""
import os
import sys
import time
import tracemalloc

import pytest
import runtime_check as runtime

pytestmark = pytest.mark.skipif(os.name == "nt", reason="POSIX executable fixtures")


def executable(tmp_path, name, body):
    path = tmp_path / name
    path.write_text(f"#!{sys.executable} -S\nimport os, time\n" + body, encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.mark.parametrize("name,line", [("deno", b"deno 2.3.0\n"), ("node", b"v24.22.1\n")])
def test_large_runtime_output_rejected_with_bounded_memory(tmp_path, name, line):
    path = executable(tmp_path, name, f"os.write(1, {line!r})\nfor _ in range(1024): os.write(1, b'x' * 32768)\n")
    tracemalloc.start()
    try:
        result = runtime._version_output(name, str(path))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert result is None, "oversized output cannot admit a runtime"
    assert peak < 2 * 1024 * 1024


def test_oversized_deno_output_does_not_preempt_node(tmp_path, monkeypatch):
    executable(tmp_path, "deno", "os.write(1, b'deno 2.3.0\\n' + b'x' * 70000)\n")
    node = tmp_path / "node"
    node.write_text("#!/bin/sh\nprintf 'v24.22.1\\n'\n")
    node.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert runtime.yt_dlp_js_options() == {"js_runtimes": {"node": {"path": str(node)}}}


def test_normal_multiline_deno_output_and_nonzero_exit(tmp_path):
    path = executable(tmp_path, "deno", "os.write(1, b'deno 2.3.0 (stable, release, x86_64)\\nv8 1.2.3\\ntypescript 5.8.0\\n')\n")
    assert runtime._version_output("deno", str(path)) == (2, 3, 0)
    path = executable(tmp_path, "deno", "os.write(1, b'deno 2.3.0\\n'); raise SystemExit(1)\n")
    assert runtime._version_output("deno", str(path)) is None


def test_timeout_after_valid_version_still_rejects(tmp_path):
    path = executable(tmp_path, "node", "os.write(1, b'v24.22.1\\n'); time.sleep(20)\n")
    before = time.monotonic()
    assert runtime._version_output("node", str(path)) is None
    assert time.monotonic() - before < 6
