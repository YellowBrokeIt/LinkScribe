# Isolated non-thinking summary-model comparison — 3 December 2026

Parent: [57503ead](https://github.com/YellowBrokeIt/LinkScribe/commit/57503eadc1101ceac5765adaaf87dc024e5aead7), draft PR #2. The main feature branch and stable master are not modified by this experiment. Keep v0.3.0 and every release gate unchanged.

## Actual parent evidence

Exact-parent [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47027936719), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47027936708), [candidate archive installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47027936537), independent Python 3.11/3.13, fresh Linux checkout and real audio/SQLite/export jobs passed. In particular, archive installation job 143985515858 succeeded after the prior directory-handoff correction.

[Independent QA 47027936443](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47027936443) failed both model jobs. Direct logs: translation 143985889946, summary 143985889906. Downloaded translation artifact 15682632239 ZIP SHA-256 958cd547baf4d7b9f4bcba5b3bbd2dd85b23136e0817f53890fd913c1ffdaae6 and summary artifact 15683877360 ZIP SHA-256 ad90659906fdf2dbae118d4bdbecb1f7538a4b47ca7c43309d72ff93425b9ac8 both match GitHub's published artifact digests.

Translation completed 12/12, 7 automatic passes, 4 reviews, 1 error. The long English-to-Greek archive was correctly rejected because it returned substantially unchanged source-language prose, despite recovery. No semantic approval follows.

Summary improved to 5/6 structural passes (all four short cases and long English). Short Greek workshop and quotation cases completed in 173.186 and 189.881 seconds respectively, after the direct-prompt rollback. Long Greek failed after 657.971 seconds, 13 inference requests and 7 control requests. The last reduction filled the 220-character schema, ended mid-word and repeated recording offsets as event times despite explicit instructions. The original source remained available; no summary was fabricated.

Review of all six retained summary records:
- English consent: factual permissions/roles, dates, prices and next actions preserved in the paragraph, but essentially the entire original source was copied rather than condensed. The key points cover early material and omit the budget and final actions.
- Greek workshop: core facts and pending conditions preserved in the paragraph, with grammatical defects (e.g. "μετά τον ολοκλήρωση"). Key points are incomplete and do not prioritize the proposed total or payment status.
- English quoted command: quotation clearly identified as a misleading example; the pending approvals, uncertainty and neutral reminder survive. Acceptable on this exposed case's stated factual criteria.
- Greek quotation: pending status and correct room B survive, but the content of the obsolete cancellation quotation, that B is specifically the first meeting, and that B supersedes the old room-A poster are not retained explicitly. Not a full criterion pass.
- Long English board-game day: final venue/date/capacity, spending cap and pending work are preserved. Missing material criteria include six confirmed versus four interested volunteers, separate photo/recording consent, no agreed donations, the unaccepted estimate and fictional fully-booked notice. Structural success is not semantic approval.
- Long Greek archive: no summary saved; failed structural and content evaluation.

These are qualitative reviews of already exposed regression examples, not an accuracy estimate or a blind evaluation. Raw outputs remain in the named artifacts. Fresh validation inputs remain untouched.

## New bounded experiment

Repeated prompt revisions have not resolved the default hybrid Qwen3's factual and Greek generation problems. Compare the same complete six-case summary corpus with the official non-thinking Qwen3-4B-Instruct-2507 Q4_K_M package, via the existing app and evaluator, without changing prompts, schemas, production settings, decoding, per-request timeout, source, or criteria.

This is a **summary-only** experiment. The exact model was previously rejected for translation quality on three of six exposed cases ([retained prior screen](../model-refresh-2026-11-28/README.md)); no summary inference was performed then. Do not revive it as a translation default. Its prior measured isolated translation RSS of 3,699.8 MiB gives a reason to test summary resource fit, not a guarantee. Official model manifest digest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0 and previously used Ollama 0.40.12 archive digest are pinned. The workflow fails before inference if the daemon reports a different model or runtime identity, if the original source/corpus differs, or if the private model cache is nonempty. The official pull does not require bypassing access restrictions.

The new workflow is restricted to this experiment branch. A single job, no redundant standard platform/browser/model dispatch. Source verification covers the exact parent tree apart from the four new harness files and this evidence note. The resource supervisor runs the owned process group with at most four logical CPUs, a sampled summed RSS stop at 6 GiB including the monitor, and a 1,800-second overall screen deadline including pull. Application per-call 240-second timeout and existing 8192 context remain intact. Resource observations are sampled group RSS, not PSS, a cgroup memory ceiling, or whole-machine fit. Samples may miss brief peaks; process groups are not a security sandbox. No model result is implied by preflight or a successful supervisor.

## Local verification

Six actual local Linux subprocess tests passed (normal exit, nonzero exit, bounded timeout, actual 96 MiB allocation exceeding an 80 MiB sampled cap, lingering child cleanup and no overwrite of evidence); all checked resource report persistence and CPU affinity restoration where applicable. Final execution 6/6 in 4.846 seconds. YAML parsed; all workflow shell steps and the standalone runner passed Bash syntax checks. No actual model inference was possible in the local container. Direct git ls-remote still failed DNS, so the exact tested Git blob identities were independently matched through the GitHub connector before branch publication:

- tests/qa_summary_candidate.py: 69010c340b9376874ea1e80b7199f058657343be
- tests/test_qa_summary_candidate.py: acdd3feaae8248af79f11b7b08a3dc86fdd7b7c3
- tests/run_summary_candidate.sh: 54326f7154adca8f040435bbb652756c0491579d
- .github/workflows/summary-candidate-qa.yml: 521c15b2dd7f54909e6f5402a7230b3f49d0e960

Next: inspect actual isolated workflow and raw outputs, verify resource and persistence/exports, review every original semantic criterion before any promotion. Do not rerun repeatedly on failure; retain evidence, diagnose and compare alternatives. The main PR remains at its existing candidate, with language quality, broader speech/speakers, provider access and whole-machine/long-recording resource gates unresolved. No release criteria weakened.
