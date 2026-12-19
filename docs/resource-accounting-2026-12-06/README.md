# Exact resource accounting and system-memory evidence — 6 December 2026

Integrated parent 7ed90bae4ab7e944da1f8e40c49fc764ceebf7ae. Both isolated checkpoints 71f7d33 (cleanup) and b3dd712 (Greek source evidence) were recovered against exact source artifact 15958747615 (SHA-256 011764b3a48c6de968e8cc2f86dd511820c04ca12f10118d9851526f3d1756f2; manifest matches 222ab8d and inner archive SHA-256 6b9e0f3dbab1da85088eacfbfc1124a2dcdeafafffd1c21269cd30ade55954bc). Six changed code/test blob hashes matched both checkpoints, 1310 selected local tests passed in 13.60 s and five focused media cleanup tests passed separately in 0.46 s. Non-overlapping source changes merged with both commit parents preserved; feature ref updated using expected head. No inference claim from these tests.

## Resource verification correction

The existing full-workflow and long-summary wrappers compared the displayed one-decimal MiB peak to a requested budget. A process using one byte more than a 6 MiB example budget rounded to 6.0 and could be wrongly accepted. Both wrappers now compare original concurrent RSS bytes; a requested budget with no raw peak fails rather than passing on absent evidence. The reported rounded MiB remains for readability, and existing optional budget and workload criteria are unchanged.

Each successful concurrent sample also collects OS-reported total/available RAM and swap capacity/occupancy, retaining first, last, minimum available and maximum swap-used samples plus count and capacity changes. OS sampling failure is explicit and cannot be called a complete OS measurement; process measurement remains separate. These observations cannot establish fit on a 7.3 GiB VM, cannot isolate all other users/processes, and may refer to a host rather than a container limit. Swap occupancy is not swap IO. Whole-machine fit is explicitly not approved.

## Verification

Python 3.13: 32 focused memory/summary wrapper/workflow-contract tests passed in 0.22 s. Five new controls cover raw byte budget boundaries, extrema, malformed counters, missing samples and the actual sampler method with injected unavailable OS counters. Initial four new tests failed against the unimplemented parent. Local real psutil read: 5 samples, total 6236819456 bytes, minimum available 4942032896 bytes, peak swap used 0 bytes, cgroup memory.max 4294967296 bytes. No model or real Ollama daemon was run locally; this is a real OS-counter read only and illustrates why the visible total does not establish a container's limit.

Tested blob IDs: tests/smoke_full_local_workflow.py 5a165238ce9f515ac49edc46c7a4f13745dc3a1c; tests/measure_summary_memory.py 96222f43cc2bc88fa1fbdd81640c926634013647; tests/test_workflow_memory.py 04d472a3783aedeb7edccd656dfaa8accefa4ec9. New resource instrumentation remains on an isolated review ref while exact integrated feature CI runs; no redundant hosted workflow dispatched. No application version or release criteria changed.

## Remaining live-source evidence

Parent live-source QA 47582168924 job 145868883548, downloaded artifact 15959053116 SHA-256 6c18b0d19e1f7d341a9a9d7cedbf05ad6f79910a3e8a4cd57d5dd476a8794467: actual Dailymotion full source, mixed batch, distinct restart and no-speech cases passed structural checks; 1/4 late-dialogue anchors failed (world_changed interval contains only "Yeah"). Both YouTube requests and Vimeo trailer reported sign-in required. No attempt to bypass restrictions or change anchor acceptance. Actual language quality and full resource gate remain open.
