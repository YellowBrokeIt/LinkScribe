# Recovery-aware live-source verification — 2026-12-18

Parent: eb067ee664b8074d0f0c76d57456948380a2eaef. Feature/draft PR head d4d952d45b05178fe074946019ea724d6c5d30e0. Existing four staged checkpoints preserved.

## Defect and correction

The live-source observer required exactly one decode/request/info per job. A successful production timestamp retry therefore could not be verified and would prematurely exclude the saved transcript from mixed-batch/restart verification. The new observer distinguishes an independently checked recovered result from a normal pass. It requires exactly two attempts, an actual EOF interval and specific production exception, exactly one acquisition, matching media and PCM content (not cross-attempt memory address), identical explicit/resolved/effective options, final segment count and durable recovery warning. Retains the rejected first observations and verifies the accepted second projection via the unchanged saved/export checks. Recovered records can participate in mixed batch and restart verification. A recovered individual fixture or recovered mixed batch still fails the original single-pass live-source gate; no acceptance requirement changed. Production code unchanged by this checkpoint.

## Local verification and limitations

Recovered feature source archive artifact 17231640451, SHA256 290039ecf61076296683a2b001af799e00cbe9fb6b14fd2d04f00e4605bac1ca. Reconstructed exact staged app.py, Git blob 5fd2432168ac1208e548c9c990f8539d33423756; smoke source parent blob 91fb2f3720fc2a28a232874d26509d7eba37d5a0. New smoke source blob 4887c3cfba26aaa2d29a6d0d239d1291f674b621; regression blob 8e4e23b017cf917fd7c17edf0eec37c1e2f91c36.

40 selected local tests passed with the exact staged app (14 new observer controls, 12 existing observer/projection controls, 14 ASR admission controls). Provider runtime test collection failed because yt_dlp is absent; no claim of full application or native inference. Direct Git DNS unavailable. No new hosted run dispatched.

Retrieved actual failed provider artifact 17231502012 (ZIP SHA256 184fe33ad618ec512005dd834e6b095fa8e2f141ee8f6b985c39e3f043016e73) and paired native artifact 17245141853 (ZIP SHA256 10c512db7de79593ba4f56a63b9830604c187fe0f6519e3916e643ff338c6e00). Independently reproduced rejection of original 106 segments, duration 734.1453125 s, final start 735.5400000000001 s. Composed a local replay using the separate actual 72-segment accepted baseline output and the same media and PCM hashes. The wrapper's second attempt events, new exception subtype, durable retry metadata and second resolved request defaults were constructed from the historical evidence, not actual recovery events. The two captured native effective option dictionaries match. New observer retained the 106 rejected segments and verified exact independent 72-segment projection. No fresh native recovery, model quality, provider access, or full restart claim.

Next: targeted real recovery and integrated candidate tests; keep bilingual, speaker, resource and provider gates open. No version/release change.

## Production worker and observer wiring follow-up

Extended the controlled regression through the exact staged app's real link worker, live observer wrappers, SQLite and ZIP exports. Two distinct decoded arrays with identical PCM, a synthetic invalid interval on the first attempt and valid output on the second, one controlled acquisition, durable metadata, rejected prefix excluded from saved text, input cleanup, JSON metadata parity. This tests actual wiring, not a native model or provider. The combined focused suite now passes 41/41; regression file Git blob 81e44cbc5aaf69adde18458914ad0141aef0f8fd. No production changes.
