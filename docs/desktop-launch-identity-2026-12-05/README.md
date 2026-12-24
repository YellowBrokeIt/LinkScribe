# Desktop launch identity and candidate archive verification — 2026-12-05

Parent: 696fa34b50dcbece23151873e7c182d5724e292a. This is a locally tested review checkpoint, not a released installer or language-quality approval.

## Actual defect and repair

The archived parent launch.sh treated any successful HTTP response at 127.0.0.1:8765/health as LinkScribe. A real loopback HTTP server returned HTTP 200 with {"status":"ok","service":"OtherApp"}; the unchanged parent script exited 0 and invoked the browser with that unrelated service URL. The browser executable in the experiment was a local marker-writing fixture, not a GUI.

The desktop launcher now checks a bounded, direct loopback JSON response for the LinkScribe service, healthy status and an installation discriminator derived from the canonical installation directory. It does not expose the directory itself, use a proxy or follow a redirect. A refused connection permits startup; an occupied unverified port produces an error, without stopping another service or opening it in the browser. The owned Uvicorn child is detached and only that child is cleaned up if its startup fails. Same-directory launches reuse the existing server. A running legacy server without the discriminator must be stopped manually before using the new desktop launcher. The discriminator is not authentication against a malicious local process.

The real source-archive installation harness now requires both launcher files and independently checks the extracted installation identity. It exercises the real launch.sh against the freshly started server using a browser-invocation capture, verifies the original server stays running, and rejects accidental duplicate startup. Existing manifest, extraction, dependency consistency and application checks remain intact.

## Local verification

- Parent source artifact 15931174920 outer SHA-256 4bbbba528403af90f8d2bd14aead81427946b4ed671f5c0fd8f9cabdb3ff057f; inner archive SHA-256 9f48e2005e1d24cd8fe5b5bc56fbd0ab4fc1a056a0bbef16930a3a8b75bace55 matched manifest for exact parent.
- Parent collision reproduced: exit 0 and browser invocation to the unrelated service. Candidate actual shell: exit 1, no browser invocation, no child log, unrelated server still responds.
- Candidate actual app, started with the locally installed Python and Uvicorn, passed homepage, empty SQLite library, identity, exact shell desktop reuse, second-installation refusal and actual shell startup. A directory name containing a space was exercised. The browser was deliberately a command capture; this is not a GUI rendering test.
- First attempt at local fresh-copy verification encountered two test-harness issues: earlier API tests had populated the extracted scratch directory's library; an interpreter symlink without its virtual-environment configuration then failed with "No module named uvicorn". A separate clean scratch copy and an explicit wrapper to the already installed interpreter fixed those harness errors. No user database or existing installation was modified. A new pip installation is not claimed.
- Focused command: python -m pytest -q tests/test_desktop_launcher.py tests/test_candidate_archive.py tests/test_candidate_artifact_handoff.py tests/test_app.py tests/test_independent_qa.py
- Result: 78 passed, 10 subtests passed in 9.59s. 15 launcher tests separately passed in 2.49s. Python compilation and Bash syntax checks passed.
- New controls include unrelated app, other installation, legacy response, invalid JSON, wrong status/content type, oversized body, redirect refusal, genuine Uvicorn subprocess startup/reuse/failure, and ownership-specific cleanup. Windows/macOS hosted checks and actual new archive installation are not yet run.
- Locally tested Git blob identities: app.py 2fa7f93589b2b73b01681aa1879d314528b9f04a; desktop_launcher.py da4eb8c74ca920645d34624fb680ccd4057285f7; launch.sh ef3cbd6b3f726453a4e61d4b4d90e1e9a97003ee; README.md f0000cc1232d1daf6f9addc18d4e47734fc8cacc; tests/test_desktop_launcher.py bc8c7dfc1d1173a56f8825c0cc04bdd0c6b30c21; tests/smoke_candidate_install.py 34482855a28b0297f5bce3d7e4db59e61d6c1e69; tests/test_candidate_archive.py 015721a6f230c17740255e0e3225c4991f9c23d1; tests/test_candidate_artifact_handoff.py 02274b77179bed19f14bd704233616b4b2c2525b. Gate blob unchanged: b32d941725ec527e030baf0276b585168cb8ce22.

## Latest actual parent QA, not candidate inference

Exact parent platform, browser, candidate archive, independent API/fresh Linux and real file upload jobs passed. Independent QA https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47519100189 completed with failed summary job. The original translation and summary artifacts were downloaded and SHA-256 checked against their GitHub digests (translation 15932752678: 6e87b6fc981f712b3dc7c8c71182b8ba5b25e0a6aef76fc0787ea32fe41161da; summary 15932734516: 59990b9f277cbc29d1224201d7979e3fe8d8e02efd523fb61f7944e97083397b).

Translation 12/12 executed, 9 automatic passes, 3 review flags, zero errors. The exact duration-process regression now returned "Η απομαγνητοφώνηση διήρκεσε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμα." The first case passes automatic checks; this does not approve general translation quality. Conditional-publication output still substituted Giannis with Antonios and corrupted the approval clause despite automatic pass. Long-form and other semantic defects remain.

Summary 5/6 structural successes. The long Greek photo archive failed after 1223.019 seconds; actual job warning says local Ollama did not finish within 240 seconds on final synthesis. Its two reductions discarded the previously selected confirmed/interested volunteer counts and corrected date/time; final input was 3197 bytes and retained finance/permission context. The original transcript and exports were retained. No fresh language inference was run for this launcher-only change.

## Integration and remaining gates

Save on a separate review branch to avoid rerunning expensive language QA solely for this launcher change. When integrating with the next useful feature change, verify the current feature/PR head and use non-force expected-head promotion if it remains the exact parent; otherwise reconcile changes and rerun focused checks. Fresh hosted archive installation and supported-platform verification remain necessary. This change improves the existing Linux source distribution and desktop launcher, not standalone packaging, Windows desktop launch behavior, provider availability, speech/speaker quality, model accuracy or whole-machine resource fit. No advertised feature or release gate is removed or weakened. Version remains 0.3.0 and PR #2 stays draft.
