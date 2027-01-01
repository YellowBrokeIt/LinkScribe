import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
import tracemalloc

root = Path.cwd()
sys.path.insert(0, str(root))
import library
module_path = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location('measured_app', module_path)
app = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = app
spec.loader.exec_module(app)

with tempfile.TemporaryDirectory() as name:
    base = Path(name)
    library.DB_FILE = base / 'library.sqlite3'
    app.DATA_DIR = base / 'jobs'
    source = [{'start': i, 'end': i + 0.9, 'text': f'{i}: ' + 'The final decision was recorded and will be checked. ' * 14,
               'speaker': 'Alice'} for i in range(6000)]
    translated = [{**s, 'text': f'{i}: ' + 'Η τελική απόφαση καταγράφηκε και θα ελεγχθεί. ' * 14}
                  for i, s in enumerate(source)]
    source[-1]['text'] += '\x00 literal'
    job = app._new_job('uploaded:stress.wav', 'Bilingual stress fixture')
    started = time.monotonic()
    app._write_exports(job.id, source, 'en', 'saved', translations={'el': translated},
                       processing_metadata={'warnings': ['Earlier review notice.']})
    save_seconds = time.monotonic() - started
    save_rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in job.workdir.iterdir() if p.is_file()}
    record = library.get(job.id)
    tracemalloc.start()
    started = time.monotonic()
    app._complete_job(job.id, record)
    preview_seconds = time.monotonic() - started
    _, preview_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(json.dumps({'segments': len(source), 'source_chars': sum(len(s['text']) for s in source),
                      'translation_chars': sum(len(s['text']) for s in translated),
                      'save_seconds': round(save_seconds, 4), 'save_rss_kib': save_rss_kib,
                      'preview_peak_bytes': preview_peak, 'preview_seconds': round(preview_seconds, 5),
                      'preview_sha256': hashlib.sha256(job.preview.encode()).hexdigest(),
                      'warnings': job.warnings, 'files': hashes}, sort_keys=True))
