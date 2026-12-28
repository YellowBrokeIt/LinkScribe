# Linux source ready-server preflight — 2026-12-28

Parent 54e6c3d3d7b4fe498aff834a2685bd52c47482b6; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the acceptance gates and latest continuation comment 8142692505 and evidence.

## Reproduced defect and correction

The parent serialized source dependency preparation but unconditionally ran pip even while a matching ready server was running. It also modified dependencies before rejecting an occupied foreign port. Six real Linux shell/flock and loopback HTTP controls reproduce four failures: both installed and missing-environment paths attempted pip and launch against ready and foreign ports, with the missing environment paths also attempting venv creation. The dependency commands in these six cases are deliberate shims.

Under the existing lock, the source entry now invokes the existing stdlib-only installation-identity health probe. A verified ready server is reused without dependency mutation; only an explicit connection refusal (exit 3) permits preparation. Other errors exit without pip. Cold checkout uses system Python, installed checkout uses the venv interpreter. The lock descriptor closes before entering the ordinary launcher; offline bundle behavior is unchanged. The ready-server fast path does not open a browser or stop the existing instance.

## Local verification

- Exact parent shell blob 2d1f886a31e0d3bfee82c13643c0ef9298b7a0d0: 2 passed / 4 failed (2.20 s). Recorded ready/foreign dependency event sequences were pip, launch (installed) or venv, pip, launch (missing environment).
- Candidate six tests pass (8.14 s). Real HTTP health parser exercised against ephemeral localhost ports; real flock acquired and released on every outcome.
- Existing exact-parent source lock and offline-shell test blobs de56c52da69801b90eccef9c34a6ee95d164e6a2 and 34303c897a626865e4243b5febe207d97d17aec9 recovered and hash verified. Initial combined execution with outdated fixture assumptions exposed five fixture failures; updated fixtures explicitly model a refused probe, preserve all previous assertions, and log only actual venv creation. Combined 20 passed (17.63 s), including the actual local miniature-wheel venv/pip installation and pip check. Bash syntax passes.
- Tested candidate blobs: shell ad565249ae7f5ba4f3c9af9b915bb75e4f29b0b6; new HTTP regression 3a71288c3573943ea9e30288d8b4b30060b294bc; source lock fixtures ea3ef7beff8878601c83d2c582f47e87c49e8b36; offline fixtures de47000dd391fcb396bb92eabb6ab97babb3ed10.
- Production probe reconstructed from verified historical archive 17728649153 (inner SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc), with exact current probe section checked against repository source (4441 ASCII characters, FNV-1a 04a9166b, SHA-256 daca4daacce321569332cdfaaedb1269e7da80f6e74d3e3ab125d3575bb1c256). Other launcher functions were historical and not executed by the new tests.
- Reproduce: python -m pytest -q tests/test_linux_ready_install.py tests/test_linux_source_install_lock.py tests/test_offline_launch_scripts.py

## Limitations and next work

Six new cases use a real HTTP fixture and production probe, not the live complete application. Real full dependency installation, native inference, provider and bilingual quality, exact current whole-app/browser qualification, forced parent-only kill, and whole-machine resource qualification remain open. The source preflight protects cooperating launchers, not direct manual pip or noncooperating server starts. No new hosted rerun requested; direct Git DNS failed and job 159211954706 logs again returned HTTP404 BlobNotFound at 08:19 UTC. Version 0.3.0; no acceptance gate changed or closed. Keep all existing active branches and history.
