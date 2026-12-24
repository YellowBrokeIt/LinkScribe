"""Resource accounting must compare simultaneous samples, not separate peaks."""
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import pytest

sys.path.insert(0, str(Path(__file__).parent))
from smoke_full_local_workflow import ProcessMemory, installed_model, listening_endpoint, update_peaks


def test_combined_peak_is_concurrent_and_duplicate_pid_is_counted_once():
    state = {"sample_count": 0, "pss_available_for_every_sample": True}
    first = [{"pid": 1, "rss_bytes": 100, "pss_bytes": 80}, {"pid": 2, "rss_bytes": 20, "pss_bytes": 10}]
    update_peaks(state, [*first, first[0]], 0)
    update_peaks(state, [{"pid": 1, "rss_bytes": 80, "pss_bytes": 60},
                         {"pid": 2, "rss_bytes": 30, "pss_bytes": 25}], 1)
    assert state["peak_rss_sample"]["rss_bytes"] == 120  # Not 100+30 or duplicated PID 1.
    assert state["peak_pss_sample"]["pss_bytes"] == 90
    assert state["sample_count"] == 2


def test_partial_pss_is_not_reported_as_complete_process_tree_memory():
    state = {"sample_count": 0, "pss_available_for_every_sample": True}
    update_peaks(state, [{"pid": 1, "rss_bytes": 100, "pss_bytes": 80},
                         {"pid": 2, "rss_bytes": 20, "pss_bytes": None}], 0)
    assert state["peak_rss_sample"]["rss_bytes"] == 120
    assert state["pss_available_for_every_sample"] is False
    assert state.get("peak_pss_sample") is None


def test_model_identity_accepts_exact_or_latest_but_never_missing_digest():
    tags = {"models": [{"name": "qwen3:latest", "digest": "summary"},
                       {"name": "translategemma:4b", "digest": "translation"}]}
    assert installed_model(tags, "qwen3")["digest"] == "summary"
    assert installed_model(tags, "translategemma:4b")["digest"] == "translation"
    with pytest.raises(ValueError, match="not installed"):
        installed_model(tags, "translategemma:12b")
    with pytest.raises(ValueError, match="digest"):
        installed_model({"models": [{"name": "qwen3:latest"}]}, "qwen3")


def test_wrong_daemon_listener_cannot_support_combined_memory_claim():
    listener = SimpleNamespace(status="LISTEN", laddr=SimpleNamespace(ip="127.0.0.1", port=11435))
    with pytest.raises(ValueError, match="not listening"):
        listening_endpoint([listener], "http://127.0.0.1:11434")
    listener.laddr.port = 11434
    assert listening_endpoint([listener], "http://127.0.0.1:11434") == [{"address": "127.0.0.1", "port": 11434}]
    listener.laddr.ip = "192.168.1.10"
    with pytest.raises(ValueError, match="not listening"):
        listening_endpoint([listener], "http://127.0.0.1:11434")


def test_unstopped_sampler_cannot_publish_complete_final_memory():
    sampler = object.__new__(ProcessMemory)
    sampler.stopped = threading.Event()
    sampler.lock = threading.Lock()
    sampler.accept_samples = True
    sampler.state = {"sample_count": 1, "endpoint_verified": True,
                     "errors": [], "pss_available_for_every_sample": True}
    sampler.thread = SimpleNamespace(join=lambda timeout: None, is_alive=lambda: True)
    sampler.stop()
    assert sampler.accept_samples is False
    assert sampler.snapshot()["measurement_complete"] is False
    assert "did not stop" in sampler.state["errors"][0]


def test_exact_rss_budget_never_accepts_rounded_overrun():
    from smoke_full_local_workflow import rss_budget_passed
    boundary = 6 * 1024 ** 2
    for delta, expected in ((-1, True), (0, True), (1, False), (50000, False)):
        report = {"peak_rss_sample": {"rss_bytes": boundary + delta},
                  "peak_combined_rss_mib": 6.0}
        assert rss_budget_passed(report, 6.0) is expected
    assert rss_budget_passed({}, 6.0) is False
    assert rss_budget_passed({}, None) is None


def test_system_memory_keeps_baseline_minimum_available_and_peak_swap():
    from smoke_full_local_workflow import record_system_memory
    state = {}
    for i, (available, swap) in enumerate(((800, 10), (200, 30), (700, 20))):
        record_system_memory(state, SimpleNamespace(total=1000, available=available),
                             SimpleNamespace(total=100, used=swap), i)
    assert state["sample_count"] == 3
    assert state["first_sample"]["available_bytes"] == 800
    assert state["last_sample"]["available_bytes"] == 700
    assert state["min_available_sample"]["available_bytes"] == 200
    assert state["max_swap_used_sample"]["swap_used_bytes"] == 30
    assert state["capacity_changed"] is False
    record_system_memory(state, SimpleNamespace(total=1100, available=800),
                         SimpleNamespace(total=100, used=0), 3)
    assert state["capacity_changed"] is True


def test_invalid_system_memory_does_not_create_successful_sample():
    from smoke_full_local_workflow import record_system_memory
    for available, swap in ((1001, 0), (-1, 0), (500, 101), (True, 0)):
        state = {}
        with pytest.raises(ValueError):
            record_system_memory(state, SimpleNamespace(total=1000, available=available),
                                 SimpleNamespace(total=100, used=swap), 0)
        assert not state


def test_system_memory_snapshot_and_incomplete_scope():
    from smoke_full_local_workflow import record_system_memory
    state = {}
    record_system_memory(state, SimpleNamespace(total=1000, available=800),
                         SimpleNamespace(total=100, used=10), 0)
    assert state["sample_count"] == 1
    assert state["first_sample"]["total_bytes"] == 1000
    sampler = object.__new__(ProcessMemory)
    sampler.lock = threading.Lock()
    sampler.state = {"sample_count": 2, "endpoint_verified": True, "sampler_stopped": True,
                     "errors": [], "pss_available_for_every_sample": True,
                     "system_memory": state}
    snapshot = sampler.snapshot()
    assert snapshot["measurement_complete"] is True
    assert snapshot["system_memory"]["measurement_complete"] is False
    sampler.state["sample_count"] = 1
    snapshot = sampler.snapshot()
    assert snapshot["system_memory"]["measurement_complete"] is True
    assert snapshot["system_memory"]["whole_machine_fit_approved"] is False


def test_system_sampling_failure_does_not_forge_complete_host_measurement():
    def process(pid):
        return SimpleNamespace(pid=pid, is_running=lambda: True, create_time=lambda: 1,
            children=lambda recursive: [], memory_info=lambda: SimpleNamespace(rss=100),
            memory_full_info=lambda: SimpleNamespace(pss=80), name=lambda: 'controlled')

    def unavailable():
        raise OSError('controlled system counter failure')

    sampler = object.__new__(ProcessMemory)
    sampler.self_process = process(1)
    sampler.daemon = process(2)
    sampler.daemon_created = 1
    sampler.started = 0
    sampler.lock = threading.Lock()
    sampler.accept_samples = True
    sampler.state = {"sample_count": 0, "endpoint_verified": True, "sampler_stopped": True,
                     "errors": [], "pss_available_for_every_sample": True,
                     "system_memory": {"errors": []}}
    sampler.psutil = SimpleNamespace(virtual_memory=lambda: SimpleNamespace(total=1000, available=800),
        swap_memory=lambda: SimpleNamespace(total=100, used=10))
    sampler.sample()
    assert sampler.snapshot()["system_memory"]["measurement_complete"] is True
    sampler.psutil.virtual_memory = unavailable
    sampler.sample()
    report = sampler.snapshot()
    assert report["measurement_complete"] is True and report["sample_count"] == 2
    assert report["system_memory"]["measurement_complete"] is False
    assert report["system_memory"]["errors"] == ['OSError']
    assert report["system_memory"]["sample_count"] == 1


@pytest.mark.skipif(sys.platform != "linux", reason="Linux cgroup namespace paths")
def test_shared_cgroup_memory_reads_visible_ancestor_and_not_host(tmp_path):
    from smoke_full_local_workflow import shared_cgroup_memory, record_cgroup_memory
    proc = tmp_path / 'proc'
    mount = tmp_path / 'mount'
    leaf = mount / 'job'
    leaf.mkdir(parents=True)
    for directory, limit, current in ((mount, '1000', '850'), (leaf, 'max', '400')):
        (directory / 'memory.max').write_text(limit)
        (directory / 'memory.current').write_text(current)
    for pid in (42, 43):
        p = proc / str(pid)
        (p / 'ns').mkdir(parents=True)
        (p / 'ns/mnt').symlink_to('mnt:[1]')
        (p / 'ns/cgroup').symlink_to('cgroup:[2]')
        (p / 'root').mkdir()
        (p / 'root/cg').symlink_to(mount, target_is_directory=True)
        (p / 'cgroup').write_text('0::/tenant/job\n')
        (p / 'mountinfo').write_text('1 2 0:1 /tenant /cg rw - cgroup2 cgroup rw\n')
    sample = shared_cgroup_memory([42, 43, 42], proc)
    assert sample['leaf_current_bytes'] == 400
    assert sample['visible_limit_bytes'] == 1000
    assert sample['visible_headroom_bytes'] == 150
    state = {}
    record_cgroup_memory(state, sample, 0)
    (mount / 'memory.current').write_text('990')
    (leaf / 'memory.current').write_text('500')
    record_cgroup_memory(state, shared_cgroup_memory([42, 43], proc), 1)
    assert state['peak_leaf_sample']['leaf_current_bytes'] == 500
    assert state['min_headroom_sample']['visible_headroom_bytes'] == 10
    assert not state['scope_or_limit_changed']
    (mount / 'memory.max').write_text('950')
    record_cgroup_memory(state, shared_cgroup_memory([42, 43], proc), 2)
    assert state['scope_or_limit_changed']
    assert state['min_headroom_sample']['visible_headroom_bytes'] == -40
    (proc / '43/cgroup').write_text('0::/tenant/other\n')
    with pytest.raises(ValueError, match='do not share'):
        shared_cgroup_memory([42, 43], proc)
    (proc / '42/cgroup').write_text('0::/tenant/../escape\n')
    with pytest.raises(ValueError, match='safe unified'):
        shared_cgroup_memory([42], proc)
    (proc / '42/cgroup').write_text('0::/tenant/job\n')
    (leaf / 'memory.current').unlink()
    with pytest.raises(OSError):
        shared_cgroup_memory([42], proc)


def test_cgroup_snapshot_is_separate_and_requires_every_sample():
    sampler = object.__new__(ProcessMemory)
    sampler.lock = threading.Lock()
    sampler.state = {'sample_count': 2, 'endpoint_verified': True, 'sampler_stopped': True,
                     'errors': [], 'pss_available_for_every_sample': True,
                     'cgroup_memory': {'sample_count': 1, 'errors': []}}
    assert sampler.snapshot()['measurement_complete'] is True
    assert sampler.snapshot()['cgroup_memory']['measurement_complete'] is False
    sampler.state['cgroup_memory']['sample_count'] = 2
    assert sampler.snapshot()['cgroup_memory']['measurement_complete'] is True
    assert not sampler.snapshot()['cgroup_memory']['whole_machine_fit_approved']
    sampler.state['cgroup_memory']['scope_or_limit_changed'] = True
    assert not sampler.snapshot()['cgroup_memory']['measurement_complete']


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux cgroup namespace paths')
def test_shared_cgroup_events_are_bound_to_actual_target_mount_and_visible_ancestors(tmp_path):
    from smoke_full_local_workflow import shared_cgroup_memory, record_cgroup_memory
    proc = tmp_path / 'proc'
    mount = tmp_path / 'mount'
    leaf = mount / 'job'
    leaf.mkdir(parents=True)
    for directory in (mount, leaf):
        (directory / 'memory.max').write_text('1000')
        (directory / 'memory.current').write_text('400')
        (directory / 'memory.events').write_text('low 0\nhigh 7\nmax 9\noom 2\noom_kill 1\n')
    p = proc / '42'
    (p / 'ns').mkdir(parents=True)
    (p / 'ns/mnt').symlink_to('mnt:[1]')
    (p / 'ns/cgroup').symlink_to('cgroup:[2]')
    (p / 'root').mkdir()
    (p / 'root/cg').symlink_to(mount, target_is_directory=True)
    (p / 'cgroup').write_text('0::/tenant/job\n')
    (p / 'mountinfo').write_text('1 2 0:1 /tenant /cg rw - cgroup2 cgroup rw\n')
    state = {}
    sample = shared_cgroup_memory([42], proc)
    record_cgroup_memory(state, sample, 0)
    (mount / 'memory.events').write_text('low 0\nhigh 10\nmax 11\noom 3\noom_kill 2\n')
    record_cgroup_memory(state, shared_cgroup_memory([42], proc), 1)
    events = state['events']
    assert events['sample_count'] == 2
    assert not events['errors']
    assert events['last_sample']['rows'][0]['group'] == '/tenant/job'
    sampler = object.__new__(ProcessMemory)
    sampler.lock = threading.Lock()
    sampler.state = {'sample_count': 2, 'endpoint_verified': True, 'sampler_stopped': True,
                     'errors': [], 'pss_available_for_every_sample': True, 'cgroup_memory': state}
    report = sampler.snapshot()['cgroup_memory']['events']
    assert report['measurement_complete']
    assert report['counter_deltas'] == {
        '/tenant/job': {'low': 0, 'high': 0, 'max': 0, 'oom': 0, 'oom_kill': 0},
        '/tenant': {'low': 0, 'high': 3, 'max': 2, 'oom': 1, 'oom_kill': 1},
    }
    # Missing event files never invalidate independently measured memory usage,
    # but must not be reported as a successful zero-event observation.
    (leaf / 'memory.events').unlink()
    record_cgroup_memory(state, shared_cgroup_memory([42], proc), 2)
    sampler.state['sample_count'] = 3
    report = sampler.snapshot()['cgroup_memory']
    assert report['measurement_complete']
    assert not report['events']['measurement_complete']
    assert report['events']['counter_deltas'] is None
    assert report['events']['errors']


def _pressure_sample(count, *, identity=(1, 2), keys=None):
    counters = {'low': 0, 'high': count, 'max': 0, 'oom': 0, 'oom_kill': 0}
    if keys is not None:
        counters = {key: counters[key] for key in keys}
    return {'scope': ['mnt:[1]', 'cgroup:[2]', '/job', '/'],
            'hierarchy': [{'group': '/job', 'limit_bytes': 1000, 'current_bytes': 100}],
            'leaf_current_bytes': 100, 'visible_limit_bytes': 1000, 'visible_headroom_bytes': 900,
            'event_observation': {'rows': [{'group': '/job', 'identity': list(identity),
                                            'counters': counters}], 'errors': []}}


@pytest.mark.parametrize('middle', [_pressure_sample(2), _pressure_sample(8, identity=(1, 3)),
                                  _pressure_sample(8, keys=['high', 'max', 'oom', 'oom_kill'])])
def test_cgroup_events_never_hide_transient_counter_reset_or_identity_change(middle):
    from smoke_full_local_workflow import record_cgroup_memory
    state = {}
    for i, sample in enumerate((_pressure_sample(7), middle, _pressure_sample(10))):
        record_cgroup_memory(state, sample, i)
    sampler = object.__new__(ProcessMemory)
    sampler.lock = threading.Lock()
    sampler.state = {'sample_count': 3, 'endpoint_verified': True, 'sampler_stopped': True,
                     'errors': [], 'pss_available_for_every_sample': True, 'cgroup_memory': state}
    events = sampler.snapshot()['cgroup_memory']['events']
    assert events['counter_reset_or_scope_change']
    assert not events['measurement_complete']
    assert events['counter_deltas'] is None


@pytest.mark.parametrize('text', ['high 0\nmax 0\noom 0\n',
                                  'low 0\nhigh -1\nmax 0\noom 0\noom_kill 0\n',
                                  'low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\nhigh 1\n'])
def test_invalid_cgroup_event_file_is_not_zero(tmp_path, text):
    from smoke_full_local_workflow import read_cgroup_event_counters
    (tmp_path / 'memory.events').write_text(text)
    with pytest.raises(ValueError):
        read_cgroup_event_counters(tmp_path)


def test_event_delta_not_reported_before_sampler_has_stopped():
    from smoke_full_local_workflow import record_cgroup_memory
    state = {}
    record_cgroup_memory(state, _pressure_sample(0), 0)
    record_cgroup_memory(state, _pressure_sample(1), 1)
    sampler = object.__new__(ProcessMemory)
    sampler.lock = threading.Lock()
    sampler.state = {'sample_count': 2, 'endpoint_verified': True, 'sampler_stopped': False,
                     'errors': [], 'pss_available_for_every_sample': True, 'cgroup_memory': state}
    events = sampler.snapshot()['cgroup_memory']['events']
    assert not events['measurement_complete']
    assert events['counter_deltas'] is None


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux cgroup namespace paths')
def test_cgroup_snapshot_keeps_observed_scope_after_runner_exit(tmp_path, monkeypatch):
    import shutil
    import smoke_full_local_workflow as monitor
    proc = tmp_path / 'proc'
    mount = tmp_path / 'mount'
    leaf = mount / 'job'
    leaf.mkdir(parents=True)
    (leaf / 'memory.max').write_text('1000')
    (leaf / 'memory.current').write_text('400')
    (leaf / 'memory.events').write_text('low 0\nhigh 7\nmax 9\noom 2\noom_kill 1\n')
    # The short-lived runner has the smaller PID; do not use it as mount anchor.
    for pid in (42, 43):
        p = proc / str(pid)
        (p / 'ns').mkdir(parents=True)
        (p / 'ns/mnt').symlink_to('mnt:[1]')
        (p / 'ns/cgroup').symlink_to('cgroup:[2]')
        (p / 'root').mkdir()
        (p / 'root/cg').symlink_to(mount, target_is_directory=True)
        (p / 'cgroup').write_text('0::/tenant/job\n')
        (p / 'mountinfo').write_text('1 2 0:1 /tenant/job /cg/job rw - cgroup2 cgroup rw\n')
    scopes = {pid: monitor.process_cgroup_scope(pid, proc) for pid in (42, 43)}
    shutil.rmtree(proc / '42')
    with pytest.raises(OSError):
        monitor.shared_cgroup_memory([42, 43], proc)
    sample = monitor.shared_cgroup_memory([42, 43], proc, observed_scopes=scopes, anchor_pid=43)
    assert sample['leaf_current_bytes'] == 400
    assert sample['visible_limit_bytes'] == 1000
    assert sample['event_observation']['rows'][0]['counters']['high'] == 7
    with pytest.raises(ValueError, match='Missing cgroup scope'):
        monitor.shared_cgroup_memory([42, 43], proc, observed_scopes={43: scopes[43]}, anchor_pid=43)
    with pytest.raises(ValueError, match='anchor was not measured'):
        monitor.shared_cgroup_memory([42, 43], proc, observed_scopes=scopes, anchor_pid=44)
    with pytest.raises(ValueError, match='do not share'):
        monitor.shared_cgroup_memory([42, 43], proc,
            observed_scopes={**scopes, 42: ('mnt:[1]', 'cgroup:[2]', '0::/other\n')}, anchor_pid=43)
    # A migration of the live anchor during hierarchy acquisition invalidates the observation.
    original = monitor.read_cgroup_event_counters
    def migrate(directory):
        result = original(directory)
        (proc / '43/cgroup').write_text('0::/other\n')
        return result
    monkeypatch.setattr(monitor, 'read_cgroup_event_counters', migrate)
    with pytest.raises(ValueError, match='anchor changed scope'):
        monitor.shared_cgroup_memory([42, 43], proc, observed_scopes=scopes, anchor_pid=43)


@pytest.mark.parametrize('bad_scope', [None, 'unavailable', 'reused'])
def test_sampler_binds_every_rss_entry_to_observed_scope(monkeypatch, bad_scope):
    import smoke_full_local_workflow as monitor
    scope = ('mnt:[1]', 'cgroup:[2]', '0::/job\n')
    events = []
    def process(pid, children=()):
        return SimpleNamespace(pid=pid, is_running=lambda: not (pid == 3 and bad_scope == 'reused'),
            create_time=lambda: 1, children=lambda recursive: children,
            memory_info=lambda: SimpleNamespace(rss=100),
            memory_full_info=lambda: SimpleNamespace(pss=80), name=lambda: 'controlled')
    def observe(pid):
        events.append(('scope', pid))
        if pid == 3 and bad_scope == 'unavailable':
            raise FileNotFoundError('runner exited before observation')
        return scope
    def hierarchy(pids, *, observed_scopes, anchor_pid):
        events.append(('hierarchy', anchor_pid))
        assert set(pids) == {1, 2, 3} and observed_scopes == {pid: scope for pid in pids}
        return _pressure_sample(0)
    monkeypatch.setattr(monitor, 'process_cgroup_scope', observe)
    monkeypatch.setattr(monitor, 'shared_cgroup_memory', hierarchy)
    sampler = object.__new__(ProcessMemory)
    sampler.self_process = process(1, (process(3),))
    sampler.daemon = process(2)
    sampler.daemon_created = 1
    sampler.started = 0
    sampler.lock = threading.Lock()
    sampler.accept_samples = True
    sampler.state = {'sample_count': 0, 'endpoint_verified': True, 'sampler_stopped': True,
                     'errors': [], 'pss_available_for_every_sample': True, 'system_memory': {'errors': []}}
    sampler.psutil = SimpleNamespace(virtual_memory=lambda: SimpleNamespace(total=1000, available=800),
        swap_memory=lambda: SimpleNamespace(total=100, used=10))
    sampler.sample()
    report = sampler.snapshot()
    assert report['measurement_complete'] and report['peak_rss_sample']['rss_bytes'] == 300
    if bad_scope is None:
        assert events == [('scope', 1), ('scope', 1), ('scope', 3), ('scope', 3),
                          ('scope', 2), ('scope', 2), ('hierarchy', 1)]
        assert report['cgroup_memory']['events']['measurement_complete']
    else:
        assert events == [('scope', 1), ('scope', 1), ('scope', 3), ('scope', 2), ('scope', 2)]
        assert not report['cgroup_memory']['events']['measurement_complete']
        assert report['cgroup_memory']['events']['counter_deltas'] is None
        assert report['cgroup_memory']['errors'] == ['Process scope acquisition: before RSS: ' +
            ('FileNotFoundError' if bad_scope == 'unavailable' else 'ValueError')]


@pytest.mark.parametrize('outcome', ['live_missing', 'migration', 'identity_lost', 'unchanged'])
def test_scope_confirmation_does_not_hide_live_errors(monkeypatch, outcome):
    import psutil
    import smoke_full_local_workflow as monitor
    before = ('mnt:[1]', 'cgroup:[2]', '0::/job\n')
    process = SimpleNamespace(pid=42, is_running=lambda: outcome != 'identity_lost',
                              status=lambda: psutil.STATUS_RUNNING)
    def observe(pid):
        assert pid == 42
        if outcome == 'live_missing':
            raise FileNotFoundError('missing live namespace')
        return before if outcome == 'unchanged' else (*before[:2], '0::/other\n')
    monkeypatch.setattr(monitor, 'process_cgroup_scope', observe)
    if outcome == 'unchanged':
        assert monitor.confirm_sampled_cgroup_scope(process, before, psutil) == before
    else:
        with pytest.raises(FileNotFoundError if outcome == 'live_missing' else ValueError):
            monitor.confirm_sampled_cgroup_scope(process, before, psutil)


@pytest.mark.skipif(sys.platform != 'linux', reason='requires Linux proc namespaces')
@pytest.mark.parametrize('reap', [False, True])
def test_real_child_exit_after_resident_read_retains_observed_scope(monkeypatch, reap):
    import subprocess
    import psutil
    import smoke_full_local_workflow as monitor
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    try:
        process = psutil.Process(child.pid)
        observe = monitor.process_cgroup_scope
        before = observe(child.pid)
        assert process.memory_info().rss > 0
        def exit_then_observe(pid):
            child.terminate()
            if reap:
                child.wait(timeout=5)
            else:
                import time
                deadline = time.monotonic() + 5
                while process.status() != psutil.STATUS_ZOMBIE:
                    assert time.monotonic() < deadline
                    time.sleep(.005)
            # Actually read proc; do not synthesize the missing namespace.
            return observe(pid)
        monkeypatch.setattr(monitor, 'process_cgroup_scope', exit_then_observe)
        assert monitor.confirm_sampled_cgroup_scope(process, before, psutil) == before
    finally:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=5)


@pytest.mark.parametrize('status,rss,pss,identity,required,omit', [
    ('zombie', 0, 0, True, False, True),
    ('running', 0, 0, True, False, False),
    ('zombie', 1, 0, True, False, False),
    ('zombie', 0, None, True, False, False),
    ('zombie', 0, 0, False, False, False),
    ('zombie', 0, 0, True, True, False),
])
def test_missing_initial_scope_only_omits_confirmed_zero_resident_zombie(
        monkeypatch, status, rss, pss, identity, required, omit):
    import psutil
    import smoke_full_local_workflow as monitor
    scope = ('mnt:[1]', 'cgroup:[2]', '0::/job\n')
    bad_pid = 2 if required else 3
    def process(pid, children=()):
        bad = pid == bad_pid
        return SimpleNamespace(pid=pid, is_running=lambda: identity if bad else True,
            create_time=lambda: 1, children=lambda recursive: children,
            memory_info=lambda: SimpleNamespace(rss=rss if bad else 100),
            memory_full_info=lambda: SimpleNamespace(pss=pss if bad else 80),
            name=lambda: 'controlled', status=lambda: status if bad else 'running')
    def observe(pid):
        if pid == bad_pid:
            raise FileNotFoundError('missing namespace')
        return scope
    def hierarchy(pids, *, observed_scopes, anchor_pid):
        assert omit and set(pids) == {1, 2}
        assert observed_scopes == {1: scope, 2: scope}
        return _pressure_sample(0)
    monkeypatch.setattr(monitor, 'process_cgroup_scope', observe)
    monkeypatch.setattr(monitor, 'shared_cgroup_memory', hierarchy)
    sampler = object.__new__(ProcessMemory)
    sampler.self_process = process(1, (process(3),))
    sampler.daemon = process(2)
    sampler.daemon_created = 1
    sampler.started = 0
    sampler.lock = threading.Lock()
    sampler.accept_samples = True
    sampler.state = {'sample_count': 0, 'endpoint_verified': True, 'sampler_stopped': True,
                     'errors': [], 'pss_available_for_every_sample': True, 'system_memory': {'errors': []}}
    sampler.psutil = SimpleNamespace(virtual_memory=lambda: SimpleNamespace(total=1000, available=800),
        swap_memory=lambda: SimpleNamespace(total=100, used=0), STATUS_ZOMBIE=psutil.STATUS_ZOMBIE)
    sampler.sample()
    report = sampler.snapshot()
    assert report['measurement_complete']
    assert report['cgroup_memory']['measurement_complete'] == omit
    assert report['cgroup_memory']['zero_resident_zombie_observations'] == int(omit)
    assert report['peak_rss_sample']['rss_bytes'] == (200 if omit else 200 + rss)
    if not omit:
        assert report['cgroup_memory']['errors']


@pytest.mark.skipif(sys.platform != 'linux', reason='requires Linux proc namespaces')
def test_real_zero_resident_zombie_missing_initial_scope(monkeypatch):
    import subprocess
    import time
    import psutil
    import smoke_full_local_workflow as monitor
    child = subprocess.Popen([sys.executable, '-c', 'pass'])
    try:
        zombie = psutil.Process(child.pid)
        deadline = time.monotonic() + 5
        while zombie.status() != psutil.STATUS_ZOMBIE:
            assert time.monotonic() < deadline
            time.sleep(.005)
        with pytest.raises(FileNotFoundError):
            monitor.process_cgroup_scope(child.pid)
        assert zombie.memory_info().rss == zombie.memory_full_info().pss == 0
        self_process = psutil.Process()
        scope = monitor.process_cgroup_scope(self_process.pid)
        # Only the namespace-to-hierarchy boundary is synthetic: the real
        # zombie's identity, namespace loss and zero RSS/PSS are observed.
        def hierarchy(pids, *, observed_scopes, anchor_pid):
            assert child.pid not in pids and child.pid not in observed_scopes
            assert all(value == scope for value in observed_scopes.values())
            return _pressure_sample(0)
        monkeypatch.setattr(monitor, 'shared_cgroup_memory', hierarchy)
        sampler = object.__new__(ProcessMemory)
        sampler.self_process = SimpleNamespace(pid=self_process.pid,
            children=lambda recursive: [zombie], is_running=self_process.is_running,
            memory_info=self_process.memory_info, memory_full_info=self_process.memory_full_info,
            name=self_process.name)
        # Use the same real process for the other root in this isolated sampler.
        sampler.daemon = SimpleNamespace(pid=self_process.pid, children=lambda recursive: [],
            is_running=self_process.is_running, create_time=self_process.create_time,
            memory_info=self_process.memory_info, memory_full_info=self_process.memory_full_info,
            name=self_process.name)
        sampler.daemon_created = self_process.create_time()
        sampler.started = time.monotonic()
        sampler.lock = threading.Lock()
        sampler.accept_samples = True
        sampler.state = {'sample_count': 0, 'endpoint_verified': True, 'sampler_stopped': True,
                         'errors': [], 'pss_available_for_every_sample': True, 'system_memory': {'errors': []}}
        sampler.psutil = psutil
        sampler.sample()
        report = sampler.snapshot()
        assert report['measurement_complete']
        assert report['cgroup_memory']['measurement_complete']
        assert report['cgroup_memory']['zero_resident_zombie_observations'] == 1
    finally:
        child.wait(timeout=5)
