"""Start/reuse this installation's loopback server without opening another app."""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import argparse
import errno
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from typing import Callable

HOST = "127.0.0.1"
PORT = 8765
MAX_HEALTH_BYTES = 16 * 1024


class LauncherError(RuntimeError):
    pass


class LauncherCancelled(LauncherError):
    pass


def _check_cancelled(cancelled: Callable[[], bool] | None) -> None:
    if cancelled is not None and cancelled():
        raise LauncherCancelled("LinkScribe startup interrupted.")


def installation_id(root: Path) -> str:
    """An installation discriminator, not authentication or a secret."""
    return hashlib.sha256(os.fsencode(os.path.normcase(str(root.resolve())))).hexdigest()


def _unique_health_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate health response key")
        result[key] = value
    return result


def _reject_health_constant(value):
    raise ValueError(f"Invalid JSON health constant: {value}")


def probe(root: Path, *, port: int = PORT, timeout: float = 10) -> bool:
    """Return False only for a refused connection; reject an occupied wrong port.

    Use a direct loopback connection, with no proxy, redirect, or external
    request. A successful generic HTTP health check is not sufficient: the
    server must identify this exact installation, whose library is local to it.
    """
    deadline = time.monotonic() + timeout
    connection = http.client.HTTPConnection(HOST, port, timeout=timeout)
    watchdog = None
    problem = (f"Port {port} is occupied by a service that is not this LinkScribe "
               "installation, or its health check is unavailable. Stop the other "
               "service yourself before retrying; no service was stopped by LinkScribe.")
    try:
        try:
            connection.connect()
        except ConnectionRefusedError:
            return False
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LauncherError(problem)
        # Socket timeouts are idle timeouts. A peer can otherwise drip bytes
        # indefinitely while the startup lock remains held. Shut down only
        # this connection at the absolute deadline, even when http.client has
        # handed the socket's buffered reader to a closing HTTP/1.0 response.
        peer = connection.sock

        def expire():
            try:
                peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # The response may already have closed the socket.

        watchdog = threading.Timer(remaining, expire)
        watchdog.daemon = True
        watchdog.start()
        connection.request("GET", "/health", headers={"Accept": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise LauncherError(problem)
            if response.getheader("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                raise LauncherError(problem)
            # The actual FastAPI JSON response includes Content-Length. Reject
            # an unknown or excessive body rather than reading arbitrary data.
            # A Transfer-Encoding header overrides or conflicts with the
            # fixed-length framing. In particular, reading exactly count
            # decoded chunk bytes can accept an unterminated chunked reply.
            if response.getheader("Transfer-Encoding") is not None:
                raise LauncherError(problem)
            length = response.getheader("Content-Length", "")
            if not length.isascii() or not length.isdecimal() or len(length) > 5:
                raise LauncherError(problem)
            count = int(length)
            if not 0 < count <= MAX_HEALTH_BYTES:
                raise LauncherError(problem)
            body = response.read(count)
            if len(body) != count:
                raise LauncherError(problem)
        # Do not let permissive decoding silently choose the last identity
        # field, or accept a nonstandard JSON response as this installation.
        health = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_health_object,
                            parse_constant=_reject_health_constant)
        if (not isinstance(health, dict) or health.get("status") != "ok"
                or health.get("service") != "LinkScribe"
                or health.get("installation_id") != installation_id(root)):
            raise LauncherError(problem)
        if time.monotonic() >= deadline:
            raise LauncherError(problem)
        return True
    except (OSError, http.client.HTTPException, ValueError, RecursionError) as exc:
        raise LauncherError(problem) from exc
    finally:
        if watchdog is not None:
            watchdog.cancel()
        connection.close()
        if watchdog is not None:
            watchdog.join()


def _stop_owned_child(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@contextmanager
def _startup_lock(root: Path, *, timeout: float, cancelled: Callable[[], bool] | None = None):
    """Serialize cooperating launchers; the OS releases the lock on process exit."""
    try:
        handle = (root / ".startup.lock").open("a+b")
    except OSError as exc:
        raise LauncherError("Could not open the LinkScribe startup lock.") from exc
    with handle:
        deadline = time.monotonic() + timeout
        while True:
            _check_cancelled(cancelled)
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise LauncherError("Could not acquire the LinkScribe startup lock.") from exc
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LauncherError("Another LinkScribe launcher is still starting; retry shortly.") from exc
                time.sleep(min(0.1, remaining))
        # Closing this non-inherited handle releases the OS lock, even on failure.
        # Never unlink the lock file: another process may already have it open.
        yield


def ensure_server(root: Path, *, port: int = PORT, startup_timeout: float = 30,
                  foreground: bool = False, cancelled: Callable[[], bool] | None = None) -> subprocess.Popen | None:
    """Reuse our instance or start an owned child; never stop another service."""
    root = root.resolve()
    with _startup_lock(root, timeout=startup_timeout + 10, cancelled=cancelled):
        if os.path.lexists(root / ".venv" / ".linkscribe-offline-installing"):
            raise LauncherError("Offline installation was interrupted; rerun distribution/linux_bundle.py install before startup.")
        return _ensure_server_locked(root, port=port, startup_timeout=startup_timeout,
                                     foreground=foreground, cancelled=cancelled)


# Linux delivers SIGTERM when the creating launcher dies, including SIGKILL.
# Set this in the child before importing the server, not in a preexec_fn in
# the possibly threaded parent. The parent PID check closes the race where
# the launcher has already died before the child can arm the kernel signal.
_LINUX_FOREGROUND_BOOTSTRAP = """
import ctypes, os, signal, sys
parent = int(sys.argv[1])
libc = ctypes.CDLL(None, use_errno=True)
if libc.prctl(1, ctypes.c_ulong(signal.SIGTERM), ctypes.c_ulong(0),
              ctypes.c_ulong(0), ctypes.c_ulong(0)) != 0:
    raise OSError(ctypes.get_errno(), "Could not arm Linux parent-death signal")
if os.getppid() != parent:
    sys.exit(128 + signal.SIGTERM)
os.execv(sys.executable, [sys.executable, *sys.argv[2:]])
"""


def _server_command(port: int, *, foreground: bool) -> list[str]:
    command = [sys.executable, "-m", "uvicorn", "app:app", "--host", HOST, "--port", str(port)]
    if foreground and sys.platform == "linux":
        return [sys.executable, "-c", _LINUX_FOREGROUND_BOOTSTRAP, str(os.getpid()), *command[1:]]
    return command


def _ensure_server_locked(root: Path, *, port: int, startup_timeout: float,
                          foreground: bool = False, cancelled: Callable[[], bool] | None = None) -> subprocess.Popen | None:
    _check_cancelled(cancelled)
    existing = probe(root, port=port)
    _check_cancelled(cancelled)
    if existing:
        return None
    # Keep Linux foreground logs in the caller's terminal/redirected stream,
    # and keep that child in the caller's process group. Desktop launches
    # retain their detached child and server.log.
    log_hint = "server output" if foreground else "server.log"
    process = None
    ready = False
    try:
        try:
            with (nullcontext(None) if foreground else (root / "server.log").open("ab")) as log:
                _check_cancelled(cancelled)
                process = subprocess.Popen(
                    _server_command(port, foreground=foreground),
                    cwd=root, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=os.name != "nt" and not foreground,
                )
        except OSError as exc:
            raise LauncherError(f"Could not start LinkScribe; check the installation and {log_hint}.") from exc
        deadline = time.monotonic() + startup_timeout
        while time.monotonic() < deadline:
            _check_cancelled(cancelled)
            if process.poll() is not None:
                raise LauncherError(f"LinkScribe exited with code {process.returncode}; see {log_hint}.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            healthy = probe(root, port=port, timeout=min(10, remaining))
            _check_cancelled(cancelled)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            if healthy:
                # The health call can outlive our child. Another instance may
                # have won the port race; do not claim its response as proof
                # that the process we started is still running.
                if process.poll() is not None:
                    raise LauncherError(f"LinkScribe exited with code {process.returncode}; see {log_hint}.")
                ready = True
                return process
            time.sleep(min(0.25, remaining))
        raise LauncherError(f"LinkScribe did not become healthy; see {log_hint}.")
    finally:
        if process is not None and not ready:
            # Only the child created above is ours to terminate, even if a
            # concurrent launcher or unrelated service acquired the port.
            _stop_owned_child(process)


def open_browser(url: str) -> None:
    if sys.platform == "win32":
        try:
            os.startfile(url)
        except OSError:
            print(f"Could not start the browser. Open {url} manually.", file=sys.stderr)
        return
    # Keep the platform preference, but try another opener after a definite
    # launch failure. A running browser is not a failure; never stop it or
    # open a duplicate merely because it takes longer to initialize.
    names = ("open", "google-chrome", "xdg-open") if sys.platform == "darwin" else (
        "google-chrome", "xdg-open", "chromium", "chromium-browser", "firefox",
    )
    attempted = set()
    for name in names:
        browser = shutil.which(name)
        if not browser or browser in attempted:
            continue
        attempted.add(browser)
        try:
            child = subprocess.Popen([browser, url], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, start_new_session=True)
            if child.wait(timeout=0.25) == 0:
                return
        except subprocess.TimeoutExpired:
            return
        except OSError:
            continue
    if attempted:
        print(f"Could not start the browser. Open {url} manually.", file=sys.stderr)
    else:
        print(f"No desktop browser launcher was found. Open {url} manually.", file=sys.stderr)


def main(*, foreground: bool = False) -> int:
    root = Path(__file__).resolve().parent
    try:
        child = ensure_server(root)
    except LauncherError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        # Startup owns and reaps any unready child; do not touch reused servers.
        return 130
    url = f"http://{HOST}:{PORT}"
    try:
        print(f"LinkScribe is ready at {url}")
        open_browser(url)
        if foreground and child is not None:
            print("Press Ctrl+C to stop this LinkScribe server; see server.log for details.")
            return child.wait()
    except KeyboardInterrupt:
        if foreground and child is not None:
            # On Windows Ctrl+C also reaches the foreground server. Allow its
            # shutdown handlers to finish before falling back to termination.
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                _stop_owned_child(child)
        return 130
    return 0


def linux_foreground(root: Path, *, port: int = PORT) -> int:
    """Run the Linux shell entry point without opening a browser.

    Record termination requests rather than throwing from a signal handler
    during Popen. The owning scope can then reap a child even when startup is
    interrupted. A reused server is never ours to terminate.
    """
    requested = None

    def request_stop(signum, _frame):
        nonlocal requested
        if requested is None:
            requested = signum

    def cancelled():
        return requested is not None

    previous = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    child = None
    try:
        try:
            child = ensure_server(root, port=port, foreground=True, cancelled=cancelled)
            _check_cancelled(cancelled)
        except LauncherError as exc:
            if requested is not None:
                return 128 + requested
            print(str(exc), file=sys.stderr, flush=True)
            return 1
        print(f"LinkScribe is ready at http://{HOST}:{port}", flush=True)
        if child is None:
            print("Reusing the existing server; this launcher will not stop it.", flush=True)
            return 0
        print("Press Ctrl+C to stop this LinkScribe server.", flush=True)
        while requested is None:
            try:
                status = child.wait(timeout=0.25)
            except subprocess.TimeoutExpired:
                continue
            return (status if status >= 0 else 128 - status) if requested is None else 128 + requested
        return 128 + requested
    finally:
        try:
            if child is not None:
                _stop_owned_child(child)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--foreground-no-browser", action="store_true",
                        help="Run the owned Linux foreground server without opening a browser")
    args = parser.parse_args()
    if args.foreground_no_browser:
        raise SystemExit(linux_foreground(Path(__file__).resolve().parent))
    raise SystemExit(main(foreground=sys.platform == "win32"))
