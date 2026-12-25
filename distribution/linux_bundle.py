"""Build/install a Linux offline Python-dependency bundle (system Python required)."""
from __future__ import annotations

import argparse
from email.parser import BytesHeaderParser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import zipfile

RUNTIME = (
    'app.py', 'asr_timing.py', 'asr_coverage_review.py', 'batch_store.py', 'desktop_launcher.py',
    'diagnostics.py', 'diarization.py', 'enhancements.py', 'library.py',
    'library_backup.py', 'marian_translation.py', 'runtime_check.py',
    'source_highlights.py', 'sources.py', 'translation_weekdays.py',
    'requirements.txt', 'requirements-speakers.txt', 'requirements-speakers-free.txt',
    'launch.sh', 'start_linux.sh', 'static/index.html', 'README.md',
    'models/hy-mt3-1.8b.Modelfile', 'models/hy-mt3-7b.Modelfile',
    'distribution/linux_bundle.py', 'distribution/prepare_speech.py',
)
MANIFEST = 'bundle-manifest.json'
WHEEL_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.+!-]*\.whl\Z')


def target():
    return {'platform': sys.platform, 'machine': platform.machine(),
            'python': list(sys.version_info[:2])}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def build(root, wheelhouse, output):
    if sys.platform != 'linux' or sys.version_info < (3, 11):
        raise ValueError('Build this bundle on Linux with the target Python 3.11+ minor version.')
    commit = git(root, 'rev-parse', 'HEAD').decode().strip()
    wheels = sorted(wheelhouse.iterdir())
    if not wheels or any(not p.is_file() or p.is_symlink() or not WHEEL_NAME.fullmatch(p.name) for p in wheels):
        raise ValueError('Wheelhouse must contain only regular .whl files.')
    # Read committed source, not possibly modified working-tree contents.
    source = {name: git(root, 'show', f'{commit}:{name}') for name in RUNTIME}
    files = {name: hashlib.sha256(data).hexdigest() for name, data in source.items()}
    files.update({f'wheels/{p.name}': digest(p) for p in wheels})
    manifest = {'format': 1, 'commit': commit, 'target': target(), 'files': files}
    # Exclusive creation: never overwrite an existing artifact.
    with output.open('xb') as stream:
        try:
            with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED) as archive:
                for name, data in source.items():
                    archive.writestr('LinkScribe/' + name, data)
                for wheel in wheels:
                    name = f'wheels/{wheel.name}'
                    # Bind the manifest to the bytes actually copied. A wheelhouse
                    # can change after the initial inventory (e.g. another download).
                    copied = hashlib.sha256()
                    info = zipfile.ZipInfo.from_file(wheel, 'LinkScribe/' + name)
                    with wheel.open('rb') as source, archive.open(info, 'w', force_zip64=True) as member:
                        while block := source.read(1024 * 1024):
                            member.write(block)
                            copied.update(block)
                    if copied.hexdigest() != files[name]:
                        raise ValueError(f'Wheel changed during bundle creation: {wheel.name}')
                archive.writestr('LinkScribe/' + MANIFEST, json.dumps(manifest, indent=2) + '\n')
        except BaseException:
            stream.close()
            output.unlink()
            raise
    return manifest


def verify(root):
    manifest = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    if manifest.get('format') != 1 or manifest.get('target') != target() or sys.platform != 'linux':
        raise ValueError('Bundle requires its original Linux architecture and Python minor version.')
    if not re.fullmatch(r'[0-9a-f]{40}', manifest.get('commit', '')):
        raise ValueError('Invalid source commit in manifest.')
    files = manifest['files']
    wheelhouse = root / 'wheels'
    wheels = sorted(wheelhouse.iterdir())
    if wheelhouse.is_symlink() or not wheels or any(not WHEEL_NAME.fullmatch(p.name) for p in wheels):
        raise ValueError('Invalid wheelhouse.')
    expected = set(RUNTIME) | {f'wheels/{p.name}' for p in wheels}
    if set(files) != expected:
        raise ValueError('Unexpected or missing bundle files.')
    for name in expected:
        path = root / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()) or digest(path) != files[name]:
            raise ValueError(f'Bundle integrity check failed: {name}')
    return wheels


def extract(archive_path, destination):
    """Extract a verified dependency bundle into a new directory, never overlaying data."""
    prefix = 'LinkScribe/'
    manifest_name = prefix + MANIFEST
    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if len(entries) != len(names) or manifest_name not in names or len(entries) > 2048:
            raise ValueError('Invalid or duplicate bundle archive members.')
        if any(entry.is_dir() or (entry.external_attr >> 16) & 0o170000 not in (0, 0o100000)
               for entry in entries):
            raise ValueError('Non-regular bundle archive member.')
        if archive.getinfo(manifest_name).file_size > 1024 * 1024:
            raise ValueError('Bundle manifest exceeds the size limit.')
        raw_manifest = archive.read(manifest_name)
        manifest = json.loads(raw_manifest)
        if manifest.get('format') != 1 or manifest.get('target') != target() or sys.platform != 'linux':
            raise ValueError('Bundle requires its original Linux architecture and Python minor version.')
        if not re.fullmatch(r'[0-9a-f]{40}', manifest.get('commit', '')):
            raise ValueError('Invalid source commit in manifest.')
        files = manifest.get('files')
        if not isinstance(files, dict) or any(not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value)
                                             for value in files.values()):
            raise ValueError('Invalid bundle file inventory.')
        wheels = set(files) - set(RUNTIME)
        if (not wheels or not set(RUNTIME).issubset(files) or
                any(not name.startswith('wheels/') or not WHEEL_NAME.fullmatch(name[7:]) for name in wheels) or
                names != {prefix + name for name in files} | {manifest_name}):
            raise ValueError('Unexpected or missing bundle archive members.')
        if sum(entry.file_size for entry in entries) > shutil.disk_usage(destination.parent).free:
            raise ValueError('Insufficient disk space for bundle extraction.')
        destination.mkdir(mode=0o700)
        try:
            for name, expected in files.items():
                path = destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(prefix + name) as source, path.open('xb') as stream:
                    shutil.copyfileobj(source, stream, length=1024 * 1024)
                if digest(path) != expected:
                    raise ValueError(f'Bundle integrity check failed: {name}')
            (destination / MANIFEST).write_bytes(raw_manifest)
            verify(destination)
        except BaseException:
            shutil.rmtree(destination)
            raise
    return destination


def _local_requirements_only(root, wheels):
    """Prevent direct references/options from bypassing pip's --no-index."""
    requirements = (root / 'requirements.txt').read_text(encoding='utf-8')
    for raw in requirements.splitlines():
        line = raw.split('#', 1)[0].strip()
        if line and (not re.match(r'[A-Za-z0-9]', line)
                     or any(char in line for char in ('@', ':', '/', chr(92)))
                     or re.search(r'\s-', line)):
            raise ValueError('Offline bundle requires local named package requirements only.')
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as archive:
            metadata = [entry for entry in archive.infolist()
                        if re.fullmatch(r'[^/]+\.dist-info/METADATA', entry.filename)]
            if len(metadata) != 1:
                raise ValueError(f'Invalid local wheel metadata: {wheel.name}')
            with archive.open(metadata[0]) as stream:
                headers = BytesHeaderParser().parse(stream)
            if any('@' in value or '://' in value for value in headers.get_all('Requires-Dist', [])):
                raise ValueError(f'Offline bundle requires local wheel dependencies: {wheel.name}')


def install(root):
    root = root.resolve()
    wheels = verify(root)
    if not shutil.which('ffmpeg'):
        raise ValueError('System ffmpeg is required before installation.')
    _local_requirements_only(root, wheels)
    venv = root / '.venv'
    # Atomically claim a new directory. Never modify a prior environment or data.
    venv.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith('PIP_') and k not in
           ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV')}
    env.update(PIP_CONFIG_FILE=os.devnull, PYTHONNOUSERSITE='1')
    python = venv / 'bin/python'
    try:
        subprocess.run([sys.executable, '-m', 'venv', str(venv)], check=True, env=env)
        pip = [str(python), '-m', 'pip', '--disable-pip-version-check', '--no-input']
        # No dependency resolution/network: install only the supplied wheels.
        subprocess.run(pip + ['install', '--no-index', '--no-deps', *map(str, wheels)], check=True, env=env)
        # Resolve requested extras (including transitive extras). pip check alone
        # ignores extras, and --no-deps would silently admit incomplete bundles.
        # Every supplied wheel is already installed; no other candidates or
        # indexes are needed, and direct references were rejected above.
        # pip treats an active request for an undeclared extra as a warning,
        # even though its dependencies cannot be verified. Keep its diagnostics
        # visible and reject that incomplete dependency contract as well.
        resolved = subprocess.run(pip + ['--no-color', 'install', '--dry-run', '--no-index',
                                         '-r', str(root / 'requirements.txt')],
                                  env=env, stderr=subprocess.PIPE, text=True, errors='replace')
        if resolved.stderr:
            print(resolved.stderr, file=sys.stderr, end='')
        resolved.check_returncode()
        missing_extra = re.search(r'^WARNING: [^\r\n]+ does not provide the extra [^\r\n]+$',
                                  resolved.stderr, re.MULTILINE)
        if missing_extra:
            raise ValueError(f'Offline dependency resolution: {missing_extra.group(0)}')
        subprocess.run(pip + ['check'], check=True, env=env)
    except BaseException:
        shutil.rmtree(venv)
        raise
    return python


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    build_parser = sub.add_parser('build')
    build_parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    build_parser.add_argument('--wheelhouse', type=Path, required=True)
    build_parser.add_argument('--output', type=Path, required=True)
    extract_parser = sub.add_parser('extract')
    extract_parser.add_argument('--archive', type=Path, required=True)
    extract_parser.add_argument('--destination', type=Path, required=True)
    sub.add_parser('install')
    args = parser.parse_args()
    if args.command == 'build':
        print(json.dumps(build(args.root, args.wheelhouse, args.output), indent=2))
    elif args.command == 'extract':
        print(extract(args.archive, args.destination))
    else:
        python = install(Path(__file__).resolve().parents[1])
        print(f'Installed. Run {python} desktop_launcher.py from the bundle directory.')


if __name__ == '__main__':
    main()
