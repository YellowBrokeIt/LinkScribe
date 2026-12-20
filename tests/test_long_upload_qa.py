import io
import json
import shutil
import sys
import zipfile

import pytest
if sys.platform != "linux":
    pytest.skip("Linux cgroup resource harness", allow_module_level=True)
from qa_long_upload import CAP, check_windows, prepare, same_export, scope, scope_pass


def test_exact_marker_in_window_not_elsewhere():
    windows = [{'words': ['harbor', 'lighthouse'], 'start': 10, 'end': 13},
               {'words': ['harbor', 'lighthouse'], 'start': 50, 'end': 53}]
    segments = [{'start': 10, 'end': 13, 'text': 'Harbor lighthouse.'},
                {'start': 30, 'end': 32, 'text': 'Harbor lighthouse.'},
                {'start': 50, 'end': 53, 'text': 'Harbor and lighthouse.'}]
    assert [r['pass'] for r in check_windows(segments, windows, 60)] == [True, False]


@pytest.mark.parametrize('bad', [float('nan'), True, -1, 61])
def test_invalid_timestamp_rejected(bad):
    with pytest.raises(ValueError):
        check_windows([{'start': bad, 'end': 60, 'text': 'Speech'}], [], 60)


def test_out_of_order_rejected():
    with pytest.raises(ValueError):
        check_windows([{'start': 2, 'end': 3, 'text': 'Speech'},
                       {'start': 1, 'end': 2, 'text': 'Speech'}], [], 60)


def test_cgroup_requires_exact_cap_and_no_pressure(tmp_path):
    membership = tmp_path / 'membership'
    membership.write_text('0::/workload\n')
    leaf = tmp_path / 'workload'
    leaf.mkdir()
    for name, value in {'memory.max': str(CAP), 'memory.swap.max': '0', 'memory.peak': '100',
                        'memory.events': 'max 0\noom 0\noom_kill 0\n'}.items():
        (leaf / name).write_text(value)
    before = scope(tmp_path, membership)
    (leaf / 'memory.peak').write_text('200')
    assert scope_pass(before, scope(tmp_path, membership))
    (leaf / 'memory.events').write_text('max 1\noom 0\noom_kill 0\n')
    assert not scope_pass(before, scope(tmp_path, membership))
    (leaf / 'memory.events').write_text('max 0\noom 0\noom_kill 0\n')
    (leaf / 'memory.swap.max').write_text('1')
    assert not scope_pass(before, scope(tmp_path, membership))
    membership.write_text('0::/../workload\n')
    with pytest.raises(ValueError):
        scope(tmp_path, membership)


@pytest.mark.skipif(not all(shutil.which(x) for x in ('ffmpeg', 'ffprobe')) or not (shutil.which('espeak-ng') or shutil.which('espeak')), reason='local synthesis tools unavailable')
def test_native_small_fixture_exact_duration_and_no_overwrite(tmp_path):
    work, evidence = tmp_path / 'work', tmp_path / 'evidence'
    result = prepare(work, evidence, anchors=('harbor lighthouse', 'winter garden'), block_seconds=40)
    assert result['duration_seconds'] == 80 and len(result['windows']) == 4
    assert [w['start'] for w in result['windows']] == [3, 28, 43, 68]
    assert all(w['start'] < w['end'] < (i//2+1)*40 for i, w in enumerate(result['windows']))
    assert result == json.loads((evidence / 'fixture.json').read_text())
    with pytest.raises(FileExistsError):
        prepare(work, evidence, anchors=('harbor lighthouse',), block_seconds=40)


def test_broad_hallucination_cannot_satisfy_multiple_windows():
    windows = [{'words': ['harbor', 'lighthouse'], 'start': 10, 'end': 13},
               {'words': ['harbor', 'lighthouse'], 'start': 50, 'end': 53}]
    segments = [{'start': 0, 'end': 60, 'text': 'Harbor lighthouse.'}]
    assert [r['pass'] for r in check_windows(segments, windows, 60)] == [False, False]


def test_restart_zip_compares_members_not_header_timestamps():
    def archive(year, payload):
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as z:
            z.writestr(zipfile.ZipInfo('transcript.txt', (year, 1, 1, 0, 0, 0)), payload)
        return output.getvalue()
    first, second = archive(2020, 'same'), archive(2022, 'same')
    assert first != second and same_export('zip', first, second)
    assert not same_export('zip', first, archive(2022, 'changed'))
    assert not same_export('txt', b'first', b'second')
