"""Linux QA: prove an actual dedicated cgroup limit, not whole-machine fit."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile

CAP = 6144 * 1024**2
CPUS = 4


def counters(text):
    result = {}
    for line in text.splitlines():
        key, value = line.split()
        if key in result or not value.isascii() or not value.isdecimal():
            raise ValueError('invalid cgroup counter')
        result[key] = int(value)
    if not {'oom', 'oom_kill', 'max'} <= result.keys():
        raise ValueError('missing cgroup counters')
    return result


def snapshot(proc=Path('/proc/self')):
    group, = [line[3:] for line in (proc / 'cgroup').read_text().splitlines()
              if line.startswith('0::')]
    path = PurePosixPath(group)
    if not path.is_absolute() or '..' in path.parts or path == PurePosixPath('/'):
        raise ValueError('a dedicated non-root cgroup is required')
    # This trial deliberately supports the normal full Linux cgroup-v2 mount.
    # Reject partial mounts rather than guessing the scope of a limit.
    mount, = [line.split()[4] for line in (proc / 'mountinfo').read_text().splitlines()
              if ' - cgroup2 ' in line and line.split()[3] == '/'
              and line.split()[4] == '/sys/fs/cgroup']
    directory = proc / 'root' / mount.lstrip('/') / group.lstrip('/')
    identity = directory.stat()
    def read(name):
        return (directory / name).read_text().strip()
    quota, period = map(int, read('cpu.max').split())
    return {'group': group, 'identity': [identity.st_dev, identity.st_ino],
            'memory_max': int(read('memory.max')), 'swap_max': int(read('memory.swap.max')),
            'swap_current': int(read('memory.swap.current')),
            'cpu_quota': quota, 'cpu_period': period, 'current': int(read('memory.current')),
            'peak': int(read('memory.peak')), 'events': counters(read('memory.events'))}


def validate(sample):
    if (sample['memory_max'] != CAP or sample['swap_max'] != 0 or sample['swap_current'] != 0
            or sample['cpu_period'] <= 0 or sample['cpu_quota'] != CPUS * sample['cpu_period']):
        raise ValueError('expected 6144 MiB memory, no swap, four CPU quota')
    if not 0 <= sample['current'] <= sample['peak'] <= CAP:
        raise ValueError('invalid or over-budget kernel memory peak')
    if any(sample['events'].get(key, 0) for key in ('oom', 'oom_kill', 'oom_group_kill')):
        raise ValueError('OOM observed in dedicated scope')


def compare(before, after):
    validate(before)
    validate(after)
    for key in ('group', 'identity', 'memory_max', 'swap_max', 'cpu_quota', 'cpu_period'):
        if before[key] != after[key]:
            raise ValueError('cgroup identity or limit changed')
    if after['peak'] < before['peak'] or before['events'].keys() != after['events'].keys():
        raise ValueError('cgroup evidence reset or changed')
    delta = {key: after['events'][key] - value for key, value in before['events'].items()}
    if any(value < 0 for value in delta.values()) or any(delta.get(key, 0) for key in ('oom', 'oom_kill', 'oom_group_kill')):
        raise ValueError('OOM or reset observed in bounded scope')
    return delta


def checkpoint(output, report):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(report, stream, indent=2, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('a command is required')
    report = {'bounded_scope_passed': False, 'whole_machine_fit_approved': False,
              'semantic_quality': 'unreviewed', 'command': command}
    # Reserve once, before running anything. Never overwrite prior evidence.
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        report['before'] = snapshot()
        validate(report['before'])
        checkpoint(args.output, report)
        report['exit_code'] = subprocess.run(command, check=False).returncode
        report['after'] = snapshot()
        report['event_deltas'] = compare(report['before'], report['after'])
        report['bounded_scope_passed'] = report['exit_code'] == 0
    except (OSError, ValueError) as error:
        report['error'] = str(error)
    finally:
        checkpoint(args.output, report)
    return 0 if report['bounded_scope_passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
