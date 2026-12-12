# Speaker clustering admission — 2 December 2026

Exact parent `5e46a0be18660d73e9a546181ba35253a3cf65bf`, draft PR #2. The parent platform [workflow 46962724479](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46962724479) completed successfully.

## Defect and correction

A direct clustering boundary accepted finite vectors whose squared norms overflowed, normalized them to zero, and passed them to cosine distance; even a single such window was accepted as an ordinary insufficient-evidence result. Boolean and complex input could reach distance calculation, while object/text vectors raised an unrelated TypeError. The clustering entry point also lacked its own existing total-window cap before norm computation. Reject non-real/non-numeric types, nonfinite norms and over-capacity inputs before clustering; reuse the norm already calculated. Real integer and floating inputs retain the original arithmetic, thresholds, selected temporal sample, decisions and uncertainty.

## Verification

Direct checkout failed DNS. Exact extracted parent and candidate clustering function replay with NumPy 2.3.5 and SciPy 1.17.0: 7 failed/4 passed before, 11 passed after. Tests include rejection before distance/norm calls and healthy returning-speaker/source preservation. An additional seeded differential run compared 300 real NumPy/SciPy synthetic matrices (float32, float64, int64 and varying sample bounds) with exact matching outputs or rejection messages. No actual model execution or whole-app verification was performed. The encoder already has its own admission checks; this change adds defensive parity at clustering, not new acoustic recognition accuracy.

Tested function SHA-256 parent: 79f963bcbe36b63aa9ffcfdc98244aa333587a2a166fd448c27573d20dd1cd65; candidate: 3a83cfdc4b53bbfd0723d522bb85fb125e83356f57e1052fd4921bfbe712f561; regression file: 541b246ef174d87d819de9ba1e6b285a68f9d7181987175c328c2f8f8c5ad3f5. Matching FNV-1a fingerprints: 9567e689, 4d72c9f0, 74a8bc2e.

Fresh real acoustic evaluation, bilingual semantics, live providers, full app and machine resource verification remain open. No release gate weakened.
