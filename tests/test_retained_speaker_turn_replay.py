"""Replay the original actual two-reader backend output, not fresh inference."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements


def test_retained_actual_two_reader_labels_and_observed_times_are_unchanged(monkeypatch):
    report_path = (Path(__file__).resolve().parents[1] /
        'docs/hosted-speaker-f2ebd04-2026-11-28/hosted/artifact/speaker-app-report.json')
    assert hashlib.sha256(report_path.read_bytes()).hexdigest() == 'aebd6acac5cb2ce461d985443a7d3a3bc1f958f632fe4b782e46372b1fdb5299'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    call = report['actual_speaker_calls'][0]
    acoustic = report['acoustic_analysis_calls'][0]['result']
    source = deepcopy(call['input_segments'])
    before = deepcopy(acoustic)
    monkeypatch.setattr(enhancements, 'speaker_backend', lambda: 'speechbrain')
    monkeypatch.setattr(enhancements, '_public_speaker_analysis', lambda path: acoustic)
    output = enhancements.assign_speakers(Path('retained.wav'), source, include_report=True)
    expected = deepcopy(call['result'])
    # The cumulative pre-existing short-overlap protection records a new
    # relative tolerance in provenance; do not claim the old report had it.
    expected['provenance']['settings']['alignment']['secondary_voice_tolerance_observed_speech_share'] = .15
    assert output == expected
    assert source == call['input_segments'] and acoustic == before
    assert len(output['segments']) == 19
    assert sum(row['speaker'] == 'Unknown speaker' for row in output['segments']) == 7
