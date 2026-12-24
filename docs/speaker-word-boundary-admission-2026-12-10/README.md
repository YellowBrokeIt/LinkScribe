# Optional speaker word-time admission — 10 December 2026

Exact parent: `70dd7870d30e5cfc28beb8d888e17911412a9796`. Version 0.3.0; draft PR #2. No release gate weakened or closed.

## Reproduced defect and correction

The optional word alignment path admitted negative times near zero and times above the existing 7200.1-second physical bound near the end. Those then failed the common alignment check, aborting even later valid word evidence. Numeric strings and booleans could be copied to output timestamps, and a huge integer escaped the optional fallback via OverflowError. These are constructed regression cases, not a claim that the current native model emitted them.

Require numeric (int/float, not bool) word times, the same finite physical range as the downstream alignment, and treat conversion overflow as invalid optional evidence. Retain the complete original segment and existing warning, not guessed word times; continue to process later valid evidence. Do not change the original source, actual acoustic assignment thresholds, existing within-segment tolerances, models, provider policies, unit budgets or public schema.

## Verification

Direct Git clone failed with DNS resolution failure. GitHub connector read the exact feature head and the production source. Local Python tests executed the two exact extracted production alignment functions with their exception class, not the full application. Extraction FNV-1a 64-bit fingerprints over Unicode code points: parent d1e5e71398dbf445; candidate ecf5f262ab6fe716. Both match the fetched and transformed source. SHA256 of the extracted UTF-8 functions: parent 73518d577ee49e05d88b222880a2d121d659a59ea143b80958d3a8bc60f3a510; candidate 3448608c69a0d3c17aa953a0bb6cb206a509213d0af2c7c111d5ac8035092c96.

- New focused tests: parent 2 passed / 8 failed; candidate 10 passed. Includes preservation of valid boundary times and later mixed speaker evidence.
- Combined with the exact existing unit-capacity tests: 17 passed in 1.21 seconds. Existing test blob 8a34daba72fc393f88419585da0790cbd6a12b13.
- New test blob be4ed12eba2e3c948c5b5a744056feeb673e37cb matches the locally executed file. Candidate production blob 11dbc15100c906838535097cef7064cae7af7e5f contains only the scoped replacement.
- Exact-parent platform, browser and archive workflows succeeded; independent QA failed ([run 48487176078](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48487176078)). No new language model execution or semantic approval is claimed.

Native speech and acoustic models, complete application and resource fit are not verified locally. Exact-candidate hosted regression verification remains necessary; no redundant manual workflow dispatched.
