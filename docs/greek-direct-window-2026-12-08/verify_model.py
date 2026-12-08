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
    """Resolve the exact local model under the runtime's registry directory."""
    base = root / 'manifests'
    candidates = sorted(base.glob('*/library/linkscribe-eurollm/1.7b-q8'))
    if len(candidates) != 1:
        registries = sorted(p.name for p in base.iterdir())[:20] if base.is_dir() else []
        raise ValueError(f'Expected one imported manifest, found {len(candidates)}; registries={registries!r}')
    path = candidates[0]
    if not path.is_file() or any(p.is_symlink() for p in (base, *[path, path.parent, path.parent.parent, path.parent.parent.parent])):
        raise ValueError('Imported manifest is not a regular local file.')
    with path.open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError('Imported manifest exceeds 1 MiB.')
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
