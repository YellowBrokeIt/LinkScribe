"""Exercise the historical dropped-clause retry, not another six-case run."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import time

SOURCE = ('Η Νεφέλη διόρθωσε μια λέξη στο κείμενο απομαγνητοφώνησης του μαθήματος κεραμικής. '
          'Δεν άλλαξε την ηχογράφηση.')
FIRST = 'Nefeli corrected a word in the transcription text of the pottery course.'
MODEL_SHA256 = '66bc596962b53f56ea1e9412fb1612b6b2b4c405c99dd92709a62dbe3f5d240d'


def capture(mt, engine, source_sp, target_sp):
    """Use actual production retry; separately explore constrained native decoding."""
    calls = []

    class Observer:
        def translate_batch(self, tokens, **options):
            record = {'source_tokens': tokens, 'options': options, 'hypotheses': []}
            calls.append(record)
            result = engine.translate_batch(tokens, **options)
            record['hypotheses'] = [[list(h) for h in row.hypotheses] for row in result]
            return result

    observer = Observer()
    if not mt._negative_context_omission(SOURCE, FIRST, 'el', 'en'):
        raise ValueError('Historical omission no longer triggers the production guard')
    report = {'source': SOURCE, 'historical_output': FIRST,
              'historical_run': 50901905026, 'historical_artifact': 17481502015,
              'semantic_quality': 'unreviewed', 'calls': calls}
    try:
        report['production_retry'] = {'output': mt._translate_batch(
            observer, source_sp, target_sp, [SOURCE], continuation_prefix=FIRST)[0]}
    except mt.TranslationError as exc:
        report['production_retry'] = {'error': str(exc)}
    tokens = source_sp.encode(SOURCE, out_type=str)
    prefix = target_sp.encode(FIRST, out_type=str)
    if not tokens or len(tokens) > mt.MAX_SOURCE_TOKENS or not prefix or len(prefix) >= mt.MAX_TARGET_TOKENS:
        raise ValueError('Historical source or prefix outside existing limits')
    # This is an isolated comparison, never a production fallback. The prefix
    # is the retained model output, not a reference answer or inserted negation.
    candidates = []
    try:
        rows = observer.translate_batch([tokens], target_prefix=[prefix], beam_size=4,
            num_hypotheses=4, length_penalty=1.0, max_decoding_length=mt.MAX_TARGET_TOKENS,
            max_input_length=0, return_end_token=True)
        if len(rows) != 1:
            raise ValueError('Unexpected constrained batch size')
        for h in rows[0].hypotheses[:4]:
            complete = bool(h and h[-1] == '</s>' and len(h) < mt.MAX_TARGET_TOKENS)
            text = target_sp.decode(h[:-1] if complete else h).strip()
            candidates.append({'text': text, 'complete': complete,
                'passes_lexical_guard': bool(complete and text and
                    len(text.encode('utf-8')) <= mt.MAX_OUTPUT_BYTES and
                    mt._extends_with_negation(FIRST, text))})
    except (RuntimeError, ValueError, MemoryError) as exc:
        report['prefix_error'] = str(exc)
    report['experimental_prefix_candidates'] = candidates
    report['production_retry_pass'] = 'output' in report['production_retry']
    return report


def main(output):
    import resource
    import sys
    import marian_translation as mt

    if not sys.platform.startswith('linux') or os.getenv('LINKSCRIBE_TRANSLATION_THREADS') != '4':
        raise ValueError('Use Linux and the existing four-thread budget')
    model = mt.model_details('el', 'en')
    if (model['model_sha256'] != MODEL_SHA256 or model['ctranslate2'] != '4.9.1'
            or model['sentencepiece'] != '0.2.1' or model['settings']['intra_threads'] != 4):
        raise ValueError('Pinned model or native runtime identity differs')
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    report = {'complete': False, 'model': model, 'whole_machine_fit_approved': False}
    with output.open('x', encoding='utf-8') as stream:
        try:
            engine, source_sp, target_sp = mt._load_model('el-en', str(mt.cache_root()), mt._threads())
            report.update(capture(mt, engine, source_sp, target_sp))
            report['complete'] = True
        except Exception as exc:
            report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
        finally:
            mt.release_model()
            report['elapsed_seconds'] = round(time.monotonic() - started, 3)
            report['peak_process_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
            report['source_sha256'] = hashlib.sha256(Path(mt.__file__).read_bytes()).hexdigest()
            report['probe_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            json.dump(report, stream, ensure_ascii=False, indent=2)
    return 0 if (report['complete'] and report.get('production_retry_pass') and
                 0 < report['peak_process_rss_bytes'] <= 6144 * 1024**2) else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    raise SystemExit(main(parser.parse_args().output))
