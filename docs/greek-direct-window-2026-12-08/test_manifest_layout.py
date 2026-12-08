import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from verify_model import MODEL, WEIGHTS, read_imported_manifest


class ManifestLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.raw = json.dumps({'layers': [{'mediaType': 'application/vnd.ollama.image.model', 'digest': 'sha256:' + WEIGHTS}]}).encode()
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.tags = {'models': [{'name': MODEL, 'digest': self.digest}]}

    def put(self, registry, raw=None):
        path = self.root / 'manifests' / registry / 'library/linkscribe-eurollm/1.7b-q8'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.raw if raw is None else raw)
        return path

    def test_default_registry(self):
        path = self.put('registry.ollama.ai')
        self.assertEqual(read_imported_manifest(self.root, self.tags), (path, self.raw, self.digest))

    def test_alternate_registry(self):
        path = self.put('registry.example')
        self.assertEqual(read_imported_manifest(self.root, self.tags), (path, self.raw, self.digest))

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, 'found 0'):
            read_imported_manifest(self.root, self.tags)

    def test_ambiguous(self):
        self.put('registry.ollama.ai')
        self.put('registry.example')
        with self.assertRaisesRegex(ValueError, 'found 2'):
            read_imported_manifest(self.root, self.tags)

    def test_wrong_digest(self):
        self.put('registry.example')
        self.tags['models'][0]['digest'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'identity differs'):
            read_imported_manifest(self.root, self.tags)

    def test_wrong_weights_even_with_matching_digest(self):
        raw = self.raw.replace(WEIGHTS.encode(), b'0' * 64)
        self.put('registry.example', raw)
        self.tags['models'][0]['digest'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError, 'pinned GGUF'):
            read_imported_manifest(self.root, self.tags)

    def test_oversized(self):
        self.put('registry.example', b'x' * (1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            read_imported_manifest(self.root, self.tags)

    def test_symlink(self):
        path = self.put('registry.example')
        target = self.root / 'outside'
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, 'regular local file'):
            read_imported_manifest(self.root, self.tags)

    def test_wrong_model_path(self):
        self.put('registry.example').rename(self.root / 'manifests/registry.example/library/linkscribe-eurollm/other')
        with self.assertRaisesRegex(ValueError, 'found 0'):
            read_imported_manifest(self.root, self.tags)
