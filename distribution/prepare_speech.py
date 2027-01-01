"""Prepare or check the normal Faster-Whisper cache for local transcription."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat

# Hub cache directory names for the supported Faster-Whisper aliases.
MODEL_REPOS = {
    'tiny': 'models--Systran--faster-whisper-tiny',
    'base': 'models--Systran--faster-whisper-base',
    'small': 'models--Systran--faster-whisper-small',
    'large-v3-turbo': 'models--mobiuslabsgmbh--faster-whisper-large-v3-turbo',
}
MODELS = tuple(MODEL_REPOS)
REQUIRED = ('config.json', 'model.bin', 'tokenizer.json')
OPTIONAL = ('preprocessor_config.json',)
COPY_MANIFEST = 'linkscribe-speech-cache.json'
REPO_NAME = re.compile(r'models--[A-Za-z0-9._-]+--[A-Za-z0-9._-]+\Z')
REVISION = re.compile(r'[0-9a-f]{40}\Z')
VOCABULARY = re.compile(r'vocabulary\.[A-Za-z0-9_-]+\Z')


def snapshot_files(snapshot: Path) -> list[Path]:
    required = [snapshot / name for name in REQUIRED]
    if any(not p.is_file() or p.stat().st_size == 0 for p in required):
        raise ValueError('Incomplete speech model cache; prepare the model online first.')
    vocab = sorted(p for p in snapshot.glob('vocabulary.*') if VOCABULARY.fullmatch(p.name))
    # CTranslate2 resolves only vocabulary.json or vocabulary.txt for Whisper.
    # Keep existing extra vocabulary files, but do not count them as the model's vocabulary.
    if (not any(p.name in ('vocabulary.json', 'vocabulary.txt') for p in vocab)
            or len(vocab) > 16 or any(not p.is_file() or p.stat().st_size == 0 for p in vocab)):
        raise ValueError('Incomplete speech model vocabulary; prepare the model online first.')
    optional = [snapshot / name for name in OPTIONAL if (snapshot / name).exists() or (snapshot / name).is_symlink()]
    if any(not p.is_file() or p.stat().st_size == 0 for p in optional):
        raise ValueError('Incomplete speech model preprocessor configuration.')
    return required + optional + vocab


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def cache_layout(snapshot: Path) -> tuple[str, str]:
    repo, revision = snapshot.parent.parent.name, snapshot.name
    if (snapshot.parent.name != 'snapshots' or not REPO_NAME.fullmatch(repo)
            or not REVISION.fullmatch(revision)):
        raise ValueError('Expected a standard Hub model snapshot with an exact revision.')
    ref = snapshot.parent.parent / 'refs/main'
    # Hub offline resolution uses the literal ref contents as a directory name.
    # Do not strip whitespace or certify a reference the runtime cannot resolve.
    if not ref.is_file() or ref.stat().st_size != len(revision):
        raise ValueError('Cached main reference does not match the selected snapshot.')
    with ref.open('rb') as stream:
        raw_ref = stream.read(len(revision) + 1)
    if raw_ref != revision.encode('ascii'):
        raise ValueError('Cached main reference does not match the selected snapshot.')
    return repo, revision


def _read_copy_manifest(path: Path) -> dict:
    """Admit bounded, unambiguous JSON before trusting cache identities."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate manifest key.')
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError('Non-finite manifest number.')

    try:
        with path.open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError('Oversized manifest.')
        manifest = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object,
                              parse_constant=reject_constant)
        if not isinstance(manifest, dict):
            raise ValueError('Expected a manifest object.')
        # Format 1 is shallow. Bound optional metadata too; never let a deeply
        # nested extension or an overflowing JSON exponent certify the cache.
        pending = [(manifest, 0)]
        while pending:
            value, depth = pending.pop()
            if depth > 64:
                raise ValueError('Manifest nesting exceeds limit.')
            if isinstance(value, dict):
                pending.extend((child, depth + 1) for child in value.values())
            elif isinstance(value, list):
                pending.extend((child, depth + 1) for child in value)
            elif isinstance(value, float) and not math.isfinite(value):
                raise ValueError('Non-finite manifest number.')
        return manifest
    except (ValueError, RecursionError) as exc:
        raise ValueError('Invalid portable speech cache manifest.') from exc


def _regular_file_identity(path: Path) -> tuple[int, int, int, int, int]:
    """Detect ordinary replacement or mutation without rereading model weights."""
    try:
        info = path.lstat()
    except OSError:
        raise ValueError('Portable speech cache changed during verification.') from None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('Portable speech cache must contain regular copied files.')
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def verify_copy(size: str, root: Path) -> Path:
    """Check a portable cache without importing or contacting the Hub."""
    if size not in MODELS:
        raise ValueError('Unsupported LinkScribe speech model.')
    manifest_path = root / COPY_MANIFEST
    if (root.is_symlink() or manifest_path.is_symlink() or not manifest_path.is_file()
            or manifest_path.stat().st_size > 65536):
        raise ValueError('Invalid portable speech cache manifest.')
    manifest_identity = _regular_file_identity(manifest_path)
    manifest = _read_copy_manifest(manifest_path)
    repo, revision, files = manifest.get('repo'), manifest.get('revision'), manifest.get('files')
    if (type(manifest.get('format')) is not int or manifest['format'] != 1
            or manifest.get('model') != size
            or repo != MODEL_REPOS[size]
            or not isinstance(revision, str) or not REVISION.fullmatch(revision)
            or not isinstance(files, dict) or not set(REQUIRED).issubset(files)
            or any(name not in REQUIRED + OPTIONAL and not VOCABULARY.fullmatch(name) for name in files)
            or any(not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value) for value in files.values())):
        raise ValueError('Invalid portable speech cache manifest.')
    snapshot = root / repo / 'snapshots' / revision
    ref = root / repo / 'refs/main'
    if any(p.is_symlink() for p in (root / repo, snapshot.parent, snapshot, ref.parent, ref)):
        raise ValueError('Portable speech cache must contain regular copied files.')
    cache_layout(snapshot)
    actual = snapshot_files(snapshot)
    if set(files) != {p.name for p in actual} or set(files) != {p.name for p in snapshot.iterdir()}:
        raise ValueError('Unexpected or missing portable speech cache files.')
    identities = {p: _regular_file_identity(p) for p in actual}
    if any(p.is_symlink() or digest(p) != files[p.name] for p in actual):
        raise ValueError('Portable speech cache integrity check failed.')
    # Hashing the weights can take a while. Recheck the selected reference
    # before claiming that this cache is resolvable by the next launch.
    if any(p.is_symlink() for p in (root, root / repo, snapshot.parent, snapshot, ref.parent, ref)):
        raise ValueError('Portable speech cache must contain regular copied files.')
    cache_layout(snapshot)
    # Earlier members and the manifest may have changed while hashing later
    # weights. Check the complete inventory and metadata again before success.
    if (set(files) != {p.name for p in snapshot.iterdir()}
            or _regular_file_identity(manifest_path) != manifest_identity
            or any(_regular_file_identity(p) != identity for p, identity in identities.items())):
        raise ValueError('Portable speech cache changed during verification.')
    return snapshot


def _source_file_identity(path: Path) -> tuple:
    """Record both a Hub snapshot entry and its resolved regular file."""
    try:
        entry, target = path.lstat(), path.stat()
    except OSError:
        raise ValueError('Speech model source integrity changed during copy.') from None
    if not stat.S_ISREG(target.st_mode):
        raise ValueError('Speech model source integrity changed during copy.')
    def identity(info):
        return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
                info.st_mtime_ns, info.st_ctime_ns)
    return identity(entry), identity(target)


def _destination_identity(path: Path) -> tuple[int, int]:
    """Identify the directory we reserved, not a replacement or symlink."""
    try:
        info = path.lstat()
    except OSError:
        raise ValueError('Portable speech cache destination changed during copy.') from None
    if (not stat.S_ISDIR(info.st_mode) or
            getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError('Portable speech cache destination changed during copy.')
    return info.st_dev, info.st_ino


def copy_cache(size: str, snapshot: Path, destination: Path) -> Path:
    """Copy one resolved Hub snapshot into a fresh transferable cache root."""
    if size not in MODELS:
        raise ValueError('Unsupported LinkScribe speech model.')
    repo, revision = cache_layout(snapshot)
    if repo != MODEL_REPOS[size]:
        raise ValueError('Cached repository does not match the requested speech model.')
    files = snapshot_files(snapshot)
    if destination.resolve().is_relative_to(snapshot.parent.parent.parent.resolve()):
        raise ValueError('Choose a new cache directory outside the source cache.')
    if sum(p.stat().st_size for p in files) > shutil.disk_usage(destination.parent).free:
        raise ValueError('Insufficient disk space for portable speech cache.')
    destination.mkdir(mode=0o700)  # Reserve before reading potentially large weights.
    owned = _destination_identity(destination)

    def check_destination():
        if _destination_identity(destination) != owned:
            raise ValueError('Portable speech cache destination changed during copy.')

    try:
        # Freeze the complete source inventory before hashing any member.
        # Track both Hub symlinks and their targets; hashes alone could bless
        # a later member changed while an earlier member was being hashed.
        identities = {path: _source_file_identity(path) for path in
                      [*files, snapshot.parent.parent / 'refs/main']}

        def check_source():
            cache_layout(snapshot)
            if {path.name for path in snapshot_files(snapshot)} != {path.name for path in files}:
                raise ValueError('Speech model cache inventory changed during copy.')
            if any(_source_file_identity(path) != identity for path, identity in identities.items()):
                raise ValueError('Speech model source integrity changed during copy.')

        checksums = {path.name: digest(path) for path in files}
        check_source()
        # Source hashing and copying can take minutes. Recheck our directory
        # before each mutation and after long operations, rather than following
        # a replacement at the same path or cleaning up somebody else's files.
        check_destination()
        target = destination / repo / 'snapshots' / revision
        target.mkdir(parents=True)
        for path in files:
            check_destination()
            output = target / path.name
            shutil.copyfile(path, output)  # Dereference normal Hub blob links.
        check_source()
        check_destination()
        ref = destination / repo / 'refs/main'
        ref.parent.mkdir()
        check_destination()
        ref.write_text(revision, encoding='ascii')
        check_destination()
        (destination / COPY_MANIFEST).write_text(json.dumps({
            'format': 1, 'model': size, 'repo': repo, 'revision': revision,
            'files': checksums}, indent=2) + '\n', encoding='utf-8')
        check_destination()
        verify_copy(size, destination)
        check_destination()
    except BaseException as exc:
        try:
            check_destination()
        except ValueError:
            # Never recursively remove a replacement path. The moved partial
            # cache may remain for inspection; keep the initiating exception.
            exc.add_note('Partial-cache cleanup skipped: destination ownership changed.')
        else:
            try:
                shutil.rmtree(destination)
            except OSError as cleanup_error:
                exc.add_note(f'Partial-cache cleanup failed: {cleanup_error}')
        raise
    return destination


def prepare(size: str, *, check_only: bool = False) -> Path:
    if size not in MODELS:
        raise ValueError('Unsupported LinkScribe speech model.')
    # Set offline mode before importing the Hub client; never change the
    # caller's cache location or override an existing offline restriction.
    if check_only:
        os.environ['HF_HUB_OFFLINE'] = '1'
    from faster_whisper.utils import download_model

    snapshot = Path(download_model(size, local_files_only=check_only))
    # A cached snapshot path by itself is not evidence that all required
    # files were downloaded. Hub snapshots legitimately contain symlinks.
    snapshot_files(snapshot)
    # The next model load resolves the alias again. Do not report readiness
    # for an unrelated repository or a snapshot whose main ref has changed.
    repo, _ = cache_layout(snapshot)
    if repo != MODEL_REPOS[size]:
        raise ValueError('Cached repository does not match the requested speech model.')
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', required=True, choices=MODELS)
    parser.add_argument('--check-only', action='store_true', help='Check existing cache without network access')
    transfer = parser.add_mutually_exclusive_group()
    transfer.add_argument('--copy-cache-to', type=Path, help='Copy the resolved model to a fresh portable Hub cache directory')
    transfer.add_argument('--verify-copy', type=Path, help='Verify a copied cache without model access')
    args = parser.parse_args()
    if args.verify_copy is not None:
        snapshot = verify_copy(args.size, args.verify_copy)
        print(f'{args.size}: copied snapshot checksums verified at {snapshot}')
        return
    snapshot = prepare(args.size, check_only=args.check_only)
    print(f'{args.size}: required cached files present at {snapshot}')
    if args.copy_cache_to is not None:
        copied = copy_cache(args.size, snapshot, args.copy_cache_to)
        print(f'{args.size}: portable cache copied and verified at {copied}')


if __name__ == '__main__':
    main()
