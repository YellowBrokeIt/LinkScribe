# Path/query source identity — 2026-12-27

Parent 05b189fbe0e27c260c581146ac035b3256ebd8e0; feature/PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7 (parent is 80 ahead, zero behind).

The exact parent parser silently discards contradictory, blank or repeated explicit v query parameters on path-addressed YouTube links. This risks transcribing a different video than intended. Reproduced on short, Shorts, live, embed and nocookie URLs. Reject inconsistent explicit IDs before constructing the canonical link; a single matching v and ordinary sharing/timestamp query fields remain accepted. No acquisition fallback, provider policy or other provider route changed.

Local Python 3.13: exact parent sources.py Git blob 5d0ddc94e8e9ac084b844bdedc123a3af2e47708. New focused pytest: 22 passed, 30 failed on parent; all 52 pass on candidate. Combined pytest suite: 110 passed in 0.17 seconds, including exact existing test_source_authority_routes.py (3a1b4981290c4bf2cb4053a19ce4e90a58fa10b5) and test_source_link_identity.py (f23de1a9d15e94d6e9bc38416b34c19071352c87). Candidate blobs c1199acfefd7ab5af8b28e64acde16800f4af1b7 and 4472758a3424df5e7d0a7cb7ae5b5e02c72e7f6e.

Fresh feature push workflow 51499765927 failed three platform jobs with no reported steps; Ubuntu job 159211952554 log retrieval returned HTTP404 BlobNotFound. Git DNS failed; native av and faster_whisper unavailable. This is a local parser regression, not live link or complete application verification. No costly hosted rerun, release gate change or version change.
