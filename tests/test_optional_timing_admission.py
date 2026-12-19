"""Optional fixed-text timing admission; constructed native boundary responses."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

import app
import asr_timing
import library


SOURCE = [{'start': 0.0, 'end': 1.0, 'text': 'Πρώτο.'},
          {'start': 2.0, 'end': 3.0, 'text': 'Δεύτερο.'}]
TIMED = [{'start': 0.1, 'end': 1.1, 'text': 'Πρώτο.', '_words': []},
         {'start': 2.1, 'end': 3.1, 'text': 'Δεύτερο.', '_words': []}]


class Audio:
    def __len__(self):
        return 64000

    def any(self):
        return True


@pytest.mark.parametrize('case', [
    'valid', 'equal-overlapping-starts', 'backwards', 'outside', 'changed-text',
    'warnings-string', 'warnings-object', 'warnings-nonstring', 'warnings-unicode',
    'warnings-length', 'warnings-count', 'warnings-reserve', 'provenance-list', 'provenance-secret',
    'provenance-nan', 'provenance-size', 'missing-warnings', 'missing-provenance',
])
def test_optional_timing_report_admission(monkeypatch, case):
    native = [SimpleNamespace(**s, tokens=[1, 2], seek=0, no_speech_prob=0.0)
              for s in SOURCE]
    engine = SimpleNamespace(transcribe=lambda *a, **kw: (iter(native), SimpleNamespace(language='el')))
    monkeypatch.setattr(app, '_decode_bounded_audio', lambda *a, **kw: Audio())
    monkeypatch.setattr(app, '_whisper_model', lambda *a: engine)
    report = asr_timing.TimingResult(deepcopy(TIMED), ['Estimated timing.'], {'status': 'estimated'})
    if case == 'equal-overlapping-starts':
        report.segments[1]['start'] = report.segments[0]['start']
    elif case == 'backwards': report.segments[1]['start'] = 0.05
    elif case == 'outside': report.segments[1]['end'] = 4.1
    elif case == 'changed-text': report.segments[1]['text'] = 'Λάθος.'
    elif case == 'warnings-string': report.warnings = 'Estimated timing.'
    elif case == 'warnings-object': report.warnings = {'note': 'Estimated timing.'}
    elif case == 'warnings-nonstring': report.warnings = [False]
    elif case == 'warnings-unicode': report.warnings = ['\ud800']
    elif case == 'warnings-length': report.warnings = ['x' * 4097]
    elif case == 'warnings-count': report.warnings = ['x'] * 101
    elif case == 'warnings-reserve': report.warnings = ['x'] * 94
    elif case == 'provenance-list': report.provenance = []
    elif case == 'provenance-secret': report.provenance['token'] = 'synthetic-not-a-secret'
    elif case == 'provenance-nan': report.provenance['x'] = float('nan')
    elif case == 'provenance-size': report.provenance['x'] = ['α' * 4096] * 5
    elif case == 'missing-warnings': report = SimpleNamespace(segments=report.segments, provenance=report.provenance)
    elif case == 'missing-provenance': report = SimpleNamespace(segments=report.segments, warnings=report.warnings)
    monkeypatch.setattr(asr_timing, 'align_fixed_segments', lambda *a, **kw: report)
    result = app._recognize(Path('fixture.wav'), 'el', 'small', speaker_timing=True)
    assert result.segments == SOURCE
    if case in {'valid', 'equal-overlapping-starts'}:
        assert result.speaker_segments == report.segments
        assert result.warnings == report.warnings
        assert result.asr_provenance['speaker_timing'] == report.provenance
    else:
        fallback = asr_timing.unavailable(SOURCE)
        assert result.speaker_segments == fallback.segments
        assert result.warnings == fallback.warnings
        assert result.asr_provenance['speaker_timing'] == fallback.provenance
    assert result.asr_provenance['engine'] == 'faster-whisper'
    assert result.asr_provenance['model'] == 'small'
    library._processing_metadata_json({'asr': result.asr_provenance, 'warnings': result.warnings})
