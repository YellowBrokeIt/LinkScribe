# Noisy-pause regression and bounded quiet-edge ablation — 2026-12-20

Prior exact-head run [50642765719](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50642765719) completed; downloaded artifact 17373520484 independently matched SHA-256 9f080d62621fa90e4e3a2cb61f59899b6407c401230e1bea27f33f473cba5330.

| Noisy exposed input | Digital split WER | Adaptive split WER | Deleted words digital → adaptive |
|---|---:|---:|---:|
| English, 90 reference words | 33/90 | 31/90 | 24 → 8 |
| Greek, 146 reference words | 39/146 | 34/146 | 21 → 10 |

Despite modest gains, adaptive failed semantic quality. The clean large-v3 physical results (3/90 and 19/146) do not transfer to +/-16 PCM perturbation. English final 6.94 s window returned raw 0–29.98 s "Thank you." and Greek 8.04 s window raw 0–29.98 s "Υπότιτλοι AUTHORWAVE". Clamping these intervals does not make the words correct. Both nonspeech controls rejected; neither partition is approved. Adaptive took 56.900/117.852 seconds and 3275042816 bytes peak worker RSS. Not a whole-machine measurement.

This isolated experiment tests only whether edge noise is a contributing factor. Same original noisy files, adaptive partition, model, options and caps; zero only contiguous edge frames with peak <= 0.0006, at least 200 ms, at most 1 s per edge. No sample removal, retiming or source mutation. The threshold is chosen for the exposed perturbation and is NOT a general speech detector or a production setting; quiet speech can be modified. Retain original/masked PCM identities and spans, and raw hypotheses. Compare to the retained adaptive result without repeating it. Seven local NumPy tests passed (including unchanged interior, cap, overlap, invalid input and mock native boundary); no actual new native inference or acceptance claim. Do not promote on these exposed cases. Feature head at start 45b70c456f2fa63f7c1ff0bb97652eae673a4490. Direct Git access failed DNS. No release criteria changed.
