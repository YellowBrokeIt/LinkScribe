import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from qa_full_workflow_hosted import DIGEST, MODEL, sha, stop_group, verified_inputs, verify_model


class FullWorkflowHostedTests(unittest.TestCase):
    def test_exact_model_only(self):
        valid = {'name': MODEL, 'digest': DIGEST}
        self.assertEqual(verify_model({'models': [valid]}), valid)
        for rows in ([], [valid, valid], [{'name': MODEL, 'digest': 'changed'}],
                     [{'name': 'other', 'digest': DIGEST}]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                verify_model({'models': rows})

    def test_prepared_audio_and_models(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence, work = root / 'evidence', root / 'work'
            inputs = evidence / 'inputs'
            inputs.mkdir(parents=True)
            audio = inputs / 'fixture.wav'
            audio.write_bytes(b'owned fixture')
            snapshot = work / 'hf/hub/models--Systran--faster-whisper-small/snapshots/revision'
            speaker = work / 'speaker-cache'
            snapshot.mkdir(parents=True)
            speaker.mkdir()
            for path in (snapshot / 'model.bin', speaker / 'embedding.ckpt'):
                path.write_bytes(b'pinned model')
            prep = evidence / 'preparation.json'
            prep.write_text(json.dumps({'complete': True}))
            plan = {'fixture': {'filename': audio.name, 'sha256': sha(audio)}, 'models': {
                'recognizer': {'revision': 'revision', 'repo': 'Systran/faster-whisper-small',
                               'files': {'model.bin': {'sha256': sha(snapshot / 'model.bin')}}},
                'speaker': {'files': {'embedding.ckpt': {'sha256': sha(speaker / 'embedding.ckpt')}}}}}
            recovered, manifest = verified_inputs(plan, work, evidence)
            self.assertEqual(recovered, audio)
            self.assertEqual(manifest['snapshot_directory'], str(snapshot))
            for path in (audio, snapshot / 'model.bin', speaker / 'embedding.ckpt'):
                original = path.read_bytes()
                path.write_bytes(b'changed')
                with self.subTest(path=path), self.assertRaises(ValueError):
                    verified_inputs(plan, work, evidence)
                path.write_bytes(original)
            prep.write_text(json.dumps({'complete': False}))
            with self.assertRaises(ValueError):
                verified_inputs(plan, work, evidence)

    @unittest.skipUnless(sys.platform == 'linux', 'Linux owned process group')
    def test_owned_group_cleanup(self):
        process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)
        try:
            stop_group(process)
            self.assertIsNotNone(process.poll())
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


if __name__ == '__main__':
    unittest.main()
