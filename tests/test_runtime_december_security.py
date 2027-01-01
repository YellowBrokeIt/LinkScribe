"""December 2026 Node security floors and actual version-probe dispatch."""
import os
import pytest
import runtime_check as runtime


@pytest.mark.parametrize("version,admitted", [
    ((22, 23, 4), False), ((22, 23, 99), False), ((22, 24, 0), True), ((22, 24, 1), True),
    ((24, 22, 1), False), ((24, 23, 99), False), ((24, 24, 0), True), ((24, 25, 0), True),
    ((26, 12, 1), False), ((26, 14, 99), False), ((26, 15, 0), False), ((26, 15, 1), True),
    ((26, 15, 2), True), ((20, 99, 99), False), ((25, 99, 99), False), ((27, 0, 0), False),
])
def test_security_floor(version, admitted):
    assert runtime.node_version_supported(version) is admitted


@pytest.mark.skipif(os.name != "posix", reason="POSIX executable fixtures")
@pytest.mark.parametrize("node,deno,chosen", [
    ("22.23.4", None, None), ("22.24.0", None, "node"),
    ("24.22.1", "2.2.9", None), ("24.24.0", "2.2.9", "node"),
    ("26.15.0", None, None), ("26.15.1", None, "node"),
    ("26.15.0", "2.3.0", "deno"), ("24.24.0", "2.3.0", "deno"),
])
def test_probe_and_dispatch(monkeypatch, tmp_path, node, deno, chosen):
    for name, line in (("node", "v" + node), ("deno", "deno " + deno if deno else None)):
        if line is None:
            continue
        binary = tmp_path / name
        binary.write_text(f"#!/bin/sh\nprintf '%s\\n' '{line}'\n", encoding="ascii")
        binary.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    details = runtime.runtime_details()
    assert details["runtime"] == chosen
    assert details["supported"] is (chosen is not None)
    assert runtime.yt_dlp_js_options() == {"js_runtimes": {} if chosen is None else {
        chosen: {"path": os.path.realpath(tmp_path / chosen)}
    }}
    if chosen is None:
        assert details["detected"]["node"] == node
        for floor in ("22.24.0", "24.24.0", "26.15.1"):
            assert floor in details["note"]
        assert "december-2026-security-releases" in details["note"]
        assert "december-2026-json-parse-vulnerability" in details["note"]
