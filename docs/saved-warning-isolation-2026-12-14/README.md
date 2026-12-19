# Saved processing warning isolation — 14 December 2026

Exact parent: 121e61f803c1793a05604e91a8dac757e7b91971; draft PR #2. Version remains 0.3.0; no gate weakened or closed.

## Actual parent evidence

Push platform, browser, candidate archive and independent QA workflows completed successfully: [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49211466016), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49211466005), [archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49211466084), [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49211466127). Independent Python 3.11/3.13, fresh Linux and real audio upload jobs passed. Exact source recovered from artifact 16716314141 (manifest-bound inner ZIP SHA256 b86cc4b606b9e3a2afd8d172ff7d7c161073d158e08eef8cedcb8eeb7601139d); direct Git DNS unavailable.

Both actual summary shards now pass all six structural cases, including the long Greek case in 1462.037 seconds (22 inference requests, 11 control requests). No semantic approval: long Greek output omits the unaccepted/unpaid qualification of the €128.40 estimate, contains malformed wording ("12 ανεπισταμένη απάντηση"), and retains final/earlier source excerpts separately. English consent summary still omits Hana's obligation to return the recorder; workshop Greek output includes "αναποδομής τελικής προσφοράς". Native translation completed 12/12, 9 automatic passes, 3 reviews, no errors; actual output still has Nicholas for Nikos, Βιτκόιν and grammatical defects. Language resource and accuracy gates remain open.

Actual reports: summary artifact 16717706225, extracted SHA256 bc516e8b7cde8f3eec8bd2a30940b7c467761adfe1040358bf0ad68912f1dbef; long Greek artifact 16718497647, SHA256 5bcfa4620efdca6046615fd9c64364de6b48201d6ed51995fbcd0618f7321443; translation artifact 16718131010, SHA256 a56c37bda4cfa9209f1055b346b1f21cbc51d9aee4a07ea97355f28b80bb5d30.

## Reproduced defect and correction

An oversized warning in a saved metadata record caused the individual record and batch archive snapshot reader to discard all valid warnings and recognition provenance. The existing batch history reader already isolated the oversized entry, so the two views disagreed. Apply the same existing per-entry metadata bounds before whole-object validation, preserving intact warnings and valid surrounding metadata and adding the existing damage notice. Strict backup validation, aggregate metadata caps, original database bytes, write admission and source/derived content remain unchanged.

Local SQLite regression: parent 3/9 passed, candidate 9/9 passed across UTF-8/UTF-16LE/UTF-16BE databases, oversized ASCII/Greek and lone surrogate controls. Detail and archive snapshot agree, batch history retains the same good warning strings, healthy peer unchanged, raw records and journal byte-equivalent, JSON serialization valid. 64 focused tests passed (1.54 s), 777 selected maintained library/backup/metadata/warning tests passed (16.84 s). This is a deliberately injected saved-data corruption regression, not evidence that the actual hosted model corrupted a database. No full local application, browser or native candidate inference claim; no redundant manual hosted rerun.

Tested blobs: library.py f7c61129cf89e6dfb6109de8c45d755cf681a862; tests/test_metadata_warning_salvage.py 4e92856fc6578fc5683d85a2dca1992d5c0a4356.
