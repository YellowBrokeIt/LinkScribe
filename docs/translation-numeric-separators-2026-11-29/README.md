# Numeric separator ambiguity — 2026-11-29

Base: `80caa2154525f115bc7fb3fd0938263706a3c11b`. Read the v1.0 gates and latest numeric-preservation
record before selecting this narrow correction. The preceding exact-head
[workflow](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46312959472)
completed successfully on Ubuntu, Windows and macOS.

## Reproduced defect

The numeric guard previously accepted a single space, nonbreaking space,
narrow nonbreaking space, ASCII apostrophe or typographic apostrophe as a
decimal separator when followed by one or two digits. For example, the
ambiguous source `12 34` could be silently accepted as `12,34` in Greek.
A grouping-only separator is not a decimal separator in either supported
locale. This is a constructed regression, not a new real model output.

The correction limits the existing non-locale decimal fallback to periods and
commas. Three-digit grouping remains accepted, as do the previous decimal
locale rules. Ambiguous forms retain the existing exact-digit-group fallback.
No model, prompt, source transcript, feature, or release criterion is changed.

## Local verification

The exact numeric guard section (base lines 367–492) was reconstructed in a
small standard-library-only harness with the same imports and exception type.
The repository source and local section matched by length and FNV-1a over
Unicode code points. Pytest exercised the production guard functions directly,
not an independent reimplementation.

- Before: 10 failed, 8 passed in 0.09 s.
- After: 18 passed in 0.04 s.
- Both translation directions, five grouping-only separators, legitimate
  three-digit grouping, preserved ambiguous forms and ordinary locale decimal
  changes were exercised. The fixed tests verify both conversion directions.
- Original section SHA-256:
  `e7b27c64c369ddde0f4b798093af28c920909175f84d50a066319e61154ded2f`.
- Corrected section SHA-256:
  `a5f16a21595e6578874f612bed1c5eeae8e16c59430e0e06a0afb2a3cbbaa2c7`.
- New test file SHA-256:
  `07f8f9ab603c66967fd2f56040959bfd9424ffbf0396b86221b42855199b9e81`.

Direct Git checkout in the local sandbox was unavailable (DNS resolution of
github.com failed); source was retrieved through the repository connection.
Full application/hosted verification of the new revision is pending.
No model inference or fresh held-out validation was attempted. This does not
establish numeric association with actors, units, temporal ordering, or
semantic fidelity, and does not resolve the open translation, recognition,
summary, provider or whole-machine resource gates.
