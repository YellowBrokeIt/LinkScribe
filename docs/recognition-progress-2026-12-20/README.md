# Honest recognition progress in the existing job API — 2026-12-20

Exact feature parent 4292107964e5327707ccbfa0a7491f063f792c2b, independently
recovered source archive from candidate artifact 17335477457 (outer SHA-256
87be163faf975ce12c11b0eb2ba977836bd701bb5b4c78f0170360a7ccaec7aa,
inner SHA-256 77e4a8ec3c73cb1f801428aef681555d1839c72d36b1ecad6ab06a58c9ae00ff).
The app.py parent blob matched GitHub.

The actual two-hour worker artifact 17350408041 had a static "Recognizing
speech locally..." status at 1500 seconds even while native seeks advanced.
This candidate exposes the latest accepted source timestamp in existing stage
text for recordings of at least one minute, at the first valid segment and
then at intervals of at least 15 source seconds. The browser already renders
job.stage and batch child stage using textContent. This is tentative speech
evidence, not a percent-complete estimate, wall-clock estimate or durable
partial transcript. Blank, out-of-bounds and nonchronological segments do
not publish progress; overlapping segments cannot move the reported clock
backward. A bounded timestamp retry is labeled separately. Optional native
word alignment has a distinct stage. Terminal/missing jobs are not updated.

The new application parameter is a job ID string (not a callable), so native
speaker observer options remain JSON-serializable. Both strict speaker
plan source bindings updated solely for app.py. No recognition settings,
models, acquisition restrictions, record/export schema, library contents
or release acceptance rules changed.

Local actual FastAPI TestClient/SQLite with controlled decoder and native
segment generators: the same new controls fail 7/8 on the exact parent and
pass 8/8 on the candidate. A first batch test used the wrong response key
items instead of jobs; corrected test to the real API, verified both
batch children and their durable completion. Final wider regression
suite 189 passed, 1 explicitly deselected real PyAV test (PyAV unavailable).
No local native ASR or fresh Chromium execution, no full resource
qualification. Progress is intentionally not an ETA and can remain still
during a long inference window or silence. The 60s/15s thresholds are
presentation choices, not acceptance thresholds.

The new stage is staged independently of the unapproved bounded frontend
and sampling experiment. Do not silently advance the feature branch or
trigger expensive redundant full-model suites without checking current
head and active runs. No release gate closed; version remains 0.3.0.
