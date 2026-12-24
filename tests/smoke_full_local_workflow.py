#!/usr/bin/env python3
"""Actual ASR + speakers + selected local translation + summary resource gate.

Start Ollama separately in the same process namespace and pass its daemon PID.
This script downloads no models and starts no service. It observes real calls,
retains outputs for review, and measures concurrent process-tree memory samples.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import sys
import threading
import time
from urllib.parse import urlsplit

os.environ["ORT_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(4 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def installed_model(tags, model):
    canonical = model if ":" in model.rsplit("/", 1)[-1] else model + ":latest"
    selected = next((item for item in tags["models"] if item.get("name") in {model, canonical}), None)
    if selected is None or not selected.get("digest"):
        raise ValueError(f"The configured model {model!r} is not installed with a digest in the local Ollama runtime.")
    return deepcopy(selected)


def memory_budget(value):
    number = float(value)
    if not math.isfinite(number) or not 1 <= number <= 1048576:
        raise argparse.ArgumentTypeError("Memory budget must be finite and between 1 and 1048576 MiB.")
    return number


def listening_endpoint(connections, url):
    endpoint = urlsplit(url)
    addresses = {"127.0.0.1", "0.0.0.0", "::"}
    if endpoint.hostname == "localhost":
        addresses.add("::1")
    if endpoint.hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("The resource gate supports only the application's local Ollama endpoint.")
    matches = [{"address": item.laddr.ip, "port": item.laddr.port} for item in connections
               if item.status == "LISTEN" and item.laddr.port == (endpoint.port or 80)
               and item.laddr.ip in addresses]
    if not matches:
        raise ValueError("The supplied Ollama daemon is not listening on the configured local API endpoint.")
    return matches


def update_peaks(state, entries, elapsed):
    """Each peak is a sum at one instant; never add separate per-process peaks."""
    unique = {entry["pid"]: entry for entry in entries}
    sample = {"at_seconds": round(elapsed, 3), "processes": list(unique.values()),
              "rss_bytes": sum(entry["rss_bytes"] for entry in unique.values())}
    sample["pss_bytes"] = (sum(entry["pss_bytes"] for entry in unique.values())
                           if all(entry["pss_bytes"] is not None for entry in unique.values()) else None)
    state["sample_count"] += 1
    if state.get("peak_rss_sample") is None or sample["rss_bytes"] > state["peak_rss_sample"]["rss_bytes"]:
        state["peak_rss_sample"] = sample
    if sample["pss_bytes"] is None:
        state["pss_available_for_every_sample"] = False
    elif state.get("peak_pss_sample") is None or sample["pss_bytes"] > state["peak_pss_sample"]["pss_bytes"]:
        state["peak_pss_sample"] = sample



def rss_budget_passed(memory, budget_mib):
    """Use raw bytes, not the rounded human-readable MiB value."""
    if budget_mib is None:
        return None
    peak = (memory.get("peak_rss_sample") or {}).get("rss_bytes")
    return type(peak) is int and peak >= 0 and peak <= budget_mib * 1024 ** 2


def record_system_memory(state, virtual, swap, elapsed):
    """Keep bounded OS-reported memory evidence separate from process RSS."""
    total, available, swap_total, swap_used = virtual.total, virtual.available, swap.total, swap.used
    if (any(type(value) is not int for value in (total, available, swap_total, swap_used))
            or total <= 0 or not 0 <= available <= total
            or not 0 <= swap_used <= swap_total):
        raise ValueError("Invalid OS-reported memory counters.")
    sample = {"at_seconds": round(elapsed, 3), "total_bytes": total,
              "available_bytes": available, "swap_total_bytes": swap_total,
              "swap_used_bytes": swap_used}
    first = state.setdefault("first_sample", sample)
    state["capacity_changed"] = (state.get("capacity_changed", False)
        or first["total_bytes"] != total or first["swap_total_bytes"] != swap_total)
    state["sample_count"] = state.get("sample_count", 0) + 1
    state["last_sample"] = sample
    if available < state.get("min_available_sample", sample)["available_bytes"] or "min_available_sample" not in state:
        state["min_available_sample"] = sample
    if swap_used > state.get("max_swap_used_sample", sample)["swap_used_bytes"] or "max_swap_used_sample" not in state:
        state["max_swap_used_sample"] = sample


def read_cgroup_event_counters(directory):
    """Strictly read the kernel's hierarchical memory-pressure counters.

    Older v2 kernels need not expose oom_group_kill. Keep all other
    kernel-provided fields too, and never turn a missing counter into zero.
    """
    before = directory.stat()
    counters = {}
    for line in (directory / 'memory.events').read_text().splitlines():
        parts = line.split()
        if (len(parts) != 2 or parts[0] in counters or not parts[1].isascii()
                or not parts[1].isdecimal()):
            raise ValueError('Malformed cgroup memory event counter.')
        counters[parts[0]] = int(parts[1])
    if not {'low', 'high', 'max', 'oom', 'oom_kill'} <= counters.keys():
        raise ValueError('Required cgroup memory event counters are missing.')
    after = directory.stat()
    identity = [before.st_dev, before.st_ino]
    if identity != [after.st_dev, after.st_ino]:
        raise ValueError('Cgroup identity changed while reading events.')
    return {'identity': identity, 'counters': counters}


def record_cgroup_events(state, observation, elapsed):
    events = state.setdefault('events', {'sample_count': 0, 'errors': []})
    if not observation or observation['errors'] or not observation['rows']:
        errors = observation['errors'] if observation else []
        for error in errors or ['No cgroup event counters observed.']:
            if error not in events['errors'] and len(events['errors']) < 20:
                events['errors'].append(error)
        return
    sample = {'rows': observation['rows'], 'at_seconds': round(elapsed, 3)}
    previous = events.get('last_sample')
    if previous is not None:
        def signature(item):
            return [(row['group'], row['identity'], sorted(row['counters'])) for row in item['rows']]
        if signature(previous) != signature(sample) or any(
                row['counters'][key] < old['counters'][key]
                for old, row in zip(previous['rows'], sample['rows'])
                for key in old['counters'].keys() & row['counters'].keys()):
            events['counter_reset_or_scope_change'] = True
    events.setdefault('counter_reset_or_scope_change', False)
    events.setdefault('first_sample', sample)
    events['last_sample'] = sample
    events['sample_count'] += 1


def finalize_cgroup_events(cgroup):
    events = cgroup.setdefault('events', {})
    events['measurement_complete'] = (cgroup['measurement_complete']
        and bool(events.get('sample_count'))
        and events.get('sample_count') == cgroup.get('sample_count')
        and not events.get('errors') and not events.get('counter_reset_or_scope_change'))
    events['counter_deltas'] = None
    if events['measurement_complete']:
        events['counter_deltas'] = {
            row['group']: {key: value - old['counters'][key] for key, value in row['counters'].items()}
            for old, row in zip(events['first_sample']['rows'], events['last_sample']['rows'])}
    events['interpretation'] = ('Hierarchical memory.events counter changes in each visible cgroup, '
        'including other processes. Ancestor counters overlap; do not sum rows. Missing or reset '
        'counters do not establish zero pressure. Changes cannot be attributed to this workload alone.')
    events['whole_machine_fit_approved'] = False


def process_cgroup_scope(pid, proc_root=Path('/proc')):
    """Capture membership while the process's resident-memory sample is read."""
    process = proc_root / str(pid)
    return (os.readlink(process / 'ns/mnt'), os.readlink(process / 'ns/cgroup'),
            (process / 'cgroup').read_text())


def confirm_sampled_cgroup_scope(process, before, psutil):
    """Recheck membership after resident-memory reads, including an exit race.

    A missing namespace is only tolerable after a valid prior observation
    and a verified process identity at the end of the resident-memory read.
    A live process with missing membership or a changed scope is still an error.
    """
    if not process.is_running():
        raise ValueError('Process identity lost while sampling memory.')
    try:
        after = process_cgroup_scope(process.pid)
    except FileNotFoundError:
        # A reaped child or zombie can lose /proc namespace links between the
        # completed resident-memory read and this second scope observation.
        try:
            exited = (not process.is_running() or
                      process.status() in (psutil.STATUS_ZOMBIE, psutil.STATUS_DEAD))
        except psutil.NoSuchProcess:
            exited = True
        if not exited:
            raise
        return before
    if not process.is_running() or after != before:
        raise ValueError('Process identity or cgroup scope changed while sampling memory.')
    return after


def shared_cgroup_memory(pids, proc_root=Path('/proc'), *, observed_scopes=None, anchor_pid=None):
    """Read the common v2 leaf and visible ancestor limits, never host RAM.

    Different/migrated memberships or inaccessible namespaces are unavailable,
    not zero usage. The mounted hierarchy may hide ancestor constraints.
    """
    pids = sorted(set(pids))
    if not pids:
        raise ValueError('No measured processes.')
    if observed_scopes is None:
        observed_scopes = {pid: process_cgroup_scope(pid, proc_root) for pid in pids}
    if set(observed_scopes) != set(pids):
        raise ValueError('Missing cgroup scope for a measured process.')
    if anchor_pid is None:
        anchor_pid = pids[0]
    if anchor_pid not in observed_scopes:
        raise ValueError('Cgroup mount anchor was not measured.')
    # Use a long-lived measured process to read the mount. A runner that
    # exited after its RSS and membership were sampled need not still have a
    # /proc directory. Never substitute the anchor for an unobserved scope.
    anchor = proc_root / str(anchor_pid)
    if process_cgroup_scope(anchor_pid, proc_root) != observed_scopes[anchor_pid]:
        raise ValueError('Cgroup mount anchor changed scope during sampling.')
    scopes = set(observed_scopes.values())
    if len(scopes) != 1:
        raise ValueError('Measured processes do not share one cgroup namespace and membership.')
    mount_ns, group_ns, membership = scopes.pop()
    groups = [line[3:] for line in membership.splitlines() if line.startswith('0::')]
    if len(groups) != 1 or not groups[0].startswith('/') or '..' in groups[0].split('/'):
        raise ValueError('No safe unified cgroup membership.')
    group = PurePosixPath(groups[0])
    candidates = []
    for line in (anchor / 'mountinfo').read_text().splitlines():
        before, sep, after = line.partition(' - ')
        fields = before.split()
        if not sep or not after.split() or after.split()[0] != 'cgroup2' or len(fields) < 5:
            continue
        def decode(value):
            return value.replace('\\040', ' ').replace('\\011', '\t').replace('\\012', '\n').replace('\\134', '\\')
        root, mount = PurePosixPath(decode(fields[3])), PurePosixPath(decode(fields[4]))
        if not root.is_absolute() or not mount.is_absolute() or '..' in root.parts or '..' in mount.parts:
            continue
        try:
            relative = group.relative_to(root)
        except ValueError:
            continue
        candidates.append((len(root.parts), str(mount), root, relative))
    if not candidates:
        raise ValueError('No visible cgroup-v2 mount for membership.')
    # Prefer the broadest visible mount, so ancestor limits are not omitted.
    _, mount, root, relative = min(candidates)
    base = anchor / 'root' / mount.lstrip('/')
    leaf = base / str(relative)
    rows = []
    event_observation = {'rows': [], 'errors': []}
    for directory in (leaf, *leaf.parents):
        if directory != base and base not in directory.parents:
            break
        try:
            raw = (directory / 'memory.max').read_text().strip()
        except FileNotFoundError:
            # A true hierarchy root has no memory-controller interface.
            # Never mistake an absent leaf or delegated subtree for unlimited.
            if directory == base and root == PurePosixPath('/') and rows:
                break
            raise
        limit = None if raw == 'max' else int(raw)
        current = int((directory / 'memory.current').read_text().strip())
        if current < 0 or (limit is not None and limit < 0):
            raise ValueError('Invalid cgroup memory counter.')
        group_path = str(root / directory.relative_to(base))
        rows.append({'group': group_path, 'current_bytes': current, 'limit_bytes': limit})
        try:
            event_observation['rows'].append({'group': group_path, **read_cgroup_event_counters(directory)})
        except (OSError, ValueError) as exc:
            event_observation['errors'].append(f'{group_path}: {type(exc).__name__}')
    if process_cgroup_scope(anchor_pid, proc_root) != observed_scopes[anchor_pid]:
        raise ValueError('Cgroup mount anchor changed scope during sampling.')
    finite = [r for r in rows if r['limit_bytes'] is not None]
    return {'scope': [mount_ns, group_ns, str(group), str(root)], 'hierarchy': rows, 'event_observation': event_observation,
            'leaf_current_bytes': rows[0]['current_bytes'],
            'visible_limit_bytes': min((r['limit_bytes'] for r in finite), default=None),
            'visible_headroom_bytes': min((r['limit_bytes'] - r['current_bytes'] for r in finite), default=None)}


def record_cgroup_memory(state, sample, elapsed):
    record_cgroup_events(state, sample.get('event_observation'), elapsed)
    sample = {**sample, 'at_seconds': round(elapsed, 3)}
    first = state.setdefault('first_sample', sample)
    state['scope_or_limit_changed'] = (state.get('scope_or_limit_changed', False)
        or first['scope'] != sample['scope']
        or [(r['group'], r['limit_bytes']) for r in first['hierarchy']]
           != [(r['group'], r['limit_bytes']) for r in sample['hierarchy']])
    state['sample_count'] = state.get('sample_count', 0) + 1
    state['last_sample'] = sample
    if sample['leaf_current_bytes'] > state.get('peak_leaf_sample', {}).get('leaf_current_bytes', -1):
        state['peak_leaf_sample'] = sample
    headroom = sample['visible_headroom_bytes']
    if headroom is not None and ('min_headroom_sample' not in state
            or headroom < state['min_headroom_sample']['visible_headroom_bytes']):
        state['min_headroom_sample'] = sample


class ProcessMemory:
    def __init__(self, daemon_pid, interval=0.2):
        import psutil
        self.psutil = psutil
        self.self_process = psutil.Process(os.getpid())
        self.daemon = psutil.Process(daemon_pid)
        if daemon_pid <= 1 or daemon_pid == os.getpid() or "ollama" not in self.daemon.name().lower():
            raise ValueError("Provide the actual Ollama daemon PID in this process namespace.")
        command = self.daemon.cmdline()
        if len(command) < 2 or command[1] != "serve":
            raise ValueError("The supplied PID must be the 'ollama serve' daemon, not an inference runner.")
        self.daemon_created = self.daemon.create_time()
        self.started = time.monotonic()
        self.interval = interval
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.accept_samples = True
        self.state = {"sample_count": 0, "sample_interval_seconds": interval,
                      "pss_available_for_every_sample": True, "errors": [],
                      "endpoint_verified": False, "sampler_stopped": False,
                      "system_memory": {"errors": []}, "cgroup_memory": {"errors": []},
                      "daemon_executable": command[0], "daemon_subcommand": command[1],
                      "scope": "This app process and descendants plus the supplied Ollama daemon and descendants, deduplicated by PID.",
                      "excluded": "OS, browser, unrelated processes, and filesystem cache outside the measured process residency; this is not whole-VM memory.",
                      "rss_interpretation": "Concurrent summed RSS is an upper bound that can double-count shared pages.",
                      "pss_interpretation": "Linux PSS apportions shared pages; it is reported only for complete samples.",
                      "sampling_limit": "Samples scan processes sequentially and may miss transient peaks between scans.",
                      "ollama_daemon_pid": daemon_pid, "app_pid": os.getpid()}
        self.sample()
        self.thread = threading.Thread(target=self._run, name="workflow-memory-sampler", daemon=True)

    def verify_endpoint(self, url):
        try:
            matches = listening_endpoint(self.daemon.net_connections(kind="tcp"), url)
            with self.lock:
                self.state.update({"endpoint_verified": True, "api_endpoint": url, "matching_listeners": matches})
        except Exception as exc:
            with self.lock:
                self.state["errors"].append(f"Could not establish API daemon identity: {type(exc).__name__}: {exc}")
            raise

    def sample(self):
        try:
            if not self.daemon.is_running() or self.daemon.create_time() != self.daemon_created:
                raise RuntimeError("The supplied Ollama daemon stopped or its PID was reused.")
            processes = {item.pid: item for root in (self.self_process, self.daemon)
                         for item in [root, *root.children(recursive=True)]}
            if len(processes) > 128:
                raise RuntimeError("Unexpectedly large process tree; memory accounting aborted.")
            entries = []
            observed_scopes = {}
            scope_errors = {}
            zero_resident_zombies = 0
            for process in processes.values():
                try:
                    before = None
                    try:
                        before = process_cgroup_scope(process.pid)
                        if not process.is_running():
                            raise ValueError('Process identity lost before sampling memory.')
                    except (OSError, ValueError) as exc:
                        before = None
                        scope_errors[process.pid] = 'before RSS: ' + type(exc).__name__
                    rss = process.memory_info().rss
                    try:
                        pss = getattr(process.memory_full_info(), "pss", None)
                    except self.psutil.AccessDenied:
                        pss = None
                    entry = {"pid": process.pid, "name": process.name(),
                             "rss_bytes": rss, "pss_bytes": pss}
                    # An already-dead child may have no mount namespace while
                    # /proc still exposes its zero resident-memory counters.
                    # Do not infer a scope for it or drop an unmeasured live
                    # process. Required roots must always have valid scopes.
                    if (before is None and scope_errors.get(process.pid) == 'before RSS: FileNotFoundError'
                            and process.pid not in (self.self_process.pid, self.daemon.pid)
                            and rss == 0 and pss == 0 and process.is_running()
                            and process.status() == self.psutil.STATUS_ZOMBIE
                            and process.is_running()):
                        scope_errors.pop(process.pid)
                        zero_resident_zombies += 1
                        continue
                    if before is not None:
                        try:
                            observed_scopes[process.pid] = confirm_sampled_cgroup_scope(
                                process, before, self.psutil)
                        except (OSError, ValueError) as exc:
                            scope_errors[process.pid] = 'after RSS: ' + type(exc).__name__
                    entries.append(entry)
                except self.psutil.NoSuchProcess:
                    # No complete resident-memory entry was collected for this child.
                    scope_errors.pop(process.pid, None)
                    continue
            if self.self_process.pid not in {entry["pid"] for entry in entries} or self.daemon.pid not in {entry["pid"] for entry in entries}:
                raise RuntimeError("A required process was missing from the memory sample.")
            system_error = None
            try:
                virtual, swap = self.psutil.virtual_memory(), self.psutil.swap_memory()
            except Exception as exc:
                system_error = type(exc).__name__
            cgroup_error = None
            if scope_errors:
                cgroup_error = 'Process scope acquisition: ' + ', '.join(sorted(set(scope_errors.values())))
            else:
                try:
                    cgroup_sample = shared_cgroup_memory(
                        [entry['pid'] for entry in entries], observed_scopes=observed_scopes,
                        anchor_pid=self.self_process.pid)
                except (OSError, ValueError) as exc:
                    cgroup_error = f'Hierarchy acquisition: {type(exc).__name__}: {exc}'
            with self.lock:
                if self.accept_samples:
                    elapsed = time.monotonic() - self.started
                    update_peaks(self.state, entries, elapsed)
                    system = self.state["system_memory"]
                    if system_error is None:
                        try:
                            record_system_memory(system, virtual, swap, elapsed)
                        except (ValueError, AttributeError) as exc:
                            system_error = type(exc).__name__
                    if system_error and system_error not in system["errors"] and len(system["errors"]) < 20:
                        system["errors"].append(system_error)
                    cgroup = self.state.setdefault('cgroup_memory', {'errors': []})
                    cgroup['zero_resident_zombie_observations'] = (
                        cgroup.get('zero_resident_zombie_observations', 0) + zero_resident_zombies)
                    if cgroup_error is None:
                        record_cgroup_memory(cgroup, cgroup_sample, elapsed)
                    elif cgroup_error not in cgroup['errors'] and len(cgroup['errors']) < 20:
                        cgroup['errors'].append(cgroup_error)
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            with self.lock:
                if self.accept_samples and message not in self.state["errors"] and len(self.state["errors"]) < 20:
                    self.state["errors"].append(message)

    def _run(self):
        while not self.stopped.wait(self.interval):
            self.sample()

    def start(self):
        self.thread.start()

    def stop(self):
        self.stopped.set()
        self.thread.join(timeout=2)
        if not self.thread.is_alive():
            self.sample()
        with self.lock:
            self.accept_samples = False
            self.state["sampler_stopped"] = not self.thread.is_alive()
            if not self.state["sampler_stopped"]:
                self.state["errors"].append("Memory sampler did not stop within two seconds; the final measurement is incomplete.")

    def snapshot(self):
        with self.lock:
            result = deepcopy(self.state)
        result["measurement_complete"] = (bool(result["sample_count"]) and not result["errors"]
                                          and result["endpoint_verified"] and result["sampler_stopped"])
        peak = result.get("peak_rss_sample")
        result["peak_combined_rss_mib"] = round(peak["rss_bytes"] / 1024 ** 2, 1) if peak else None
        peak = result.get("peak_pss_sample")
        result["peak_combined_pss_mib"] = (round(peak["pss_bytes"] / 1024 ** 2, 1)
                                            if peak and result["pss_available_for_every_sample"] else None)
        system = result.setdefault("system_memory", {})
        system["measurement_complete"] = (result["measurement_complete"]
            and system.get("sample_count", 0) == result["sample_count"]
            and not system.get("errors") and not system.get("capacity_changed"))
        system["scope"] = ("OS-reported available RAM and swap occupancy, including unrelated activity; "
                           "may describe the enclosing host rather than a container limit.")
        system["whole_machine_fit_approved"] = False
        cgroup = result.setdefault('cgroup_memory', {})
        cgroup['measurement_complete'] = (result['measurement_complete']
            and cgroup.get('sample_count', 0) == result['sample_count']
            and not cgroup.get('errors') and not cgroup.get('scope_or_limit_changed'))
        cgroup['interpretation'] = ('Sampled shared cgroup and visible ancestor memory, including unrelated activity and cache; '
            'process membership is observed alongside sequential resident-memory reads, not continuously. '
            'Hidden ancestors and transient peaks may be missed. Null limit means no visible finite limit, not unlimited host memory.')
        cgroup['whole_machine_fit_approved'] = False
        finalize_cgroup_events(cgroup)
        return result


def main(argv=None):
    # The actual speaker smoke uses Linux resource accounting. Keep pure memory
    # helpers importable for the cross-platform unit suite without that module.
    import smoke_real_speaker_app as app_smoke

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--translation", choices=("el", "en"), default="el")
    parser.add_argument("--ollama-pid", type=int, default=os.getenv("LINKSCRIBE_QA_OLLAMA_PID"))
    parser.add_argument("--asr-provenance", type=Path, help="Existing verified Small-model manifest from ASR QA.")
    parser.add_argument("--memory-budget-mib", type=memory_budget, help="Optional concurrent RSS upper-bound budget.")
    args = parser.parse_args(argv)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema_version": 1, "complete": False, "semantic_quality": "unreviewed",
              "created_utc": datetime.now(timezone.utc).isoformat(), "summary_required": True,
              "translation_target": args.translation, "actual_translation_calls": [],
              "actual_summary_calls": [], "ollama_requests": [], "memory_budget_mib": args.memory_budget_mib}
    names = ("ORT_DISABLE_TELEMETRY", "HF_HUB_DISABLE_TELEMETRY", "HF_HUB_OFFLINE", "LINKSCRIBE_DEVICE",
             "LINKSCRIBE_OLLAMA_THREADS", "LINKSCRIBE_TRANSLATION_THREADS", "OLLAMA_NUM_PARALLEL",
             "OLLAMA_MAX_LOADED_MODELS", "OLLAMA_CONTEXT_LENGTH", "OLLAMA_KEEP_ALIVE", "OLLAMA_NO_CLOUD")
    report["child_runtime_environment"] = {name: os.environ[name] for name in names if name in os.environ}
    started = time.monotonic()
    sampler = None
    originals = {}
    application = enhancements = None

    def checkpoint():
        if sampler is not None:
            report["memory"] = sampler.snapshot()
        app_smoke.save(args.output, report)

    checkpoint()
    try:
        if args.ollama_pid is None:
            raise ValueError("Supply --ollama-pid or LINKSCRIBE_QA_OLLAMA_PID from the local server wrapper.")
        if os.getenv("HF_HUB_OFFLINE") != "1":
            raise ValueError("Set HF_HUB_OFFLINE=1 after caching the ASR and speaker models; this gate must not download weights.")
        sampler = ProcessMemory(int(args.ollama_pid))
        sampler.start()
        import app as application
        import enhancements
        import marian_translation
        translation_backend = enhancements.translation_backend()
        if enhancements.speaker_backend() != "speechbrain":
            raise ValueError("This combined gate requires the speechbrain speaker backend.")
        report["translation_backend"] = translation_backend
        if translation_backend == "marian":
            pair = "en-el" if args.translation == "el" else "el-en"
            if not marian_translation.cache_status()["pairs_cached"].get(pair):
                raise ValueError(f"Prepare the {pair} Marian cache before this gate; no download was started.")
        names = ("app.py", "enhancements.py", "diarization.py", "marian_translation.py", "library.py",
                 "library_backup.py", "batch_store.py", "tests/smoke_full_local_workflow.py", "tests/smoke_real_speaker_app.py")
        report["source_sha256"] = {name: file_sha(ROOT / name) for name in names}
        if args.asr_provenance:
            if args.asr_provenance.stat().st_size > 65536:
                raise ValueError("ASR provenance manifest exceeds 64 KiB.")
            asr = json.loads(args.asr_provenance.read_text())
            for name, info in asr["files"].items():
                if Path(name).name != name:
                    raise ValueError("ASR provenance contains an invalid filename.")
                if file_sha(Path(asr["snapshot_directory"]) / name) != info["sha256"]:
                    raise ValueError("Cached ASR file does not match its supplied provenance.")
            report["asr_cache_provenance_supplied_and_files_verified"] = asr
        url, summary_model = enhancements.ollama_settings()
        sampler.verify_endpoint(url)
        tags = enhancements.local_ollama_json("/api/tags")
        version = enhancements.local_ollama_json("/api/version")
        report["ollama"] = {"url": url, "version": version,
                            "summary_model": installed_model(tags, summary_model)}
        expected_models = {"summary": summary_model}
        if translation_backend == "ollama":
            _, translation_model = enhancements.ollama_settings("translation")
            report["ollama"]["translation_model"] = installed_model(tags, translation_model)
            report["ollama"]["translation_profile"] = enhancements.translation_profile()
            expected_models["translation"] = translation_model
        originals = {"transport": enhancements.local_ollama_json,
                     "translate": application.translate_segments, "summarize": application.summarize_segments}
        active = threading.local()

        def transport(path, payload=None, **kwargs):
            if path != "/api/chat":
                return originals["transport"](path, payload, **kwargs)
            event = {"kind": "control" if enhancements.is_ollama_control_request(payload) else "inference",
                     "task": getattr(active, "task", None), "request": deepcopy(payload), "response_json": None}
            report["ollama_requests"].append(event)
            checkpoint()
            call_started = time.monotonic()
            try:
                response = originals["transport"](path, payload, **kwargs)
                event["response_json"] = deepcopy(response)
                return response
            except Exception as exc:
                event["error"] = {"type": type(exc).__name__, "message": str(exc)}
                if isinstance(exc, json.JSONDecodeError):
                    event["undecodable_response_text"] = exc.doc
                raise
            finally:
                event["elapsed_seconds"] = round(time.monotonic() - call_started, 3)
                checkpoint()

        def translate(segments, target, source_language=None):
            event = {"source_language": source_language, "target": target, "source_segments": deepcopy(segments)}
            report["actual_translation_calls"].append(event)
            active.task = "translation"
            checkpoint()
            try:
                result = originals["translate"](segments, target, source_language=source_language)
                event["output_segments"] = deepcopy(result)
                event["runtime"] = (marian_translation.model_details(source_language.split("-", 1)[0], target)
                                     if translation_backend == "marian" else
                                     {"backend": "ollama", "profile": report["ollama"]["translation_profile"],
                                      "model": deepcopy(report["ollama"]["translation_model"])})
                assert segments == event["source_segments"], "Translation mutated the recognized source."
                return result
            except Exception as exc:
                event["error"] = {"type": type(exc).__name__, "message": str(exc)}
                raise
            finally:
                active.task = None
                checkpoint()

        def summarize(segments, source_language=None):
            event = {"source_language": source_language, "source_segments": deepcopy(segments)}
            report["actual_summary_calls"].append(event)
            active.task = "summary"
            checkpoint()
            try:
                result = originals["summarize"](segments, source_language=source_language)
                event["output"] = deepcopy(result)
                assert segments == event["source_segments"], "Summary mutated the recognized source."
                return result
            except Exception as exc:
                event["error"] = {"type": type(exc).__name__, "message": str(exc)}
                raise
            finally:
                active.task = None
                checkpoint()

        enhancements.local_ollama_json = transport
        application.translate_segments = translate
        application.summarize_segments = summarize
        checkpoint()
        workflow_path = args.output.with_name(args.output.stem + "-app.json")
        report["workflow_report_path"] = str(workflow_path.resolve())
        checkpoint()
        exit_code = app_smoke.main(["--audio", str(args.audio), "--output", str(workflow_path),
                                   "--target", args.translation, "--summary", "--timeout", "900"])
        report["workflow"] = json.loads(workflow_path.read_text())
        assert exit_code == 0 and report["workflow"]["complete"], report["workflow"].get("error")
        inference = [item for item in report["ollama_requests"] if item["kind"] == "inference"]
        report["inference_request_count"] = len(inference)
        report["control_request_count"] = len(report["ollama_requests"]) - len(inference)
        assert report["actual_translation_calls"] and report["actual_summary_calls"] and inference
        assert all(item["request"]["model"] == expected_models.get(item["task"]) for item in report["ollama_requests"])
        assert {item["task"] for item in inference} == set(expected_models)
        assert {name: file_sha(ROOT / name) for name in names} == report["source_sha256"], "Source changed during combined inference."
        report["complete"] = True
    except KeyboardInterrupt:
        report["error"] = {"type": "KeyboardInterrupt", "message": "Interrupted; partial evidence retained."}
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc),
                           "cause": repr(exc.__cause__) if exc.__cause__ else None}
    finally:
        if originals:
            enhancements.local_ollama_json = originals["transport"]
            application.translate_segments = originals["translate"]
            application.summarize_segments = originals["summarize"]
        if sampler is not None:
            sampler.stop()
            report["memory"] = sampler.snapshot()
            if not report["memory"]["measurement_complete"]:
                report["complete"] = False
            report["memory_budget_passed"] = rss_budget_passed(report["memory"], args.memory_budget_mib)
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        checkpoint()
    print(json.dumps({"complete": report["complete"], "elapsed_seconds": report["elapsed_seconds"],
                      "memory": report.get("memory", {}), "error": report.get("error")}), flush=True)
    return 0 if report["complete"] and report.get("memory_budget_passed") is not False else 1


if __name__ == "__main__":
    raise SystemExit(main())
