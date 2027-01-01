"""Build/install a Linux offline Python-dependency bundle (system Python required)."""
from __future__ import annotations

import argparse
import bz2
from contextlib import nullcontext
from email.parser import BytesHeaderParser
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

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
MAX_ENTRIES = 2048
MAX_MANIFEST_BYTES = 1024 * 1024
# Generated bundles have short member names and no large central comments.
# Bound metadata allocation separately from the potentially large wheel payloads.
MAX_DIRECTORY_BYTES = 16 * 1024 * 1024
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
    if len(wheels) + len(RUNTIME) + 1 > MAX_ENTRIES:
        raise ValueError('Wheelhouse contains too many files for a bundle.')
    # Read committed source, not possibly modified working-tree contents.
    source = {name: git(root, 'show', f'{commit}:{name}') for name in RUNTIME}
    files = {name: hashlib.sha256(data).hexdigest() for name, data in source.items()}
    files.update({f'wheels/{p.name}': digest(p) for p in wheels})
    manifest = {'format': 1, 'commit': commit, 'target': target(), 'files': files}
    manifest_bytes = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')
    if len(manifest_bytes) > MAX_MANIFEST_BYTES:
        raise ValueError('Bundle manifest exceeds the size limit.')
    if os.path.lexists(output):
        raise FileExistsError(f'Bundle output already exists: {output}')
    # Keep incomplete archives private and publish on the same filesystem
    # without replacing any existing path, even if it appeared during copying.
    staging = Path(tempfile.mkdtemp(prefix='.linkscribe-build-', dir=output.parent))
    staged = staging / 'bundle.zip'
    claimed_directory = staging.lstat()
    claimed_file = None

    def owns(path, claimed, kind):
        try:
            current = path.lstat()
            return (claimed is not None and kind(current.st_mode)
                    and (current.st_dev, current.st_ino) == (claimed.st_dev, claimed.st_ino))
        except OSError:
            return False

    try:
        with staged.open('xb') as stream:
            claimed_file = os.fstat(stream.fileno())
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
                archive.writestr('LinkScribe/' + MANIFEST, manifest_bytes)
        if (not owns(staging, claimed_directory, stat.S_ISDIR)
                or not owns(staged, claimed_file, stat.S_ISREG)):
            raise ValueError('Bundle staging path changed; existing files were preserved.')
        if not _try_publish_noreplace(staged, output):
            # Hard links also provide exclusive publication for regular files.
            # Never fall back to a check followed by a replacing rename.
            os.link(staged, output, follow_symlinks=False)
    finally:
        if owns(staging, claimed_directory, stat.S_ISDIR):
            if owns(staged, claimed_file, stat.S_ISREG):
                staged.unlink()
            # Do not recursively remove unrelated content placed in staging.
            try:
                staging.rmdir()
            except OSError:
                pass
    return manifest


def _parse_manifest(raw):
    """Admit the same unambiguous UTF-8 manifest for both install and extract."""
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError('Bundle manifest exceeds the size limit.')

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate key in bundle manifest.')
            result[key] = value
        return result

    try:
        manifest = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError('Invalid bundle manifest.') from exc
    if not isinstance(manifest, dict):
        raise ValueError('Invalid bundle manifest.')
    if (type(manifest.get('format')) is not int or manifest['format'] != 1
            or manifest.get('target') != target() or sys.platform != 'linux'):
        raise ValueError('Bundle requires its original Linux architecture and Python minor version.')
    commit = manifest.get('commit')
    if not isinstance(commit, str) or not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Invalid source commit in manifest.')
    files = manifest.get('files')
    if not isinstance(files, dict) or any(not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value)
                                         for value in files.values()):
        raise ValueError('Invalid bundle file inventory.')
    return manifest


def verify(root):
    if sys.platform != 'linux':
        raise ValueError('Bundle requires its original Linux architecture and Python minor version.')
    # Never follow a manifest symlink or block opening a FIFO. Check the opened
    # descriptor rather than trusting a separate path stat before the read.
    try:
        fd = os.open(root / MANIFEST, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError('Bundle manifest must be a regular file.')
            raw_manifest = stream.read(MAX_MANIFEST_BYTES + 1)
    except OSError as exc:
        raise ValueError('Could not read a regular bundle manifest.') from exc
    manifest = _parse_manifest(raw_manifest)
    files = manifest['files']
    wheelhouse = root / 'wheels'
    wheels = sorted(wheelhouse.iterdir())
    if wheelhouse.is_symlink() or not wheels or any(not WHEEL_NAME.fullmatch(p.name) for p in wheels):
        raise ValueError('Invalid wheelhouse.')
    if len(wheels) + len(RUNTIME) + 1 > MAX_ENTRIES:
        raise ValueError('Wheelhouse contains too many files for a bundle.')
    expected = set(RUNTIME) | {f'wheels/{p.name}' for p in wheels}
    if set(files) != expected:
        raise ValueError('Unexpected or missing bundle files.')
    for name in expected:
        path = root / name
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()) or digest(path) != files[name]:
            raise ValueError(f'Bundle integrity check failed: {name}')
    return wheels


def _member_data_offset(raw, info, boundary):
    """Check local metadata against the central inventory, including ZIP64."""
    raw.seek(info.header_offset)
    header = raw.read(30)
    if len(header) != 30 or header[:4] != b'PK\x03\x04':
        raise ValueError(f'Invalid bundle member header: {info.filename}')
    flags, codec = struct.unpack_from('<HH', header, 6)
    crc, compressed, expanded = struct.unpack_from('<III', header, 14)
    name_size, extra_size = struct.unpack_from('<HH', header, 26)
    name, extra = raw.read(name_size), raw.read(extra_size)
    if (len(name) != name_size or len(extra) != extra_size or flags != info.flag_bits
            or codec != info.compress_type):
        raise ValueError(f'Bundle member headers disagree: {info.filename}')
    if not flags & 8:  # no streaming data descriptor: sizes must be final
        if 0xffffffff in (compressed, expanded):
            offset = 0
            while offset + 4 <= len(extra):
                kind, length = struct.unpack_from('<HH', extra, offset)
                offset += 4
                field = extra[offset:offset + length]
                if len(field) != length:
                    raise ValueError(f'Invalid ZIP64 bundle member: {info.filename}')
                if kind == 1:
                    position = 0
                    sizes = []
                    for value in (expanded, compressed):
                        if value == 0xffffffff:
                            if position + 8 > len(field):
                                raise ValueError(f'Invalid ZIP64 bundle member: {info.filename}')
                            value = struct.unpack_from('<Q', field, position)[0]
                            position += 8
                        sizes.append(value)
                    expanded, compressed = sizes
                    break
                offset += length
            else:
                raise ValueError(f'Missing ZIP64 bundle member sizes: {info.filename}')
        if (crc, compressed, expanded) != (info.CRC, info.compress_size, info.file_size):
            raise ValueError(f'Bundle member headers disagree: {info.filename}')
    data_offset = raw.tell()
    if flags & 8:
        # Streaming writers append a CRC/length descriptor after the payload.
        # Its signature is optional; do not read into the next local header.
        descriptor_offset = data_offset + info.compress_size
        zip64 = (0xffffffff in (compressed, expanded) or
                 max(info.compress_size, info.file_size) >= 0xffffffff)
        expected = struct.pack('<IQQ' if zip64 else '<III',
                               info.CRC, info.compress_size, info.file_size)
        raw.seek(descriptor_offset)
        descriptor = raw.read(max(0, min(len(expected) + 4, boundary - descriptor_offset)))
        if not (descriptor.startswith(expected) or descriptor.startswith(b'PK\x07\x08' + expected)):
            raise ValueError(f'Bundle member data descriptor disagrees: {info.filename}')
    if codec == zipfile.ZIP_STORED and info.compress_size != info.file_size:
        raise ValueError(f'Stored bundle member lengths disagree: {info.filename}')
    return data_offset


def _copy_member(archive, raw, info, output, data_offset):
    """Stream an admitted member; enforce bounded compressed stream integrity."""
    if info.compress_type == zipfile.ZIP_LZMA:
        _copy_lzma_member(archive, raw, info, output, data_offset)
        return
    if info.compress_type == zipfile.ZIP_BZIP2:
        _copy_bzip2_member(archive, raw, info, output, data_offset)
        return
    if info.compress_type != zipfile.ZIP_DEFLATED:
        # The generated bundle uses STORED. Keep support for other standard
        # ZIP codecs with the local-header check and stdlib checksum reader.
        with archive.open(info) as source:
            shutil.copyfileobj(source, output, length=1024 * 1024)
        return
    # ZipExtFile can accept a checksum-valid prefix even when the actual
    # DEFLATE stream is longer, incomplete or has a trailing compressed tail.
    # Let it check names, encryption flags and overlap before reading raw bytes.
    with archive.open(info):
        pass
    raw.seek(data_offset)
    decoder = zlib.decompressobj(-zlib.MAX_WBITS)
    remaining, size, crc = info.compress_size, 0, 0
    chunk = b''
    try:
        while not decoder.eof:
            if not chunk and remaining:
                chunk = raw.read(min(65536, remaining))
                if not chunk:
                    raise ValueError(f'Truncated bundle member: {info.filename}')
                remaining -= len(chunk)
            data = decoder.decompress(chunk, min(65536, info.file_size - size + 1))
            chunk = decoder.unconsumed_tail
            size += len(data)
            if size > info.file_size:
                raise ValueError(f'Bundle member exceeds declared length: {info.filename}')
            output.write(data)
            crc = zlib.crc32(data, crc)
            if not decoder.eof and not chunk and not remaining and not data:
                raise ValueError(f'Incomplete DEFLATE bundle member: {info.filename}')
    except zlib.error as exc:
        raise ValueError(f'Invalid DEFLATE bundle member: {info.filename}') from exc
    if remaining or chunk or decoder.unused_data or size != info.file_size or crc != info.CRC:
        raise ValueError(f'Bundle member length or checksum does not match: {info.filename}')


def _copy_bzip2_member(archive, raw, info, output, data_offset):
    # The standard ZIP reader does not bound BZIP2 expansion to the declared
    # member length. Check the real stream in bounded blocks, including EOF.
    with archive.open(info):
        pass
    raw.seek(data_offset)
    decoder = bz2.BZ2Decompressor()
    remaining, size, crc = info.compress_size, 0, 0
    try:
        while not decoder.eof:
            chunk = b''
            if decoder.needs_input:
                if not remaining:
                    raise ValueError(f'Incomplete BZIP2 bundle member: {info.filename}')
                chunk = raw.read(min(65536, remaining))
                if not chunk:
                    raise ValueError(f'Truncated bundle member: {info.filename}')
                remaining -= len(chunk)
            data = decoder.decompress(chunk, max_length=min(65536, info.file_size - size + 1))
            size += len(data)
            if size > info.file_size:
                raise ValueError(f'Bundle member exceeds declared length: {info.filename}')
            output.write(data)
            crc = zlib.crc32(data, crc)
    except (OSError, EOFError) as exc:
        raise ValueError(f'Invalid BZIP2 bundle member: {info.filename}') from exc
    if remaining or decoder.unused_data or size != info.file_size or crc != info.CRC:
        raise ValueError(f'Bundle member length or checksum does not match: {info.filename}')


def _copy_lzma_member(archive, raw, info, output, data_offset):
    # ZIP method 14 has a four-byte version/property-length header, followed
    # by five LZMA1 properties and the raw compressed stream. ZipExtFile's
    # LZMA adapter does not expose a maximum output length or unused data.
    with archive.open(info):
        pass
    raw.seek(data_offset)
    if info.compress_size < 9:
        raise ValueError(f'Incomplete LZMA bundle member: {info.filename}')
    header = raw.read(9)
    if len(header) != 9 or struct.unpack_from('<H', header, 2)[0] != 5:
        raise ValueError(f'Invalid LZMA bundle member properties: {info.filename}')
    properties = header[4]
    lc = properties % 9
    lp = (properties // 9) % 5
    pb = properties // 45
    if pb > 4 or lc + lp > 4:
        raise ValueError(f'Invalid LZMA bundle member properties: {info.filename}')
    # A valid stream cannot refer to more history than its admitted output.
    # Do not let a tiny member request a multi-gigabyte dictionary.
    dictionary = max(4096, min(struct.unpack_from('<I', header, 5)[0], info.file_size))
    remaining, size, crc = info.compress_size - 9, 0, 0
    try:
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=[{
            'id': lzma.FILTER_LZMA1, 'dict_size': dictionary,
            'lc': lc, 'lp': lp, 'pb': pb,
        }])
        while not decoder.eof:
            chunk = b''
            if decoder.needs_input:
                if not remaining:
                    # ZIP permits raw LZMA without an end-of-stream marker
                    # when general-purpose flag bit 1 is clear. For that
                    # variant length and CRC are the available integrity checks.
                    if not info.flag_bits & 2 and size == info.file_size:
                        break
                    raise ValueError(f'Incomplete LZMA bundle member: {info.filename}')
                chunk = raw.read(min(65536, remaining))
                if not chunk:
                    raise ValueError(f'Truncated bundle member: {info.filename}')
                remaining -= len(chunk)
            data = decoder.decompress(chunk, max_length=min(65536, info.file_size - size + 1))
            size += len(data)
            if size > info.file_size:
                raise ValueError(f'Bundle member exceeds declared length: {info.filename}')
            output.write(data)
            crc = zlib.crc32(data, crc)
    except (lzma.LZMAError, EOFError) as exc:
        raise ValueError(f'Invalid LZMA bundle member: {info.filename}') from exc
    if remaining or decoder.unused_data or size != info.file_size or crc != info.CRC:
        raise ValueError(f'Bundle member length or checksum does not match: {info.filename}')


def _checked_bundle_zip(raw):
    """Admit central-directory metadata before ZipFile builds its entry list."""
    # Use CPython's trailer reader, including ZIP64 and archive comments, and
    # the same directory location calculation as ZipFile._RealGetContents.
    end = zipfile._EndRecData(raw)
    if end is None:
        raise zipfile.BadZipFile('Missing ZIP central directory')
    count, size = end[zipfile._ECD_ENTRIES_TOTAL], end[zipfile._ECD_SIZE]
    start = end[zipfile._ECD_LOCATION] - size
    if end[zipfile._ECD_SIGNATURE] == zipfile.stringEndArchive64:
        # Older CPython reports the ordinary EOCD location; newer patched
        # versions report the ZIP64 EOCD location itself. Read the signature
        # at the reported offset instead of relying on the Python version.
        raw.seek(end[zipfile._ECD_LOCATION])
        location_signature = raw.read(4)
        if location_signature == zipfile.stringEndArchive:
            start -= zipfile.sizeEndCentDir64 + zipfile.sizeEndCentDir64Locator
        elif location_signature != zipfile.stringEndArchive64:
            raise ValueError('Invalid ZIP64 archive trailer location.')
    if not 0 < count <= MAX_ENTRIES or not 0 < size <= MAX_DIRECTORY_BYTES or start < 0:
        raise ValueError('Bundle archive inventory exceeds limits or is invalid.')
    raw.seek(start)
    remaining, actual = size, 0
    while remaining:
        if actual >= count or remaining < 46:
            raise ValueError('Bundle archive inventory count or size disagrees.')
        header = raw.read(46)
        if len(header) != 46 or header[:4] != b'PK\x01\x02':
            raise ValueError('Invalid bundle archive inventory header.')
        variable = sum(struct.unpack_from('<HHH', header, 28))
        if 46 + variable > remaining:
            raise ValueError('Invalid bundle archive inventory length.')
        raw.seek(variable, io.SEEK_CUR)
        remaining -= 46 + variable
        actual += 1
    if actual != count:
        raise ValueError('Bundle archive inventory count disagrees.')
    raw.seek(0)
    return zipfile.ZipFile(raw)


def extract(archive_path, destination):
    """Extract a verified dependency bundle into a new directory, never overlaying data."""
    prefix = 'LinkScribe/'
    manifest_name = prefix + MANIFEST
    source = nullcontext(archive_path) if hasattr(archive_path, 'read') else open(archive_path, 'rb')
    with source as raw, _checked_bundle_zip(raw) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        if len(entries) != len(names) or manifest_name not in names or len(entries) > MAX_ENTRIES:
            raise ValueError('Invalid or duplicate bundle archive members.')
        if any(entry.is_dir() or (entry.external_attr >> 16) & 0o170000 not in (0, 0o100000)
               for entry in entries):
            raise ValueError('Non-regular bundle archive member.')
        if archive.getinfo(manifest_name).file_size > MAX_MANIFEST_BYTES:
            raise ValueError('Bundle manifest exceeds the size limit.')
        ordered = sorted(entries, key=lambda entry: entry.header_offset)
        boundaries = [entry.header_offset for entry in ordered[1:]] + [archive.start_dir]
        offsets = {entry.filename: _member_data_offset(raw, entry, boundary)
                   for entry, boundary in zip(ordered, boundaries)}
        with io.BytesIO() as manifest_buffer:
            _copy_member(archive, raw, archive.getinfo(manifest_name), manifest_buffer, offsets[manifest_name])
            raw_manifest = manifest_buffer.getvalue()
        manifest = _parse_manifest(raw_manifest)
        files = manifest['files']
        wheels = set(files) - set(RUNTIME)
        if (not wheels or not set(RUNTIME).issubset(files) or
                any(not name.startswith('wheels/') or not WHEEL_NAME.fullmatch(name[7:]) for name in wheels) or
                names != {prefix + name for name in files} | {manifest_name}):
            raise ValueError('Unexpected or missing bundle archive members.')
        if sum(entry.file_size for entry in entries) > shutil.disk_usage(destination.parent).free:
            raise ValueError('Insufficient disk space for bundle extraction.')
        if os.path.lexists(destination):
            raise FileExistsError(f'Bundle destination already exists: {destination}')
        # Never expose a partially extracted installation at the requested
        # path. Stage on the same filesystem and publish only verified bytes.
        staged = Path(tempfile.mkdtemp(prefix='.linkscribe-extract-', dir=destination.parent))
        claimed = staged.lstat()

        def owns_staging():
            try:
                current = staged.lstat()
                return (stat.S_ISDIR(current.st_mode)
                        and (current.st_dev, current.st_ino) == (claimed.st_dev, claimed.st_ino))
            except OSError:
                return False

        def require_staging():
            if not owns_staging():
                raise ValueError('Bundle extraction directory changed; existing files were preserved.')

        try:
            for name, expected in files.items():
                require_staging()
                path = staged / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as stream:
                    _copy_member(archive, raw, archive.getinfo(prefix + name), stream, offsets[prefix + name])
                require_staging()
                if digest(path) != expected:
                    raise ValueError(f'Bundle integrity check failed: {name}')
            require_staging()
            with (staged / MANIFEST).open('xb') as stream:
                stream.write(raw_manifest)
            verify(staged)
            require_staging()
            _publish_install_directory(staged, destination)
        finally:
            # Publication moves the staging inode; a failed operation may
            # instead leave a different directory at its old path. Never
            # clean up the requested destination or that replacement.
            if owns_staging():
                shutil.rmtree(staged)
    return destination


def _local_requirements_only(root, wheels):
    """Prevent direct references/options from bypassing pip's --no-index."""
    requirements = (root / 'requirements.txt').read_text(encoding='utf-8')
    for raw in requirements.splitlines():
        # Match pip's comment boundary; an attached '#' is not a comment.
        line = re.sub(r'(^|\s+)#.*$', '', raw).strip()
        if not line:
            continue
        # pip expands ${NAME} after stripping comments. Also, a bare archive
        # filename (possibly with extras/markers) is a path, not a package name.
        named = line.split(';', 1)[0].strip()
        filename = re.sub(r'\[[^]]+\]$', '', named).rstrip()
        archive_path = filename.lower().endswith((
            '.zip', '.whl', '.tar.bz2', '.tbz', '.tar.gz', '.tgz', '.tar',
            '.tar.xz', '.txz', '.tlz', '.tar.lz', '.tar.lzma',
        ))
        if (not re.match(r'[A-Za-z0-9]', line) or '${' in line or archive_path
                or '#' in named or any(char in line for char in ('@', ':', '/', chr(92)))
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
    if sys.platform != 'linux':
        raise ValueError('Bundle requires its original Linux architecture and Python minor version.')
    import fcntl

    # The source installer and desktop launcher use the same persistent inode.
    # A venv's interpreter can exist before pip has finished installing its
    # dependencies. Do not let a cooperating launcher start that partial app.
    try:
        lock = (root / '.startup.lock').open('a+b')
    except OSError as exc:
        raise ValueError('Could not open the LinkScribe startup lock.') from exc
    with lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another LinkScribe installation or startup holds the lock; retry after it finishes.') from exc
        # Keep the lock through verification, pip, failure cleanup and return.
        # Closing the descriptor releases it without unlinking the lock file.
        return _install_locked(root, lock.fileno())


_INSTALL_MARKER = '.linkscribe-offline-installing'


def _marker_contents(info):
    return f'LinkScribe offline installation v1\n{info.st_dev}:{info.st_ino}\n'.encode('ascii')


def _is_interrupted_install(venv):
    # Only an exact marker tied to this directory authorizes moving it aside.
    # Unknown, legacy, malformed and symlinked environments stay untouched.
    try:
        info = venv.lstat()
        marker = venv / _INSTALL_MARKER
        if not stat.S_ISDIR(info.st_mode) or not stat.S_ISREG(marker.lstat().st_mode):
            return False
        expected = _marker_contents(info)
        with marker.open('rb') as stream:
            return stream.read(len(expected) + 1) == expected
    except OSError:
        return False


def _try_publish_noreplace(staged, destination):
    """Use Linux RENAME_NOREPLACE; return False only when unsupported."""
    import ctypes
    import errno
    rename = getattr(ctypes.CDLL(None, use_errno=True), 'renameat2', None)
    if rename is not None:
        rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
        rename.restype = ctypes.c_int
        at_fdcwd, rename_noreplace = -100, 1
        if rename(at_fdcwd, os.fsencode(staged), at_fdcwd, os.fsencode(destination), rename_noreplace) == 0:
            return True
        error = ctypes.get_errno()
        if error not in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise OSError(error, os.strerror(error), str(destination))
    return False


def _publish_install_directory(staged, venv):
    """Publish the marked directory while the persistent startup lock is held."""
    # Older Linux runtimes retain the existing cooperating-lock contract; the
    # portable fallback still refuses an existing target and cannot replace a
    # nonempty directory. No new system dependency is required to install.
    if _try_publish_noreplace(staged, venv):
        return
    if os.path.lexists(venv):
        raise FileExistsError(f'Environment appeared before offline installation publication: {venv}')
    staged.rename(venv)


def _claim_install_environment(root):
    venv = root / '.venv'
    if os.path.lexists(venv) and not _is_interrupted_install(venv):
        raise FileExistsError(f'Existing environment is not a recognized interrupted offline installation: {venv}')
    # Create the identity marker in an unpublished sibling first. A hard kill
    # before the marker is complete can leave only a private staging directory,
    # never an unmarked .venv that the next install cannot safely recognize.
    staging = Path(tempfile.mkdtemp(prefix='.linkscribe-claim-', dir=root))
    staged = staging / '.venv'
    try:
        staged.mkdir()
        with (staged / _INSTALL_MARKER).open('xb') as stream:
            stream.write(_marker_contents(staged.lstat()))
        if os.path.lexists(venv):
            if not _is_interrupted_install(venv):
                raise FileExistsError(f'Existing environment is not a recognized interrupted offline installation: {venv}')
            saved = Path(tempfile.mkdtemp(prefix='.linkscribe-interrupted-', dir=root))
            try:
                venv.rename(saved / '.venv')
            except BaseException:
                saved.rmdir()
                raise
            print(f'Preserved interrupted offline environment at {saved / ".venv"}', file=sys.stderr)
        # The marker follows its directory inode across this atomic rename.
        _publish_install_directory(staged, venv)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return venv


def _install_locked(root, lock_fd):
    wheels = verify(root)
    if not shutil.which('ffmpeg'):
        raise ValueError('System ffmpeg is required before installation.')
    _local_requirements_only(root, wheels)
    # Preserve a previously interrupted installer-owned environment, never delete it.
    venv = _claim_install_environment(root)
    claimed = venv.lstat()

    def owns_environment():
        try:
            current = venv.lstat()
            return (stat.S_ISDIR(current.st_mode)
                    and (current.st_dev, current.st_ino) == (claimed.st_dev, claimed.st_ino)
                    and _is_interrupted_install(venv))
        except OSError:
            return False

    def require_environment():
        if not owns_environment():
            raise ValueError('Offline installation environment changed; existing files were preserved.')

    env = {k: v for k, v in os.environ.items() if not k.startswith('PIP_') and k not in
           ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV')}
    env.update(PIP_CONFIG_FILE=os.devnull, PYTHONNOUSERSITE='1')
    python = venv / 'bin/python'
    marker = venv / _INSTALL_MARKER
    try:
        require_environment()
        # A parent-only hard kill must not release the startup lock while a
        # venv or pip subprocess still runs. Inherit the same open description.
        subprocess.run([sys.executable, '-m', 'venv', str(venv)], check=True, env=env, pass_fds=(lock_fd,))
        require_environment()
        pip = [str(python), '-m', 'pip', '--disable-pip-version-check', '--no-input']
        # No dependency resolution/network: install only the supplied wheels.
        subprocess.run(pip + ['install', '--no-index', '--no-deps', *map(str, wheels)], check=True, env=env, pass_fds=(lock_fd,))
        require_environment()
        # Resolve requested extras (including transitive extras). pip check alone
        # ignores extras, and --no-deps would silently admit incomplete bundles.
        # Every supplied wheel is already installed; no other candidates or
        # indexes are needed, and direct references were rejected above.
        # pip treats an active request for an undeclared extra as a warning,
        # even though its dependencies cannot be verified. Keep its diagnostics
        # visible and reject that incomplete dependency contract as well.
        report = venv / '.linkscribe-resolve.json'
        resolved = subprocess.run(pip + ['--no-color', 'install', '--dry-run', '--no-index',
                                         '--report', str(report), '-r', str(root / 'requirements.txt')],
                                  env=env, stderr=subprocess.PIPE, text=True, errors='replace', pass_fds=(lock_fd,))
        if resolved.stderr:
            print(resolved.stderr, file=sys.stderr, end='')
        resolved.check_returncode()
        require_environment()
        missing_extra = re.search(r'^WARNING: [^\r\n]+ does not provide the extra [^\r\n]+$',
                                  resolved.stderr, re.MULTILINE)
        if missing_extra:
            raise ValueError(f'Offline dependency resolution: {missing_extra.group(0)}')
        # A successful dry run is not proof that all requirements are installed:
        # pip may instead report packages it would install. Require an empty plan.
        resolution = json.loads(report.read_text(encoding='utf-8'))
        if not isinstance(resolution, dict) or resolution.get('install') != []:
            raise ValueError('Offline dependency resolution would install missing packages.')
        report.unlink()
        subprocess.run(pip + ['check'], check=True, env=env, pass_fds=(lock_fd,))
        require_environment()
        marker.unlink()
    except BaseException:
        # A failed child or an operator may have moved the installation and
        # left a different directory at this path. Never clean that directory.
        if owns_environment():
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
