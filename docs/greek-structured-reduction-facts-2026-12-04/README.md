# Greek structured reduction facts — 2026-12-04

Exact parent b3f9a89c4d0d413115aae399b234b8aec42cddd8, draft PR #2. Parent push platform, browser and candidate archive workflows 47352458587, 47352458699 and 47352458563 passed; PR platform 47352467414 passed. Independent QA 47352458600 passed Python 3.11/3.13 API tests, fresh Linux installation and real PyAV/Whisper/SQLite/upload exports, but both language jobs failed. Translation completed 12/12: 7 automatic passes, 4 review, 1 error; semantic accuracy unapproved. Actual summary job 145108916063 completed five structural passes: both English and both Greek short cases and long English (256.141 s). Long Greek failed after 1173.463 s.

Recovered exact source from artifact 15850930960: outer SHA256 10dd42df66623b7ca00ebbeaaae8b17bf67b0bc66d282c71ff8ad5717e198dc9, inner source ZIP SHA256 6ee6961ad3a77c10f62358923be1ffa20c8d8e286213ec273055c4c0bc45a0aa matches manifest. Actual summary artifact 15853319863 SHA256 ba312bb5686d184a38db791af246eca267c99e56ce6f04f6aee9ba59833a4866 matches GitHub artifact digest; extracted evaluation SHA256 a7f3cfb1c93b41ad78efb866fefe9a039fbffd2ded4cdaa9cd848862f49435e9.

The old Greek sentence-ending grammar let the model end clipped words with punctuation (χρ. and εκφρ…). Two reductions were repeated on already compressed singleton notes, with six total reductions and eventual non-progress failure. Punctuation alone did not establish completeness. The new compact Greek reducer requests one or two independently bounded factual sentences (100 characters per item, native concise prompt) rather than one prose string, rejects cap-saturated items, ellipses, malformed shapes and duplicate normalized facts, and rejoins only validated items. Exact-source compact map selection, quote preservation, regular notes, English path, input budgets, 384-token intermediate limit, round limit, retry budget, model and final summary schema remain unchanged.

Verification: parent replay exactly matched all 27 original transport events and failed with the recorded non-progress error. Candidate matches all 18 pre-reduction events and first reduction differs only in system and schema; actual old response rejected, cleanup acknowledged in replay. A separate simulation used actual map responses and three synthetic inference replies (two reductions, one synthesis); the second reduction input decreased from 684 to 367 bytes because the previous synthetic output was shorter. Synthesis 2987 bytes, 11 authentic chapter starts; independent phase/source/synthesis checks passed. This is not new inference or semantic approval. 76 focused tests passed and 870 selected summary/translation tests passed locally.

Tested blob hashes:
- enhancements.py 6ae6cd99a94c9e8e7f8667a8d42b78ec5279d439
- tests/evaluate_summary_quality.py 9471ffc04f0ed02208ecdb05d1018e38c81f822e
- tests/test_greek_summary_extractive_recovery.py ff61b8db971424cd7ca0fb65c88817c97e56c5c6
- tests/test_greek_summary_quote_truncation.py 83d2ef059e8e72c13cee7dd29d45aa9ce259fe80
- tests/test_greek_summary_length_recovery.py f8cb08d8293a2a636f6ab27d44db656045fefc00
- tests/test_greek_summary_targeted_reduction.py f994e096f25371a5c699d97e41e5ded10a4d0fe9
- tests/test_greek_summary_reduction_ending.py a6e2d9e6772dd7b5ab2641a315564198f6966b24

Limitations: this experiment may omit nuances, reject legitimate ellipsis or cap-sized complete facts, and cannot detect all clipped words or ensure faithfulness. Native Ollama grammar compatibility, speed and actual effectiveness remain unverified. Full local suite and whole-machine resource fit are not claimed. Source access, acoustic quality and bilingual semantic gates remain open. Direct git access failed DNS; exact-source archive and expected-head fast-forward are used instead. No release criteria weakened or closed, version remains 0.3.0. No manual duplicate hosted dispatch.
