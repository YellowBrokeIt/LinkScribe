"""A runtime alias changed after probing must not change the dispatch target."""
import os
import shutil
import subprocess

import pytest
import runtime_check as runtime


@pytest.mark.skipif(os.name == "nt", reason="POSIX symlink and executable fixtures")
@pytest.mark.parametrize("name,good,bad", [
    ("deno", "deno 2.3.0", "deno 2.2.9"),
    ("node", "v24.22.1", "v24.22.0"),
])
@pytest.mark.parametrize("directory_alias", [False, True])
def test_retargeted_runtime_alias_cannot_change_checked_binary(monkeypatch, tmp_path, name, good, bad, directory_alias):
    good_dir = tmp_path / "supported runtime"
    bad_dir = tmp_path / "older runtime"
    for directory, output in [(good_dir, good), (bad_dir, bad)]:
        directory.mkdir()
        binary = directory / name
        binary.write_text(f"#!/bin/sh\nprintf '%s\\n' '{output}'\n", encoding="utf-8")
        binary.chmod(0o755)
    alias = tmp_path / "active"
    if directory_alias:
        alias.symlink_to(good_dir, target_is_directory=True)
        executable = alias / name
        replacement = bad_dir
    else:
        alias.mkdir()
        executable = alias / name
        alias = executable
        alias.symlink_to(good_dir / name)
        replacement = bad_dir / name
    monkeypatch.setenv("PATH", str(executable.parent))
    assert shutil.which(name) == str(executable)
    options = runtime.yt_dlp_js_options()
    alias.unlink()
    alias.symlink_to(replacement, target_is_directory=directory_alias)
    assert subprocess.check_output([str(executable), "--version"], text=True).strip() == bad
    dispatched = options["js_runtimes"][name]["path"]
    assert subprocess.check_output([dispatched, "--version"], text=True).strip() == good
    assert dispatched == str(good_dir / name)
    assert runtime.yt_dlp_js_options() == {"js_runtimes": {}}
