"""Source-bound three-reader harness controls; no new model inference."""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest
from test_speaker_hosted_qa import qa, protocol
from smoke_real_speakers import score

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / 'docs/speaker-three-reader-2026-12-11/hosted-plan.json'


def plan():
    return json.loads(PLAN.read_text(encoding='utf-8'))


def test_original_case_still_defaults_to_four_clips_and_two_labels():
    assert qa.fixture_contract(protocol())[:3] == ('two_speakers_returning', 2, 4)
    assert qa.fixture_contract(plan())[:3] == ('three_speakers_returning', 3, 6)


def validation_view(tmp_path, p):
    # The isolated workflow validates all source bindings on its exact checkout.
    # Ordinary future unit runs must not claim that later code is that snapshot.
    p = deepcopy(p)
    p['source_files'] = [row for row in p['source_files'] if row['path'] == qa.THREE_READER_EVIDENCE]
    path = tmp_path / 'plan.json'
    path.write_text(json.dumps(p), encoding='utf-8')
    return path


def test_three_reader_source_bound_plan_and_limits(tmp_path):
    p = qa.validate(validation_view(tmp_path, plan()))
    old = protocol()
    for key in ('models', 'runtime_packages', 'rss_limit_bytes', 'maximum_cpus',
                'phase_seconds', 'total_worker_seconds', 'recognition_contract', 'worker_environment'):
        assert p[key] == old[key]
    assert p['fixture']['sample_count'] == 790080
    assert p['fixture']['duration_seconds'] == 49.38
    assert p['controlled_fixture_criteria']['speaker_count'] == 3


@pytest.mark.parametrize('change', ['hash', 'order', 'reference', 'count', 'purity', 'protocol'])
def test_cannot_change_frozen_three_reader_case(tmp_path, change):
    p = plan()
    if change == 'hash': p['fixture']['sha256'] = '0' * 64
    elif change == 'order': p['fixture']['sources'].reverse()
    elif change == 'reference': p['fixture']['reference_intervals'][0]['end'] -= 0.1
    elif change == 'count': p['fixture']['sample_count'] -= 1
    elif change == 'purity': p['controlled_fixture_criteria']['minimum_permutation_matched_label_purity'] = 0.9
    else: p['protocol'] = 'arbitrary'
    with pytest.raises(ValueError):
        qa.validate(validation_view(tmp_path, p))


def test_six_clip_construction_matches_frozen_interval_geometry(tmp_path):
    p = plan()['fixture']
    old = json.loads((ROOT / qa.THREE_READER_EVIDENCE).read_text())['fixture']
    clips = [np.full(round(row['recorded_original_duration_seconds'] * 16000), 0.1 * (i+1), dtype=np.float32)
             for i, row in enumerate(old['sources'])]
    target = tmp_path / 'synthetic.wav'
    with pytest.raises(ValueError):
        qa.construct_fixture(p['sources'], clips, target)
    result = qa.construct_fixture(p['sources'], clips, target, expected_clips=6)
    assert result['sample_count'] == p['sample_count']
    assert result['reference_intervals'] == p['reference_intervals']
    assert result['sha256'] != p['sha256']  # Synthetic geometry, not recovered real audio.


def test_retained_actual_acoustic_result_rescores_three_labels_without_new_inference():
    p = plan()['fixture']
    old = json.loads((ROOT / 'docs/speaker-evaluation-2026-11-26/speaker-fresh-holdout-v4.json').read_text())
    row = next(item for item in old['results'] if item['id'] == 'three_speakers_returning')
    assert row['audio_sha256'] == p['sha256']
    case = {'id': p['id'], 'kind': 'clean', 'expected_speakers': 3, 'reference_intervals': p['reference_intervals']}
    assert score(case, row['result']) == row['assessment']
    broken = deepcopy(row['result'])
    broken['speaker_count'] = 2
    assert score(case, broken)['status'] == 'failed'
    assert qa.persisted_labels({'record': {'segments': [{'speaker': name} for name in
        ['Speaker 1', 'Speaker 2', 'Speaker 3', 'Unknown speaker', None, 'Speaker 2']]}}) == ['Speaker 1', 'Speaker 2', 'Speaker 3']
