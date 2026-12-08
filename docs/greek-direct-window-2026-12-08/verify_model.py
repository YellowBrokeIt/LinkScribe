"""Bind an imported experimental model to its pinned GGUF and manifest."""
import hashlib
import json
from pathlib import Path

MODEL = 'linkscribe-eurollm:1.7b-q8'
WEIGHTS = 'c3672eb97ff1eeac40f8cb227802467f7ba99264b7df0cf0a86995a4f3faf0ac'


def verify_manifest(raw, tags):
    manifest = json.loads(raw)
    models = [layer['digest'] for layer in manifest['layers']
              if layer['mediaType'] == 'application/vnd.ollama.image.model']
    if models != ['sha256:' + WEIGHTS]:
        raise ValueError('Imported model does not contain exactly the pinned GGUF.')
    digest = hashlib.sha256(raw).hexdigest()
    matching = [item for item in tags['models'] if item.get('name') == MODEL]
    if len(matching) != 1 or matching[0].get('digest') not in (digest, 'sha256:' + digest):
        raise ValueError('Serving model identity differs from verified manifest.')
    return matching[0]['digest']


def read_imported_manifest(root, tags):
    """Verify legacy files or v2 content-addressed links for the exact tag."""
    bases = [root / 'manifests', root / 'manifests-v2']
    # Terminal literal Path.glob() on Python 3.11 omits dangling links.
    # Count them too, so an invalid link cannot disappear from ambiguity checks.
    candidates = []
    for base in bases:
        if not base.is_dir():
            continue
        for registry in base.iterdir():
            candidate = registry / 'library/linkscribe-eurollm/1.7b-q8'
            if candidate.is_symlink() or candidate.exists():
                candidates.append(candidate)
    candidates.sort()
    if len(candidates) != 1:
        layouts = {base.name: sorted(p.name for p in base.iterdir())[:20] if base.is_dir() else [] for base in bases}
        raise ValueError(f'Expected one imported manifest, found {len(candidates)}; layouts={layouts!r}')
    path = candidates[0]
    if any(p.is_symlink() for p in (root, *path.parents[:4])):
        raise ValueError('Imported manifest is not a regular local file.')
    target = path
    expected_blob = None
    if path.is_symlink():
        if path.parents[3].name != 'manifests-v2':
            raise ValueError('Imported manifest is not a regular local file.')
        matching = [item for item in tags['models'] if item.get('name') == MODEL]
        if len(matching) != 1:
            raise ValueError('Serving model identity differs from verified manifest.')
        expected_blob = matching[0].get('digest', '').removeprefix('sha256:')
        if len(expected_blob) != 64 or any(c not in '0123456789abcdef' for c in expected_blob):
            raise ValueError('Invalid served manifest digest.')
        target = root / 'blobs' / ('sha256-' + expected_blob)
        if target.parent.is_symlink() or target.is_symlink() or path.resolve() != target.absolute():
            raise ValueError('V2 manifest link does not target the exact local digest blob.')
    if not target.is_file():
        raise ValueError('Imported manifest is not a regular local file.')
    with target.open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError('Imported manifest exceeds 1 MiB.')
    if expected_blob is not None and hashlib.sha256(raw).hexdigest() != expected_blob:
        raise ValueError('V2 manifest blob digest mismatch.')
    return path, raw, verify_manifest(raw, tags)


def main():
    import os
    import sys
    import urllib.request
    from unittest.mock import patch
    import fact_probe
    root = Path(os.environ['OLLAMA_MODELS'])
    tags = fact_probe.e.local_ollama_json('/api/tags')
    manifest, raw, digest = read_imported_manifest(root, tags)
    evidence = {'manifest': json.loads(raw), 'manifest_sha256': hashlib.sha256(raw).hexdigest(),
                'weights_sha256': WEIGHTS, 'served_digest': digest, 'tags': tags,
                'manifest_path': str(manifest.relative_to(root))}
    destination = Path(os.environ['EURO_MODEL_EVIDENCE'])
    with destination.open('x', encoding='utf-8') as stream:
        json.dump(evidence, stream, indent=2)
    if fact_probe.e.ollama_settings('summary')[1] != MODEL:
        raise ValueError('Wrong experimental model selected.')
    original_options = fact_probe.e.ollama_inference_options
    def options():
        return {**original_options(), 'num_ctx': 4096}
    with patch.object(fact_probe, 'MODEL_DIGEST', digest), patch.object(fact_probe.e, 'ollama_inference_options', options):
        return fact_probe.main()


if __name__ == '__main__':
    raise SystemExit(main())
