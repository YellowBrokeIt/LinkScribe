# Real speech QA: isolate the signed Ubuntu package source (2026-12-15)

Parent: `87010ff8fe06ec46f265beaf4f88977b307b6c5a`. Exact workflow: [49625300165](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49625300165), real speech [job 152832738031](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49625300165/job/152832738031).

The real speech job never reached Python installation, generated speech, or Whisper inference. The Ubuntu 26.04.1 runner's unscoped `sudo apt-get update` fetched Ubuntu repositories successfully but the unrelated Microsoft feed returned HTTP 403 for `resolute/InRelease` and APT exited 100. This is a setup failure, not an ASR accuracy result.

The new workflow only changes the two APT commands in the espeak-ng installation step. Both use the runner's signed Ubuntu deb822 source list, with additional source parts disabled for those commands only. No global source configuration is edited, no signature checks are disabled, no third-party service restriction is bypassed, and APT update/install failures remain fatal. A missing Ubuntu source file fails explicitly. If espeak-ng is already installed APT is not called. Speech generation, dependencies, Whisper model, SQLite/export smoke and all deadlines are unchanged.

Local verification (actual Bash syntax and subprocess execution, temporary mock sudo/python/espeak binaries, temporary source-list path substituted solely for local testing):
- Missing espeak-ng: scoped update, scoped install and Python dependency installation in order.
- APT update exit 100 prevents installation and Python setup.
- APT install exit 100 prevents Python setup.
- Missing source file exits 1 with diagnostic and no package commands.
- Already installed espeak-ng skips APT.
- Actual local APT `--print-uris update` against a temporary signed Ubuntu source definition with sourceparts disabled enumerated only archive.ubuntu.com, without network access. This is not a real signed package download or hosted Ubuntu run.

Exact parent results: independent Python 3.11 and 3.13 tests and fresh Linux installation passed; platform, candidate artifact and browser workflows passed. Native translation completed all 12 (9 automatic passes, 3 reviews, no errors), all six summaries passed structural checks and combined corpus coverage passed. Actual long Greek case completed in 825.82 s, peak combined RSS 4233.2 MiB of 6144, 2455 complete system-memory samples, no swap usage. Host RAM 16,759,431,168 bytes, not a 7.3 GiB whole-machine qualification.

Retrieved native artifacts: long Greek 16923655705 (ZIP SHA256 12b6f0efe0aa30e760e72d34b225a355618dac5dd0efd3ca88cea79a770b4092); short/English 16919174610 (f566018a415b82f9f8b80061d6e4cf7735d24f980f07f5b04521febc05414c41); translation 16922671263 (25614bdff1365f9ef5b3693f246900828676a593067def849f98300a5aa1b6be). Actual Greek summary retained the exact 810.5s Speaker 2 source qualification, including €215 and no payment. Actual long English summary explicitly says capacity 28 and retains the preliminary €146.20 unpaid estimate. The long Greek generated prose still contains broken grammar, e.g. “Η ομάδα παραλάβει” and “12 ανεπισταμένη απάντηση”, and repeats a readability point. No semantic approval is claimed.

The APT path is the conventional Ubuntu runner location; exact hosted path and real espeak/ASR execution still need verification. No application production code, provider policy, model or acceptance gate is changed. No redundant workflow dispatch is needed: the feature push triggers existing QA automatically. The application remains 0.3.0.
