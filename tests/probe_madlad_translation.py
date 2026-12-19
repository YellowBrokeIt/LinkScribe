"""Isolated MADLAD T5/CT2 CPU experiment; not an approved application backend."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, ExitStack
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

import enhancements as app
import evaluate_translation_quality as qa
from smoke_full_local_workflow import file_sha
import madlad_sentence_units
import marian_translation

REPO = 'Nextcloud-AI/madlad400-3b-mt-ct2-int8'
REV = 'aa32bbdeba7880eff2096ec044cb155a340a9400'
FILES = ('README.md', 'added_tokens.json', 'config.json', 'generation_config.json',
         'model.bin', 'shared_vocabulary.json', 'special_tokens_map.json',
         'spiece.model', 'tokenizer.json', 'tokenizer_config.json')
CASES = ('dev-el-en-people-and-roles', 'dev-en-el-bitcoin-amounts',
         'holdout-en-el-objects-and-times', 'long-en-el-community-archive',
         'long-el-en-library-meeting')
INPUT_LIMIT = 256  # Training sequence length, including target prefix and EOS.
OUTPUT_LIMIT = 512
BUDGET = 6144 * 1024**2
DOWNLOAD_LIMIT = 3_200_000_000
OPTIONS = dict(beam_size=2, max_input_length=0, max_decoding_length=OUTPUT_LIMIT,
               return_end_token=True, disable_unk=True)
CONTROL = re.compile(r'</?s>|<unk>|<2[\w-]+>')


def verify_file(path, info):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != info['size']:
        raise ValueError(f'Unexpected model file: {path.name}')
    digest = file_sha(path)
    if info.get('lfs_sha256'):
        expected = info['lfs_sha256']
        if digest != expected:
            raise ValueError(f'Published LFS checksum mismatch: {path.name}')
    else:
        blob = hashlib.sha1(f"blob {info['size']}\0".encode())
        with path.open('rb') as handle:
            while chunk := handle.read(4 * 1024**2):
                blob.update(chunk)
        if blob.hexdigest() != info['git_blob']:
            raise ValueError(f'Published Git blob mismatch: {path.name}')
    return {**info, 'sha256': digest}


def prepare(directory, manifest):
    from huggingface_hub import HfApi, snapshot_download
    if directory.exists() or manifest.exists():
        raise ValueError('Model preparation requires new paths.')
    model = HfApi(token=False).model_info(REPO, revision=REV, files_metadata=True, token=False)
    if model.sha != REV or model.gated or model.private:
        raise ValueError('Require the exact public, ungated model revision.')
    entries = {item.rfilename: item for item in model.siblings}
    specs = {name: {'size': entries[name].size, 'git_blob': entries[name].blob_id,
                    'lfs_sha256': entries[name].lfs.sha256 if entries[name].lfs else None}
             for name in FILES}
    if any(type(x['size']) is not int or x['size'] <= 0 for x in specs.values()) or sum(x['size'] for x in specs.values()) > DOWNLOAD_LIMIT:
        raise ValueError('Model download exceeds the admitted size.')
    snapshot_download(REPO, revision=REV, local_dir=directory, allow_patterns=list(FILES),
                      token=False, max_workers=2)
    qa.atomic_checkpoint(manifest, {'repo': REPO, 'revision': REV,
        'files': {name: verify_file(directory / name, specs[name]) for name in FILES}})


def identity(directory, manifest):
    data = json.loads(manifest.read_text(encoding='utf-8'))
    if data['repo'] != REPO or data['revision'] != REV or set(data['files']) != set(FILES):
        raise ValueError('Unexpected model manifest.')
    if sum(info['size'] for info in data['files'].values()) > DOWNLOAD_LIMIT:
        raise ValueError('Oversized model manifest.')
    for name in FILES:
        if verify_file(directory / name, data['files'][name]) != data['files'][name]:
            raise ValueError(f'Model changed since preparation: {name}')
    return data


def encoded(tokenizer, text, target):
    if target not in ('en', 'el') or CONTROL.search(text):
        raise app.EnhancementError('Unsupported literal model control token in source.')
    prefix = tokenizer.encode(f'<2{target}>', add_special_tokens=False)
    ids = tokenizer.encode(f'<2{target}> {text}', add_special_tokens=True)
    if (not prefix or tokenizer.unk_token_id in ids or ids[:len(prefix)] != prefix
            or ids[-1:] != [tokenizer.eos_token_id] or tokenizer.eos_token_id in ids[:-1]):
        raise app.EnhancementError('Invalid target prefix or incomplete source tokenization.')
    return tokenizer.convert_ids_to_tokens(ids)


def pieces(tokenizer, text, target):
    """Split at source boundaries, never truncate; count the actual prefixed input."""
    if CONTROL.search(text):
        raise app.EnhancementError('Unsupported literal model control token in source.')
    if not text.strip() or len(encoded(tokenizer, text.strip(), target)) <= INPUT_LIMIT:
        yield text
        return
    cut = app._translation_fragment_boundary(text, len(text) // 2)
    if not 0 < cut < len(text):
        raise app.EnhancementError('Cannot split this source within the token budget.')
    yield from pieces(tokenizer, text[:cut], target)
    yield from pieces(tokenizer, text[cut:], target)


def translate_one(engine, tokenizer, text, target, records, checkpoint):
    tokens = encoded(tokenizer, text, target)
    if len(tokens) > INPUT_LIMIT:
        raise app.EnhancementError('Source exceeds the experimental token budget.')
    entry = {'kind': 'inference', 'request': {'source': text, 'target': target,
             'source_tokens': tokens, 'options': OPTIONS.copy()}, 'raw_evidence_available': False}
    records.append(entry)
    checkpoint()
    started = time.monotonic()
    try:
        out = engine.translate_batch([tokens], **OPTIONS)
        raw = [item.hypotheses for item in out]
        entry.update(response_tokens=raw, raw_evidence_available=True)
        if len(raw) != 1 or len(raw[0]) != 1:
            raise app.EnhancementError('Incomplete native translation batch.')
        result = raw[0][0]
        if not 1 < len(result) <= OUTPUT_LIMIT or result[-1] != '</s>':
            raise app.EnhancementError('Native translation reached its limit or omitted EOS.')
        ids = tokenizer.convert_tokens_to_ids(result[:-1])
        if any(i in tokenizer.all_special_ids for i in ids):
            raise app.EnhancementError('Unexpected control or unknown token in translation.')
        translated = tokenizer.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False).strip()
        app._validate_translation_text(translated)
        if CONTROL.search(translated):
            raise app.EnhancementError('Unexpected model control token in translation.')
        entry['decoded'] = translated
        return translated
    except BaseException as exc:
        entry['error'] = {'type': type(exc).__name__, 'message': str(exc)}
        raise
    finally:
        entry['elapsed_seconds'] = round(time.monotonic() - started, 3)
        checkpoint()


@contextmanager
def experiment(engine, tokenizer, model_identity):
    """Use existing plain-path assembly and all final production validators."""
    active = None

    @contextmanager
    def observe(records, checkpoint):
        nonlocal active
        active = (records, checkpoint)
        try:
            yield
        finally:
            active = None

    def fragment(text, source, target, profile):
        if profile != 'madlad-experiment' or active is None:
            raise ValueError('Missing isolated native evaluation context.')
        if CONTROL.search(text):
            raise app.EnhancementError('Unsupported literal model control token in source.')
        return madlad_sentence_units.translate_sentence_fragments(
            tokenizer, text, source, target, pieces,
            lambda core, language: translate_one(engine, tokenizer, core, language, *active),
            app._append_translation_part)

    with ExitStack() as stack:
        for module, name, value in ((app, 'translation_backend', lambda: 'ollama'),
                                    (app, 'translation_profile', lambda: 'madlad-experiment'),
                                    (app, '_translate_plain_fragment', fragment),
                                    (qa, 'runtime_identity', lambda: model_identity),
                                    (qa, 'observe_requests', observe)):
            stack.enter_context(patch.object(module, name, value))
        yield


def run(directory, manifest, output, evidence):
    if sys.platform != 'linux' or output.exists() or evidence.exists() or output.resolve() == evidence.resolve():
        raise ValueError('Require Linux and distinct new report paths.')
    import resource
    paths = (Path(app.__file__), Path(qa.__file__), Path(__file__), qa.DEFAULT_CORPUS,
             Path(madlad_sentence_units.__file__), Path(marian_translation.__file__))
    fingerprints = lambda: {p.name: file_sha(p) for p in paths}
    result = {'complete': False, 'passed': False, 'semantic_quality': 'unreviewed',
              'whole_machine_fit_approved': False, 'source_before': fingerprints(),
              'budget_bytes': BUDGET, 'input_limit': INPUT_LIMIT, 'options': OPTIONS.copy()}
    qa.atomic_checkpoint(evidence, result)
    engine = None
    started = time.monotonic()
    try:
        import ctranslate2
        from transformers import T5TokenizerFast
        verified = identity(directory, manifest)
        tokenizer = T5TokenizerFast.from_pretrained(str(directory), local_files_only=True)
        engine = ctranslate2.Translator(str(directory), device='cpu', compute_type='int8',
                                      inter_threads=1, intra_threads=4)
        model = {**verified, 'backend': 'madlad-ct2', 'compute_type': engine.compute_type,
                 'packages': {p: importlib.metadata.version(p) for p in ('ctranslate2', 'transformers', 'tokenizers')},
                 'threads': 4, 'device': 'cpu'}
        result['model'] = model
        with experiment(engine, tokenizer, model):
            report, code = qa.evaluate(qa.DEFAULT_CORPUS, output, case_ids=CASES, fail_on_review=True)
        result.update(complete=report['complete'], evaluator_exit_code=code, counts=report['counts'],
                      translation_sha256=file_sha(output), model_unchanged=identity(directory, manifest) == verified)
    except Exception as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        if engine is not None:
            try:
                engine.unload_model()
                result['unloaded'] = not engine.model_is_loaded
            except Exception as exc:
                result['cleanup_error'] = str(exc)
        result.update(peak_process_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                      source_after=fingerprints(), elapsed_seconds=round(time.monotonic() - started, 3))
        result['passed'] = bool(result['complete'] and result.get('evaluator_exit_code') == 0
                                and result.get('model_unchanged') and result.get('unloaded')
                                and result['source_before'] == result['source_after']
                                and 0 < result['peak_process_rss_bytes'] <= BUDGET and not result.get('error'))
        qa.atomic_checkpoint(evidence, result)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'run'))
    parser.add_argument('--model-dir', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args.model_dir, args.manifest)
    else:
        if args.output is None or args.evidence is None:
            parser.error('run requires --output and --evidence')
        raise SystemExit(run(args.model_dir, args.manifest, args.output, args.evidence))
