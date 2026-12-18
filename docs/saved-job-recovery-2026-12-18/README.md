# Completed single-job result recovery — 18 December 2026

Feature `6bc631962017d3a97927bfeab42367ea8a92fd10`; staged parent `f39dcb8071854abfddc1bc57b6c4ddaac0828653`. README promises one-hour in-memory job detail TTL and durable saved library text; individual interrupted uploads are not resumed. Actual app.py job_status returns 404 when live jobs are absent, while _write_exports saves with the job's exact ID. A known browser receipt after restart/expiry therefore could not reconnect to a successfully saved transcript. No server TTL, backup, access, or queue policy changed.

On a definite live-job 404, GET the exact durable library ID with the existing bounded read; validate identity and metadata, show the saved preview, warnings, chapter/highlight and translation actions, and use durable library download routes. If absent or invalid, retain the uncertain receipt. Transient fallback reads use the existing bounded retry policy. No POST replay, no job re-creation, no unknown-ID recovery. Use a capped preview, preserve speaker labels, and guard against superseded requests. Recovered result refresh retains the durable download root.

Local exact production JavaScript functions executed in V8 with controlled transport and DOM: parent 2/8, candidate 8/8. No actual browser, server restart, database, full application, or native model execution in this checkpoint. The maintained test is added to the existing browser workflow; no manual hosted dispatch. Existing model quality failure and all release gates remain open. Direct git DNS unavailable.

- normal live result unchanged: PASS
- expired completed job recovers exact library row: PASS
- unknown job and missing library remain uncertain: PASS
- wrong library identity never displayed: PASS
- temporary fallback outage is retried using existing policy: PASS
- superseded lookup cannot clear another receipt: PASS
- non-404 live failure does not read library: PASS
- recovered preview is bounded: PASS
