# Progress-aware upload watchdog — 18 December 2026

Parent c2ff0a3d2ac5316579d31e8af850da0c404dc53d; feature 6bc631962017d3a97927bfeab42367ea8a92fd10. Read release gates and continuation comment 7836340281. The prior helper never armed a deadline until response headers for media uploads, leaving an indefinitely stalled upload possible.

Use native XHR for browser multipart submission with a 120-second advancing-byte idle budget and a separate 120-second header budget after upload completion; the existing absolute 15-second response-body budget remains. No total deadline while bytes advance; no automatic retry. Preserve submission key, status handling and uncertain receipt recovery. Node/controlled Fetch-only environments retain the prior helper; explicitly opt two existing Fetch bridges out of XHR. See https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest/upload for browser event semantics.

Executed exact production helper in V8 with controlled XHR events and virtual clock: parent 0/15, candidate 15/15; complete inline script syntax parsed. One send, same form and submission key, no duplicate Fetch, expected abort and timer cleanup asserted for each candidate case. Native browser HTTP, slow network, adjusted bridge tests, full app and actual inference remain unverified. Direct Git DNS unavailable; no hosted run dispatched. No release criteria, version or provider policy changed.

- idle before first byte: Upload progress timed out (pass)
- unchanged progress does not extend idle: Upload progress timed out (pass)
- slow advancing upload succeeds: abc (pass)
- header timeout after send: Upload acknowledgement headers timed out (pass)
- repeat send notification does not extend: Upload acknowledgement headers timed out (pass)
- response body absolute deadline: Submission acknowledgement timed out (pass)
- early rejection: 413:Too large (pass)
- malformed rejection: 422:HTTP 422 (pass)
- server error: 503:Busy (pass)
- connection failure: Upload connection interrupted (pass)
- external abort: Upload connection interrupted (pass)
- late success after timeout ignored: Upload progress timed out (pass)
- upload progress after headers ignored: Submission acknowledgement timed out (pass)
- invalid JSON response: invalid JSON (pass)
- synchronous send failure: send failure (pass)
