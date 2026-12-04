"""Linux-only bounded, owned-process-group supervisor for summary model QA."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time

RSS_LIMIT = 6 * 1024**3
DEADLINE = 1800.0


def sample(pgid):
    """Return live group members and summed resident bytes; include the monitor."""
    members = {}
    monitor_rss = None
    page = os.sysconf('SC_PAGE_SIZE')
    for path in Path('/proc').iterdir():
        if not path.name.isdecimal():
            continue
        try:
            fields = (path / 'stat').read_text().rsplit(')', 1)[1].split()
        except (FileNotFoundError, ProcessLookupError):
            continue
        pid = int(path.name)
        rss = int(fields[21]) * page
        if pid == os.getpid():
            monitor_rss = rss
        if int(fields[2]) == pgid and fields[0] != 'Z':
            members[pid] = rss
    if monitor_rss is None:
        raise RuntimeError('Monitor RSS unavailable')
    return members, sum(members.values()) + monitor_rss


def stop_group(pgid):
    for sig, grace in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0)):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return
        until = time.monotonic() + grace
        while time.monotonic() < until:
            if not sample(pgid)[0]:
                return
            time.sleep(0.05)
    if sample(pgid)[0]:
        raise RuntimeError('Owned process group still has live members')


def run_bounded(command, report_path, *, rss_limit=RSS_LIMIT, deadline=DEADLINE, interval=0.2):
    """Run once; fail on deadline, sampled RSS excess, child failure or leaked members."""
    report_path = Path(report_path)
    if report_path.exists():
        raise FileExistsError(report_path)
    if not command or min(rss_limit, deadline, interval) <= 0:
        raise ValueError('Invalid command or resource limit')
    original_cpus = os.sched_getaffinity(0)
    cpus = set(sorted(original_cpus)[:4])
    report = {'status': 'starting', 'rss_limit_bytes': rss_limit, 'deadline_seconds': deadline,
              'cpu_affinity': sorted(cpus), 'sample_interval_seconds': interval,
              'samples': 0, 'peak_rss_bytes': 0, 'exit_code': None, 'cleanup_complete': False,
              'scope': 'sampled summed owned-group RSS plus monitor; not whole-machine or kernel-enforced'}
    start = time.monotonic()
    child = None
    try:
        os.sched_setaffinity(0, cpus)
        child = subprocess.Popen(command, start_new_session=True)
        while True:
            members, rss = sample(child.pid)
            report['samples'] += 1
            report['peak_rss_bytes'] = max(report['peak_rss_bytes'], rss)
            for pid in members:
                try:
                    if not os.sched_getaffinity(pid) <= cpus:
                        raise RuntimeError('Owned process expanded CPU affinity')
                except ProcessLookupError:
                    pass
            code = child.poll()
            if rss > rss_limit:
                report['status'] = 'rss_limit'
                break
            if time.monotonic() - start > deadline:
                report['status'] = 'deadline'
                break
            if code is not None:
                # sample again after reaping: a lingering daemon is not success.
                remaining, _ = sample(child.pid)
                report['status'] = 'leaked_process' if remaining else ('completed' if code == 0 else 'child_failure')
                break
            time.sleep(interval)
    except BaseException as exc:
        report['status'] = 'supervisor_error'
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        try:
            if child is not None:
                stop_group(child.pid)
                report['exit_code'] = child.wait(timeout=3)
                report['cleanup_complete'] = not sample(child.pid)[0]
            else:
                report['cleanup_complete'] = True
        except Exception as exc:
            report['status'] = 'cleanup_error'
            report['cleanup_error'] = str(exc)
        finally:
            os.sched_setaffinity(0, original_cpus)
            report['elapsed_seconds'] = round(time.monotonic() - start, 3)
            with report_path.open('x') as out:
                out.write(json.dumps(report, indent=2) + '\n')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    report = run_bounded(command, args.report)
    print(json.dumps(report), flush=True)
    return 0 if report['status'] == 'completed' and report['cleanup_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
