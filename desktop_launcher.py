"""Start/reuse this installation's loopback server without opening another app."""
from __future__ import annotations

from contextlib import contextmanager
import errno
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time

HOST = "127.0.0.1"
PORT = 8765
MAX_HEALTH_BYTES = 16 * 1024


class LauncherError(RuntimeError):
    pass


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
def _startup_lock(root: Path, *, timeout: float):
    """Serialize cooperating launchers; the OS releases the lock on process exit."""
    try:
        handle = (root / ".startup.lock").open("a+b")
    except OSError as exc:
        raise LauncherError("Could not open the LinkScribe startup lock.") from exc
    with handle:
        deadline = time.monotonic() + timeout
        while True:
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


def ensure_server(root: Path, *, port: int = PORT, startup_timeout: float = 30) -> subprocess.Popen | None:
    """Reuse our instance or start a detached child; never stop another service."""
    root = root.resolve()
    with _startup_lock(root, timeout=startup_timeout + 10):
        return _ensure_server_locked(root, port=port, startup_timeout=startup_timeout)


def _ensure_server_locked(root: Path, *, port: int, startup_timeout: float) -> subprocess.Popen | None:
    if probe(root, port=port):
        return None
    try:
        with (root / "server.log").open("ab") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app:app", "--host", HOST, "--port", str(port)],
                cwd=root, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=os.name != "nt",
            )
    except OSError as exc:
        raise LauncherError("Could not start LinkScribe; check the installation and server.log.") from exc
    ready = False
    try:
        deadline = time.monotonic() + startup_timeout
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise LauncherError(f"LinkScribe exited with code {process.returncode}; see server.log.")
            if probe(root, port=port, timeout=min(10, max(0.1, deadline - time.monotonic()))):
                ready = True
                return process
            time.sleep(0.25)
        raise LauncherError("LinkScribe did not become healthy; see server.log.")
    finally:
        if not ready:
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
    names = ("open", "google-chrome", "xdg-open") if sys.platform == "darwin" else ("google-chrome", "xdg-open")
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
    url = f"http://{HOST}:{PORT}"
    print(f"LinkScribe is ready at {url}")
    try:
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


if __name__ == "__main__":
    raise SystemExit(main(foreground=sys.platform == "win32"))
