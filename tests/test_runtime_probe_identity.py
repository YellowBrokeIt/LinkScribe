"""Detect an executable replaced while its version is being probed."""
import os
import sys

import pytest
import runtime_check as runtime

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX executable fixtures")


def executable(path, body):
    path.write_text(f"#!{sys.executable} -S\n" + body, encoding="utf-8")
    path.chmod(0o700)


@pytest.mark.parametrize("name,good,bad", [("deno", "deno 2.3.0", "deno 2.2.9"),
                                             ("node", "v24.24.0", "v24.22.0")])
@pytest.mark.parametrize("change", ["replace", "rewrite", "remove"])
def test_version_probe_rejects_changed_file(tmp_path, name, good, bad, change):
    binary = tmp_path / name
    other = tmp_path / "replacement"
    executable(other, f"print({bad!r})\n")
    action = {
        "replace": f"os.replace({str(other)!r}, __file__)",
        "rewrite": f"open(__file__, 'wb').write(open({str(other)!r}, 'rb').read())",
        "remove": "os.unlink(__file__)",
    }[change]
    executable(binary, f"import os\n{action}\nprint({good!r})\n")
    assert runtime._version_output(name, str(binary)) is None
    if change != "remove":
        assert runtime._version_output(name, str(binary)) == ((2, 2, 9) if name == "deno" else (24, 22, 0))
    else:
        assert not binary.exists()


def test_changed_deno_does_not_preempt_supported_node(tmp_path, monkeypatch):
    deno, node = tmp_path / "deno", tmp_path / "node"
    replacement = tmp_path / "replacement"
    executable(replacement, "print('deno 2.2.9')\n")
    executable(deno, f"import os\nos.replace({str(replacement)!r}, __file__)\nprint('deno 2.3.0')\n")
    executable(node, "print('v24.24.0')\n")
    monkeypatch.setenv("PATH", str(tmp_path))
    assert runtime.yt_dlp_js_options() == {"js_runtimes": {"node": {"path": str(node)}}}


def test_unchanged_runtime_remains_usable(tmp_path, monkeypatch):
    deno = tmp_path / "deno"
    executable(deno, "print('deno 2.3.0')\n")
    monkeypatch.setenv("PATH", str(tmp_path))
    assert runtime.yt_dlp_js_options() == {"js_runtimes": {"deno": {"path": str(deno)}}}
