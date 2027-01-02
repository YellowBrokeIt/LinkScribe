"""Choose a supported JavaScript runtime for yt-dlp.

Deno >=2.3 is the preferred runtime. Node.js is an explicit fallback only
when its release line has the December 2026 security fixes (or newer).
Unknown or end-of-life Node release lines are rejected rather than guessed safe.
See https://nodejs.org/en/blog/vulnerability/december-2026-security-releases
and https://nodejs.org/en/blog/vulnerability/december-2026-json-parse-vulnerability
"""
from __future__ import annotations

import os
import re
import selectors
import shutil
import signal
import subprocess
import threading
import time
from typing import Any

# Minimum *security-patched* versions for the supported release lines.
# Update this mapping when new Node.js major lines are formally supported.
MINIMUM_PATCHED_NODE: dict[int, tuple[int, int, int]] = {
    22: (22, 24, 0),
    24: (24, 24, 0),
    26: (26, 15, 1),  # December 17 critical JSON.parse fix
}
MINIMUM_DENO = (2, 3, 0)
NODE_ADVISORY = "https://nodejs.org/en/blog/vulnerability/december-2026-security-releases"
NODE_26_ADVISORY = "https://nodejs.org/en/blog/vulnerability/december-2026-json-parse-vulnerability"


MAX_VERSION_OUTPUT = 64 * 1024


def _bounded_version_stdout(executable: str) -> bytes | None:
    """Capture at most 64 KiB, under the existing four-second deadline."""
    deadline = time.monotonic() + 4
    process = subprocess.Popen([executable, "--version"], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, bufsize=0,
                               **({"start_new_session": True} if os.name == "posix" else {}))
    if os.name == "posix":
        # POSIX pipes can be polled without a reader thread. A descendant
        # retaining stdout cannot keep our descriptor or a thread alive.
        # Isolate the probe so failed wrappers cannot leave live children.
        waited = False
        try:
            with process.stdout as stream, selectors.DefaultSelector() as selector:
                os.set_blocking(stream.fileno(), False)
                selector.register(stream, selectors.EVENT_READ)
                output = bytearray()
                while len(output) <= MAX_VERSION_OUTPUT:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        return None
                    try:
                        chunk = os.read(stream.fileno(), min(8192, MAX_VERSION_OUTPUT + 1 - len(output)))
                    except BlockingIOError:
                        continue
                    if not chunk:
                        if hasattr(os, "waitid") and hasattr(os, "WNOWAIT"):
                            # Observe exit without reaping: children that redirected
                            # stdout can still be alive after the pipe reaches EOF.
                            # Keep the leader PID reserved until group cleanup.
                            while True:
                                result = os.waitid(os.P_PID, process.pid,
                                                   os.WEXITED | os.WNOHANG | os.WNOWAIT)
                                if result is not None:
                                    status = (result.si_status if result.si_code == os.CLD_EXITED
                                              else -1)
                                    break
                                remaining = deadline - time.monotonic()
                                if remaining <= 0:
                                    return None
                                time.sleep(min(.01, remaining))
                        else:
                            status = process.wait(timeout=max(0, deadline - time.monotonic()))
                            waited = True
                        if status != 0:
                            return None
                        return bytes(output)
                    output.extend(chunk)
                return None
        finally:
            if not waited:
                # Do not poll/reap the leader before group cleanup: even an
                # exited wrapper may have descendants holding the pipe.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait()

    complete = threading.Event()
    captured: list[bytes] = []

    def read_output() -> None:
        # The reader owns the pipe, including on timeout. A broken launcher
        # that leaves a descendant holding stdout cannot block the caller.
        try:
            with process.stdout as stream:
                output = bytearray()
                while len(output) <= MAX_VERSION_OUTPUT:
                    chunk = stream.read(min(8192, MAX_VERSION_OUTPUT + 1 - len(output)))
                    if not chunk:
                        captured.append(bytes(output))
                        return
                    output.extend(chunk)
        except OSError:
            pass
        finally:
            complete.set()

    reader = threading.Thread(target=read_output, daemon=True)
    try:
        reader.start()
        if not complete.wait(max(0, deadline - time.monotonic())) or not captured:
            return None
        if process.wait(timeout=max(0, deadline - time.monotonic())) != 0:
            return None
        return captured[0]
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()


def _executable_identity(executable: str) -> tuple:
    """Detect ordinary replacements/rewrites without reading the whole binary."""
    def fingerprint(info):
        # Do not include atime: executing the file can legitimately change it.
        return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
                info.st_mtime_ns, info.st_ctime_ns)
    return (fingerprint(os.lstat(executable)), fingerprint(os.stat(executable)))


def _version_output(runtime: str, executable: str) -> tuple[int, int, int] | None:
    """Read a runtime's version without invoking a shell or arbitrary script."""
    try:
        before = _executable_identity(executable)
        stdout = _bounded_version_stdout(executable)
        # A concurrent runtime update may have replaced the probed binary.
        # Do not use its old version to authorize the new path. This is a
        # metadata check, not an atomic guarantee about later execution.
        if stdout is None or before != _executable_identity(executable):
            return None
        # Version identifiers are ASCII. Unrelated localized stderr or later
        # stdout lines must not cause decoding of the valid first version line to fail.
        if runtime == "deno":
            # Require a complete canonical version line, including only the
            # recognized stable/LTS release metadata when present.
            newline = stdout.find(b"\n")
            first = (stdout[:newline] if newline >= 0 else stdout).removesuffix(b"\r")
            match = re.fullmatch(
                rb"deno (0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
                rb"(?: \((?:(?:stable|lts), )?release(?:, [A-Za-z0-9_.-]+)*\))?", first)
        else:
            # Node prints a bare stable SemVer. A suffix, leading zero, or
            # embedded carriage return must not establish security-patch status.
            newline = stdout.find(b"\n")
            first = (stdout[:newline] if newline >= 0 else stdout).removesuffix(b"\r")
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
                    f"See {NODE_ADVISORY} and {NODE_26_ADVISORY}",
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
