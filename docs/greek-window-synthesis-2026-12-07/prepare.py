"""Bind the targeted experiment to the authentic failed run, not new fixtures."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_SHA = 'b1f9603e4683db9edd92aaf4ce46894bc446484d8b3ffc24112c2859a01678ae'
EVALUATION_SHA = 'deffd6ac592585e9d434f4457e339bbcbcc69bad4dd6457a4ab7201c4311b1ca'
PARENT = '667f7264edb4c6260dfed8372b8ecab2f3482fef'
MODEL_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
MEMBER = 'summary-evaluation.json'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(archive, output):
    if archive.stat().st_size > 4 * 1024 * 1024:
        raise ValueError('Unexpected artifact size')
    raw = archive.read_bytes()
    if digest(raw) != ARTIFACT_SHA:
        raise ValueError('Wrong artifact digest')
    with zipfile.ZipFile(archive) as z:
        matches = [i for i in z.infolist() if i.filename == MEMBER]
        if len(matches) != 1 or matches[0].file_size > 16 * 1024 * 1024:
            raise ValueError('Unexpected evaluation member')
        data = z.read(matches[0])
    if digest(data) != EVALUATION_SHA:
        raise ValueError('Wrong evaluation digest')
    report = json.loads(data)
    if report['source_before']['git_commit'] != PARENT or report['source_after']['git_commit'] != PARENT:
        raise ValueError('Wrong source checkpoint')
    for path in ('enhancements.py', 'tests/evaluate_summary_quality.py'):
        if digest((ROOT / path).read_bytes()) != report['source_before']['sha256'][path]:
            raise ValueError(f'Source drift: {path}')
    if digest((ROOT / 'tests/fixtures/summary_quality_cases.json').read_bytes()) != report['corpus_sha256']:
        raise ValueError('Fixture drift')
    for runtime in (report['runtime_before'], report['runtime_after']):
        if runtime['configured_model'] != 'qwen3:4b' or runtime['model']['digest'] != MODEL_DIGEST or runtime['version']['version'] != '0.40.12':
            raise ValueError('Unexpected historical model identity')
    output.write_bytes(data)
    print(json.dumps({'artifact_sha256': ARTIFACT_SHA, 'evaluation_sha256': EVALUATION_SHA, 'source': PARENT, 'model_digest': MODEL_DIGEST}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    prepare(args.archive, args.output)


if __name__ == '__main__':
    main()
