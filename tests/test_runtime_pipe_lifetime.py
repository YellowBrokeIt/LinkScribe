"""A runtime probe must release its own reader and pipe on POSIX."""
import os
import signal
import sys
import threading
import time

import pytest
import runtime_check as runtime

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX pipe fixtures")


def executable(tmp_path, name, body):
    path = tmp_path / name
    path.write_text(f"#!{sys.executable} -S\nimport os, time\n" + body, encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.mark.parametrize("parent_exits", [True, False])
def test_inherited_pipe_released_at_deadline(tmp_path, parent_exits):
    pidfile = tmp_path / "child.pid"
    path = executable(tmp_path, "node", f"""pid = os.fork()
if pid == 0:
    time.sleep(20)
    os._exit(0)
with open({str(pidfile)!r}, 'w') as f:
    f.write(str(pid))
os.write(1, b'v24.22.1\\n')
{'os._exit(0)' if parent_exits else 'time.sleep(20)'}
""")
    before = set(threading.enumerate())
    started = time.monotonic()
    try:
        assert runtime._version_output("node", str(path)) is None
        assert time.monotonic() - started < 6
        # The detached process is still alive; its inherited pipe cannot keep
        # an application reader running after the probe has returned.
        os.kill(int(pidfile.read_text()), 0)
        assert not (set(threading.enumerate()) - before)
    finally:
        if pidfile.exists():
            try:
                os.kill(int(pidfile.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass
        for thread in set(threading.enumerate()) - before:
            thread.join(timeout=1)


@pytest.mark.parametrize("extra,accepted", [(0, True), (1, False)])
def test_exact_capture_boundary(tmp_path, extra, accepted):
    path = executable(tmp_path, "deno", f"""line = b'deno 2.3.0\\n'
output = line + b'x' * ({runtime.MAX_VERSION_OUTPUT + extra} - len(line))
while output:
    output = output[os.write(1, output):]
""")
    assert (runtime._version_output("deno", str(path)) == (2, 3, 0)) is accepted
