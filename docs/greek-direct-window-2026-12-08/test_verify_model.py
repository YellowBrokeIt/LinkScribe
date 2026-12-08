import hashlib
import json
import unittest
from verify_model import MODEL, WEIGHTS, verify_manifest


class ModelBindingTests(unittest.TestCase):
    def inputs(self, weights=WEIGHTS):
        raw = json.dumps({'layers': [{'mediaType': 'application/vnd.ollama.image.model', 'digest': 'sha256:' + weights}]}).encode()
        digest = hashlib.sha256(raw).hexdigest()
        return raw, {'models': [{'name': MODEL, 'digest': digest}]}

    def test_exact(self):
        raw, tags = self.inputs()
        self.assertEqual(verify_manifest(raw, tags), hashlib.sha256(raw).hexdigest())

    def test_wrong_weights(self):
        with self.assertRaises(ValueError):
            verify_manifest(*self.inputs('0' * 64))

    def test_wrong_digest(self):
        raw, tags = self.inputs()
        tags['models'][0]['digest'] = '0' * 64
        with self.assertRaises(ValueError):
            verify_manifest(raw, tags)

    def test_duplicate_model(self):
        raw, tags = self.inputs()
        tags['models'] *= 2
        with self.assertRaises(ValueError):
            verify_manifest(raw, tags)

    def test_wrong_name(self):
        raw, tags = self.inputs()
        tags['models'][0]['name'] = 'other:latest'
        with self.assertRaises(ValueError):
            verify_manifest(raw, tags)

    def test_duplicate_layer(self):
        raw, tags = self.inputs()
        manifest = json.loads(raw)
        manifest['layers'] *= 2
        with self.assertRaises(ValueError):
            verify_manifest(json.dumps(manifest).encode(), tags)
