# Batch worker snapshot admission — 8 December 2026

Parent: 6794713b28fb70eb274a22b6ce0c9ad86e271d0e. The previous claim check rejected unreadable options,
but a worker could still claim a valid-looking replacement source or changed
settings while using its earlier in-memory snapshot. That could process a
different recording or omit requested enhancements.

The application passes the actual worker URL and seven processing settings
to the existing atomic claim. The claim compares the saved URL and each
consumed setting before changing a pending item. Types must match; Python
boolean/integer equality is not sufficient. Older journals without the
optional highlights key retain the existing false default. Unused keys and
terminal return shape remain unchanged. No provider, model or release policy
changed.

Native SQLite/Python 3.13.5 focused regression: parent behavior **9 passed,
66 failed** (an adapter accepts the new keyword arguments but deliberately
ignores them, as the parent implementation did); candidate **75 passed**.
The matrix covers queued/working claims, each worker option, boolean/integer
confusion, null model, changed valid source, unaffected healthy batch, exact
journal preservation, legacy settings and terminal results across UTF-8,
UTF-16LE and UTF-16BE. Five extracted production function fingerprints were
matched against fetched parent/candidate source. The local harness supplies
only the SQLite connection and duplicate-key decoder; it is not the full
application. The application call site is inspected, not executed with media.
Already-running workers are not cancelled; later mutations after a claim,
cached UI error presentation and multi-process worker ownership remain outside
this fix.

All four exact-parent push workflows failed. Platform run
[48140462322](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48140462322)
has null steps for all three jobs; Ubuntu job 147740346327 log retrieval
returned HTTP 404 BlobNotFound. Direct Git access failed DNS resolution and
av, yt_dlp and faster_whisper are absent locally. No manual hosted retry.
No full app, live-source or model-quality approval. Version remains 0.3.0
and all release gates remain unchanged.
