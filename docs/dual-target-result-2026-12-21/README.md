# Dual-target result download availability — 21 December 2026

Exact feature parent 2cc266c047474f4f01bdf4aab858cc1a183c5184 (draft PR #2);
stable 71812b370eeb49774a465331290442a817eeb49a unchanged. Direct git DNS
failed. Recovered parent from archive artifact 17426729019 (outer SHA256
0336ad3504e56e229f00e65dad71eab91641dd6abded7c8f44e6957f30e33bf4,
inner e1c7b3f0726a7875a64480b91027a3b44e1f51a854b3052b06c6fd56dd114cf1);
manifest and the five parent blobs checked against GitHub.

## Actual scoped translation experiment decision

Native run 50789936420, job 156737328846, exact trigger commit
32106c1f7f2aa1118fe3f2801039a4863c24fd46, finished on 21 December.
The job exited successfully but evaluation was REVIEW, not PASS: one case,
0 pass, 1 review, 0 errors; not the entire corpus. Actual downloaded artifact
17434425225 SHA256 6d3d1e998d54e8ba31932574df44b0ba83f86fe61872193851844ad7c895d4ce
matches uploaded digest in actual logs; report SHA256
711ca3d7bc56cad4e069150f21c4877bb17a0f4ffeb4763104afb2ceb85ff665.
Report binds clean exact trigger, Qwen3 4B and Ollama 0.40.12, same model digest
as earlier trial. 711.106 seconds case, nine inference/five control calls.
The protected clause now reads "η άδεια είχε δοθεί ενώ είχε μόνο ζητηθεί";
structural checks pass. Full output inspection found material remaining
errors: "local archive" rendered as "επικοινωνιακό αρχείο"; "charge of
€125.00" as "χαρτοφυλάκιος €125,00"; "only 3 speakers had agreed to public
release" loses the recordings as the object ("ομιλητές ... να
δημοσιοποιηθούν"); Eleni rendered inconsistently ("Ηλένη"/"Ελένι") and missing
the name indicator. Numerous other grammatical and semantic problems.
Reject aa413c7 and its parent from promotion; preservation of one clause
does not establish faithful translation. No default/model/gate change.

## Reproduced application defect and correction

A completed live or recovered job's status advertised only one translation
language, although saved generation supports English AND Greek. Result
preview only got the second target after a separate optional GET. If that
read failed, four real download routes remained hidden, even though all
eight exact routes and the saved record were available. The edit/generation
refresh paths also propagated the first target only.

New status metadata lists all saved targets while retaining the legacy
first-target field. The initial renderer, saved-job recovery and editor
refreshes carry the complete list. An explicit empty list wins over stale
legacy metadata. No changes to canonical records, formats, model calls,
source/permission rules, or legacy endpoint behavior.

Local parent regression: Python real ASGI API failed with KeyError;
new Node checks failed 4/5 (three dual-target hydration failures and
empty-list precedence). After change: selected Python 46 passed, 10 skipped
(optional browser/native paths); all 10 actual renderer/timeout Node
checks passed; all nine maintained Node scripts passed. New separate actual
Chromium test passed in 5.20 s: real status from SQLite, deliberately
unavailable optional details request, eight visible exact-language links
with actual HTTP API response 200 for each, 390/320 px no horizontal overflow,
original outputs unchanged. Browser uses the existing ASGI bridge, not
native model inference or external HTTP. A broader combined local browser
invocation timed out at the container execution limit after five passing
cases; no full browser-suite pass claimed. The five executable/test
blob hashes equal the locally tested files.

No production default/version/gate changes, no expensive hosted rerun
launched for this isolated UI/status fix. Full exact-head integration
and remaining language/speech/provider/resource gates remain open.
