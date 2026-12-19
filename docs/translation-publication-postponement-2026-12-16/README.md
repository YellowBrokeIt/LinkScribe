# Publication postponement translation admission — 2026-12-16 (Athens)

Parent: 4839f555b4ebd54517ff17c66d1bde590cc0d719. Stable master: 71812b370eeb49774a465331290442a817eeb49a. Reviewed release gates and latest continuation evidence before choosing this development-corpus regression.

## Actual parent outcomes

[Independent QA 49649506808](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49649506808): both API/regression Python suites, fresh Linux install, actual speech integration, translation and long Greek summary passed their execution checks. The short summary job and combined structural corpus check failed: Greek quotation/correction was rejected as an oversized direct summary. Five of six native summaries passed structural checks; 12 translations completed (9 automatic pass, 3 review). These are not semantic approvals. Actual speech log job 152919402271 confirms the previous Ubuntu package-source correction works: 8.753560-second synthesized English WAV, PyAV, actual Whisper tiny, SQLite and exports. The brand name was misrecognized as "link crybap", so no broad speech quality approval. Platform tests 49649506889, browser 49649506745, candidate artifacts 49649506769 passed. Long Greek resource run took 806.235 seconds and passed the existing 6144 MiB process-memory ceiling on a host reporting 16759427072 bytes of RAM, with no OOM counter increase. It does not qualify whole-machine 7.3 GiB fit.

The actual long English-to-Greek archive translation rendered "the team would postpone publication" as "οι ομάδες θα αναβαίνουν δημοσίευση". The surrounding silence-consent contrast was preserved, so the existing contrast guard did not reject this passage. The exact final paragraph also contains other wrong privacy/release wording. This is a previously exposed development regression, not a new held-out evaluation. No frozen corpus modified.

## Candidate

Add request-local guidance for explicit postponement of publication/release and a narrow conflicting Greek ascent-action detector. Compare paragraph pairs, suppress the detector for mixed source ascent/upload actions, and do not reject legitimate paraphrases merely for lacking a particular word. Apply admission both during bounded batch completion and final assembly. Share the existing recovery allowance; no extra inference or deadline, model, provider, resource or release-gate change. If the conflict persists or the allowance is spent, reject the translation and retain the original. This is not a general semantic validator.

## Local verification and provenance

Exact parent source recovered from candidate artifact 16932035019 (outer SHA256 8a83b8bdd02d3f185d44ca6774c84d0790dda63bc1d475dff7dac849f5ff1b9f; inner ZIP SHA256 92da5239c4a643fa2bc64ac715f096cc9e7efffc9c60c77f59c1ede270510e62). Parent enhancements.py Git blob bf5c6b6b44b5dc92b035079c0191f166732c024c matched connector. Direct Git DNS resolution unavailable; used connector. Actual translation artifact 16933511742 outer SHA256 993dd044bd58f9d8f64ee783ddb6284d1e8060d1c9669989e797ca9124fa8724; translation-evaluation.json SHA256 85e98dca049aa2a78642195425073b8dca251543fbac0efde0596d79ad5d40bc. Short summary artifact 16932536606 outer SHA256 eaaa7e4e3291703d9994dd42c1aeaa52b2b3b879af034292be2785e91758f438; long Greek 16932288873 outer SHA256 552b6db511a8f98d431849c27ac32ce01fb1b7b5b55f823e0ffc39c0057dcdcc.

Actual paragraph regression: parent failed to reject; candidate passed. 16 focused tests passed, including synthetic successful recovery, repeated failure, spent-retry rejection, no input mutation and negative controls. Combined local translation and Ollama suite: 1350 passed. Actual full archive response replay: 14/14 recorded requests (9 inference, 5 cleanup), with original request payloads and deadlines matched exactly except the new contextual hint; parent reproduced saved artifact exactly, candidate rejected the actual defective output and used the same request count. Replay did not execute new inference. Successful recovery controls use reference responses, not a real new model result. Tested source blob 7f81e34544da08e37e201286da1dbb7a8a918b4d and test blob 09dc8814ea29c01658a11a2306b61cd0789d3cf9.

## Open

Fresh native candidate translation and summary execution and independent semantic review, Greek direct summary size reliability, other privacy/release mistranslations, live-provider accessibility, broader actual ASR/speaker accuracy and whole-machine 7.3 GiB resource qualification remain open. No version change, no gate closure or release. No redundant manual hosted dispatch.
