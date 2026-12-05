"""Prepare or check the normal Faster-Whisper cache for local transcription."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

MODELS = ('tiny', 'base', 'small', 'large-v3-turbo')
REQUIRED = ('config.json', 'model.bin', 'tokenizer.json')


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
    required = [snapshot / name for name in REQUIRED]
    if any(not p.is_file() or p.stat().st_size == 0 for p in required):
        raise ValueError('Incomplete speech model cache; prepare the model online first.')
    if not any(p.is_file() and p.stat().st_size > 0 for p in snapshot.glob('vocabulary.*')):
        raise ValueError('Incomplete speech model vocabulary; prepare the model online first.')
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', required=True, choices=MODELS)
    parser.add_argument('--check-only', action='store_true', help='Check existing cache without network access')
    args = parser.parse_args()
    snapshot = prepare(args.size, check_only=args.check_only)
    print(f'{args.size}: required cached files present at {snapshot}')


if __name__ == '__main__':
    main()
