# Online speech model availability and browser failure evidence — 2026-12-19/20

Parent: 486dd2409afc421aff3f8e77d622b3ecf838ed72; exact source archive 17331203905, outer SHA-256 c5bc0aeb4edaf8ed3c33fe22595077a6526b54b930f92bf4fdf3d7f9c9a59884, inner SHA-256 4b0eef6abf3136460d07b33fd798158acb56764259c71daa37692a5fb9bdb1de. Both matched the published digest/manifest.

## Actual failures and bounded change
[Browser run 50542052318](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50542052318), artifact 17331004366, SHA-256 a561b130b6be7df78deedf94772ae5fadf91fda61ea969ea3399b38319db7f98: 33 passed/5 failed, real ASR not completed. The retained screenshot shows generic Processing failed / Unable to transcribe. The actual upload check waited the entire 240 seconds despite terminal failure; four further checks depend on the missing upload record. Child server.log is 368 bytes, containing only an ONNX device warning. The exact exception is not recoverable from that artifact. Do not claim that a missing snapshot caused this particular failure.

Fix a separately reproducible production defect: an online LocalEntryNotFoundError escapes the existing readable offline handler, hiding the cause behind the generic job error. The new handler preserves normal constructor options, differentiates other exceptions, avoids exposing cache/network paths in the user-facing message, and permits ordinary manual retries. No automatic retry, model substitution, or login bypass. See https://huggingface.co/docs/huggingface_hub/en/package_reference/utilities for this exception contract.

Flush the existing worker exception diagnostic, use unbuffered QA child output, and terminate the browser check on either real success or terminal error. On error, retain the job ID and safe API/UI error in the failure report instead of waiting for a success that cannot occur. The same 240-second ceiling and success assertions remain. This is diagnostic improvement, not a browser pass.

## Verification
Local Linux: new online error case failed on parent (12 passed/1 failed); corrected targeted suite 65 passed, expanded suite 165 passed, no skips. Command:
```
PYTHONPATH=.:tests python -m pytest -q tests/test_offline_model_loading.py tests/test_ml_privacy.py tests/test_model_lifecycle.py tests/test_job_cleanup_links.py tests/test_refresh_speaker_plan.py tests/test_qa_browser_direct_flite.py tests/test_submission_receipts.py tests/test_batch_worker_snapshot_admission.py tests/test_media_upload_spool.py
```
Actual model loading tests use controlled constructor errors. Local Chromium stub-browser attempt failed: 2 passes/36 failures because Chromium reported ERR_BLOCKED_BY_ADMINISTRATOR for localhost; no browser approval. Native Faster Whisper/PyAV dependencies unavailable locally. Both speaker plan source bindings refreshed only for app.py. No thresholds changed.

## Exact parent workflow evidence
Platform, candidate source installation, fixed-text speakers, independent QA and real upload passed; browser and live source failed. Independent translation artifact 17331893622 (SHA-256 fbfcee5b0edf1f1d1fc78a822e4038760cae47e7a743db752756c91d580c6884) shows 8 automatic pass / 4 review / 0 error, semantics explicitly unreviewed. Live-source artifact 17332205193 (SHA-256 8972c1df513f6a8da2d65d4f28d52d41afdff1498d2dee3baf4ef0f366696928) retains successful full Dailymotion acquisition, mixed batch and restart, but only 3 of 4 late-dialogue anchors passed, and other providers failed. The checker verifies identical full decoded PCM and normal decoder policy; do not infer general ASR accuracy or bypass provider rules.

Next: fresh targeted native browser QA with retained logs; diagnose exact cause instead of repeating broad inference. No release gate closed; version stays 0.3.0.
