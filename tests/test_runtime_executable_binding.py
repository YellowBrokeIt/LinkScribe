"""Check that runtime admission and downloader dispatch name the same binary."""
import os

import pytest
import runtime_check as runtime


@pytest.mark.parametrize("deno,node,chosen", [
    ((2, 3, 0), (24, 22, 1), "deno"),
    ((2, 2, 9), (24, 22, 1), "node"),
    (None, (22, 23, 4), "node"),
    (None, (26, 12, 1), "node"),
    ((2, 2, 9), (24, 22, 0), None),
    (None, (25, 99, 99), None),
    (None, None, None),
])
def test_options_bind_checked_executable(monkeypatch, tmp_path, deno, node, chosen):
    versions = {"deno": deno, "node": node}
    paths = {name: str(tmp_path / "runtime with spaces" / name) for name in versions}
    checked = []
    monkeypatch.setattr(runtime.shutil, "which", lambda name: paths[name])

    def version(name, executable):
        checked.append((name, executable))
        return versions[name]

    monkeypatch.setattr(runtime, "_version_output", version)
    expected = {} if chosen is None else {chosen: {"path": paths[chosen]}}
    assert runtime.yt_dlp_js_options() == {"js_runtimes": expected}
    assert checked == [("deno", paths["deno"])] + ([] if chosen == "deno" else [("node", paths["node"])])


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable fixtures")
@pytest.mark.parametrize("name,version", [("deno", "deno 2.3.0"), ("node", "v24.22.1")])
def test_real_relative_path_probe_survives_later_directory_change(monkeypatch, tmp_path, name, version):
    original = tmp_path / "original"
    replacement = tmp_path / "replacement"
    for directory, output in [(original, version), (replacement, "unreviewed fixture")]:
        binary = directory / "runtime bin" / name
        binary.parent.mkdir(parents=True)
        binary.write_text(f"#!/bin/sh\nprintf '%s\\n' '{output}'\n", encoding="utf-8")
        binary.chmod(0o755)
    monkeypatch.chdir(original)
    monkeypatch.setenv("PATH", "runtime bin")
    options = runtime.yt_dlp_js_options()
    monkeypatch.chdir(replacement)
    selected = options["js_runtimes"][name]["path"]
    assert selected == str(original / "runtime bin" / name)
    assert runtime._version_output(name, selected) is not None
    assert runtime._version_output(name, str(replacement / "runtime bin" / name)) is None


def test_diagnostic_report_does_not_expose_local_executable_path(monkeypatch, tmp_path):
    executable = str(tmp_path / "private installation" / "deno")
    monkeypatch.setattr(runtime.shutil, "which", lambda name: executable if name == "deno" else None)
    monkeypatch.setattr(runtime, "_version_output", lambda *_: (2, 3, 0))
    assert runtime.runtime_details() == {"runtime": "deno", "version": "2.3.0", "supported": True,
                                         "note": "Deno preferred", "detected": {"deno": "2.3.0"}}
