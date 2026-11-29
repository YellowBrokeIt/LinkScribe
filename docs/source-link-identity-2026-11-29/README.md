# Public link identity regression — 2026-11-29

Parent: dbb70e2a2ee742c7c1d068a63dcf8b0f1175c6af, draft PR #2. Read docs/V1-RELEASE-GATES.md and docs/batch-snapshot-2026-11-29/README.md. Parent PR workflow 46224654294 completed successfully. Version stays 0.3.0.

## Reproduction and correction

The original parser silently selected the first of multiple YouTube watch video identifiers, even if another was blank or percent-encoded. It also accepted empty URL userinfo and rejected scheme-less spellings of some otherwise supported hosts. The fix requires one unambiguous watch identifier, rejects any URL userinfo, and consistently accepts scheme-less forms of already allowed hosts. Canonical routes and provider access policies are unchanged: no cookies, passwords, privacy hashes, referrers, or alternative acquisition routes are introduced. No new provider is added.

## Verification

Recovered the exact parent sources.py via GitHub, verified local Git blob 65aece118c1d862bcb7a9d556cc9e291254113f7, and ran:

    python -m pytest -q tests/test_source_link_identity.py

Before: 12 failed, 12 passed (0.10 s). After: 24 passed (0.04 s). Compilation passed. Coverage includes duplicate/blank/percent-encoded identifiers, empty userinfo, scheme-less aliases, canonical round trips, existing query stripping, private path rejection, spoof hosts, explicit ports and playlist rejection. Tests execute the actual parser without network requests or native dependencies. This is not end-to-end HTTP or actual provider verification. No extra hosted workflow was dispatched.

Locally verified Git blobs:
- sources.py b33bfafb8783e2c0dd624c6a5416c1089f24ab20
- tests/test_source_link_identity.py f23de1a9d15e94d6e9bc38416b34c19071352c87

Real bilingual quality, summary fidelity, provider access, broader acoustic accuracy and whole-machine resource limits remain open. No gate or frozen input changed.
