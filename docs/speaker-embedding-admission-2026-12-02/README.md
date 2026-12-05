# Speaker embedding batch admission — 2 December 2026

Exact parent `74ab71290a43f9d3b962f21cee3d9c4e28e0f26d`, draft PR #2. Direct Git checkout failed DNS; no actual public model was downloaded or invoked. The exact parent and candidate embedding functions were extracted and executed locally with a stub encoder. The actual CPU PyTorch 2.10.0 and NumPy 2.3.5 adapter path was also exercised with synthetic vectors, not speech inference.

## Defect and correction

The old unconditional reshape could turn transposed, flattened or multi-vector-per-window responses into apparently valid per-window embeddings, assigning acoustic evidence to the wrong windows. It also accepted integer/complex output and finite float32 values whose norm overflowed to infinity, resulting in zero vectors. Changing width between successive batches failed at concatenation rather than at the model boundary. The candidate admits only floating (batch, width) or (batch, 1, width) output with a nonempty stable width and finite nonzero norms. It rejects malformed batches before clustering, does not load a model for an empty window list, and restores CPU thread settings on both success and failure. Valid normalization, padding, window ordering, model choice, and thresholds are unchanged.

## Local verification

Command: python -m pytest -q tests in isolated parent/candidate function harnesses with the same regression file.
Parent: 11 failed, 6 passed (1.21 s).
Candidate: 17 passed (1.13 s), including the actual CPU tensor adapter test.
Six shape controls, two invalid dtype controls, four norm controls, changed width, empty windows, two valid shape/ordering/padding controls and one actual CPU tensor adapter control.
The non-Torch tests use a NumPy-backed adapter so the base platform suite can run them without optional speaker dependencies. The optional CPU test skips if Torch is absent.

Exact tested source block SHA-256:
- Parent: bf50fcea0f0d6c094b8acd34848996b48e4ea367e2f95f72dd2bc337bd58d10a
- Candidate: 9117d174e7f70af5c6735d8d085faf69efddfcaab88c1e27176e5ef5f18608be
- Test: 7ab1432091be16ece730d1f389c7838febb21ea4e71e33f095f050ec794552f3

FNV-1a source fingerprints (parent, candidate, test): 5433dec2, 9bdc94eb, 6be54387; compared with exact parent Git blob and candidate source before publishing.

Full repository, acoustic inference, real provider and bilingual quality and whole-machine resource verification are still open. No manual hosted run was dispatched. No release gate or advertised requirement was changed.
