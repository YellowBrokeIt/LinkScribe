import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from verify_model import MODEL, WEIGHTS, read_imported_manifest


class V2ManifestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.raw = json.dumps({'layers': [{'mediaType': 'application/vnd.ollama.image.model', 'digest': 'sha256:' + WEIGHTS}]}).encode()
        self.digest = hashlib.sha256(self.raw).hexdigest()
        self.tags = {'models': [{'name': MODEL, 'digest': self.digest}]}
        self.path = self.root / 'manifests-v2/ollama.com/library/linkscribe-eurollm/1.7b-q8'
        self.path.parent.mkdir(parents=True)
        self.blob = self.root / 'blobs' / ('sha256-' + self.digest)
        self.blob.parent.mkdir()
        self.blob.write_bytes(self.raw)

    def link(self):
        self.path.symlink_to(Path('../../../../blobs') / self.blob.name)

    def test_v2_link(self):
        self.link()
        self.assertEqual(read_imported_manifest(self.root, self.tags), (self.path, self.raw, self.digest))

    def test_v2_copy(self):
        self.path.write_bytes(self.raw)
        self.assertEqual(read_imported_manifest(self.root, self.tags), (self.path, self.raw, self.digest))

    def test_wrong_blob(self):
        self.link()
        self.blob.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            read_imported_manifest(self.root, self.tags)

    def test_wrong_link_target(self):
        self.path.symlink_to(self.blob.parent / 'unrelated')
        with self.assertRaisesRegex(ValueError, 'exact local digest blob'):
            read_imported_manifest(self.root, self.tags)

    def test_dangling_link_with_legacy_glob_semantics(self):
        self.path.symlink_to(self.blob.parent / 'unrelated')
        original_glob = Path.glob

        def existing_only(path, pattern):
            return (candidate for candidate in original_glob(path, pattern)
                    if candidate.exists())

        # Python 3.11's terminal literal glob omits dangling symlinks.
        with patch.object(Path, 'glob', existing_only):
            with self.assertRaisesRegex(ValueError, 'exact local digest blob'):
                read_imported_manifest(self.root, self.tags)

    def test_dangling_expected_blob(self):
        self.link()
        self.blob.unlink()
        with self.assertRaisesRegex(ValueError, 'regular local file'):
            read_imported_manifest(self.root, self.tags)

    def test_dangling_link_and_legacy_are_ambiguous(self):
        self.path.symlink_to(self.blob.parent / 'unrelated')
        legacy = self.root / 'manifests/registry.ollama.ai/library/linkscribe-eurollm/1.7b-q8'
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, 'found 2'):
            read_imported_manifest(self.root, self.tags)

    def test_legacy_and_v2_ambiguous(self):
        self.link()
        legacy = self.root / 'manifests/registry.ollama.ai/library/linkscribe-eurollm/1.7b-q8'
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes(self.raw)
        with self.assertRaisesRegex(ValueError, 'found 2'):
            read_imported_manifest(self.root, self.tags)

    def test_wrong_served_digest(self):
        self.link()
        self.tags['models'][0]['digest'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'exact local digest blob'):
            read_imported_manifest(self.root, self.tags)

    def test_legacy_file(self):
        legacy = self.root / 'manifests/registry.ollama.ai/library/linkscribe-eurollm/1.7b-q8'
        legacy.parent.mkdir(parents=True)
        legacy.write_bytes(self.raw)
        self.assertEqual(read_imported_manifest(self.root, self.tags), (legacy, self.raw, self.digest))
