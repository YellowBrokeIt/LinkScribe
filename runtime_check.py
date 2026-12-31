"""Choose a supported JavaScript runtime for yt-dlp.

Deno >=2.3 is the preferred runtime. Node.js is an explicit fallback only
when its release line has the October 21, 2026 security fixes (or newer).
Unknown or end-of-life Node release lines are rejected rather than guessed safe.
See https://nodejs.org/en/blog/vulnerability/october-2026-security-releases
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from typing import Any

# Minimum *security-patched* versions for the supported release lines.
# Update this mapping when new Node.js major lines are formally supported.
MINIMUM_PATCHED_NODE: dict[int, tuple[int, int, int]] = {
    22: (22, 23, 4),
    24: (24, 22, 1),
    26: (26, 12, 1),
}
MINIMUM_DENO = (2, 3, 0)
NODE_ADVISORY = "https://nodejs.org/en/blog/vulnerability/october-2026-security-releases"


def _version_output(runtime: str, executable: str) -> tuple[int, int, int] | None:
    """Read a runtime's version without invoking a shell or arbitrary script."""
    try:
        result = subprocess.run(
            [executable, "--version"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            check=False, timeout=4,
        )
        if result.returncode != 0:
            return None
        # Version identifiers are ASCII. Unrelated localized stderr or later
        # stdout lines must not cause decoding of the valid first version line to fail.
        if runtime == "deno":
            # Require a complete canonical version line, including only the
            # recognized stable/LTS release metadata when present.
            newline = result.stdout.find(b"\n")
            first = (result.stdout[:newline] if newline >= 0 else result.stdout).removesuffix(b"\r")
            match = re.fullmatch(
                rb"deno (0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
                rb"(?: \((?:(?:stable|lts), )?release(?:, [A-Za-z0-9_.-]+)*\))?", first)
        else:
            # Node prints a bare stable SemVer. A suffix, leading zero, or
            # embedded carriage return must not establish security-patch status.
            newline = result.stdout.find(b"\n")
            first = (result.stdout[:newline] if newline >= 0 else result.stdout).removesuffix(b"\r")
            match = re.fullmatch(rb"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", first)
        return tuple(map(int, match.groups())) if match else None
    except (OSError, subprocess.TimeoutExpired, IndexError, ValueError, TypeError):
        return None


def node_version_supported(version: tuple[int, int, int]) -> bool:
    """Reject vulnerable, EOL and unreviewed Node.js releases."""
    minimum = MINIMUM_PATCHED_NODE.get(version[0])
    return minimum is not None and version >= minimum


def _runtime_selection() -> tuple[dict[str, Any], str | None]:
    """Return the public diagnostic and the exact executable checked for dispatch."""
    detected: dict[str, str] = {}
    for name in ("deno", "node"):
        executable = shutil.which(name)
        if executable is None:
            continue
        # Resolve relative PATH entries and symlink aliases before probing,
        # so a later alias switch cannot select an unchecked runtime.
        executable = os.path.realpath(executable)
        version = _version_output(name, executable)
        detected[name] = ".".join(map(str, version)) if version is not None else "unreadable version"
        supported = (version is not None and
                     ((name == "deno" and version >= MINIMUM_DENO) or
                      (name == "node" and node_version_supported(version))))
        if supported:
            return {"runtime": name, "version": detected[name], "supported": True,
                    "note": "Deno preferred" if name == "deno" else "Node.js security-patched fallback",
                    "detected": detected}, executable
    requirements = ", ".join(f"Node.js {'.'.join(map(str, v))}+ ({major}.x)" for major, v in MINIMUM_PATCHED_NODE.items())
    return {"runtime": None, "version": None, "supported": False,
            "note": f"Install Deno 2.3+ (recommended) or a security-patched Node.js: {requirements}. "
                    f"See {NODE_ADVISORY}",
            "detected": detected}, None


def runtime_details() -> dict[str, Any]:
    """Report runtime availability without exposing local executable paths."""
    details, _ = _runtime_selection()
    return details


def yt_dlp_js_options() -> dict[str, Any]:
    """Permit a checked runtime and disable defaults when none is supported."""
    chosen, executable = _runtime_selection()
    if executable is not None:
        return {"js_runtimes": {chosen["runtime"]: {"path": executable}}}
    # Never allow the downloader to discover an unchecked default runtime.
    return {"js_runtimes": {}}
