"""Recorded-media substitution observed in actual bbf364b model output."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_near_copy import install, segments, GREEK

SOURCE = "At the start of the community archive meeting, Maria counted 17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private. She wrote the number 42 on a yellow label to identify the storage box, not to count the interviews. The group agreed that a person's silence must never be treated as permission to publish."
OBSERVED = 'Στο αρχικό σημείο της συνέντευξης της κοινωνικής αρχείου, η Μαρία έλεγε 17 αναγραμμένες συνέντευξης. Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα εκτύπωση ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κίτρινο ετικέτα για να ταυτοποιήσει το συρματοφορτο, όχι για να απαριθμήσει τις συνέντευξης. Το ομάδα συμφωνήθηκε ότι η σιωπή μιας ατομικής πρέπει να μην αντιμετωπίζεται ως άδεια να δημοσιοποιηθεί.'


def test_actual_response_rejected_before_publication(monkeypatch):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [[OBSERVED]])
    with pytest.raises(ai.EnhancementError, match="media recording into a printed copy"):
        ai.translate_segments(source, "el", "en")
    assert source == original and len(calls) == 1
    assert "Recorded-media distinction" in calls[0]["messages"][0]["content"]


def test_actual_response_rejected_with_valid_later_paragraph():
    source = segments(SOURCE + "\n\nThe transcript was printed.")
    result = segments(OBSERVED + "\n\nΤο απομαγνητοφωνημένο κείμενο εκτυπώθηκε.")
    with pytest.raises(ai.EnhancementError, match="media recording into a printed copy"):
        ai._translation_result(source, result, "en", "el")


def test_synthetic_correct_response_preserves_source_fields(monkeypatch):
    source = segments(SOURCE)
    reply = GREEK.split("\n\n", 1)[0]
    calls = install(monkeypatch, [[reply]])
    assert ai.translate_segments(source, "el", "en") == [{**source[0], "text": reply}]
    assert len(calls) == 1


@pytest.mark.parametrize("before,after", [
    ("The audio recording is private.", "Η εκτύπωση είναι ιδιωτική."),
    ("The speakers approved one interview. The remaining recordings are private.",
     "Οι ομιλητές ενέκριναν μια συνέντευξη. Τα υπόλοιπα έντυπα είναι ιδιωτικά."),
    ("The video recordings are private.", "Τα εκτυπώματα είναι ιδιωτικά."),
])
def test_explicit_media_print_conflicts(before, after):
    with pytest.raises(ai.EnhancementError, match="media recording into a printed copy"):
        ai._check_translation_recording_print(segments(before), segments(after), "en", "el")


@pytest.mark.parametrize("before,after", [
    ("The audio recording is private.", "Το ηχητικό αρχείο είναι ιδιωτικό."),
    ("The audio recording is private.", "Το πρωτότυπο είναι ιδιωτικό."),
    ("The audio recordings and printouts are private.", "Οι ηχογραφήσεις και οι εκτυπώσεις είναι ιδιωτικές."),
    ("The audio recordings and transcripts are private.", "Οι ηχογραφήσεις και τα έντυπα είναι ιδιωτικά."),
    ("The recording of the payment was delayed.", "Η εκτύπωση καθυστέρησε."),
    ("The interviews were recorded.", "Οι συνεντεύξεις ηχογραφήθηκαν."),
    ("The other audio recordings are private.", "Οι υπόλοιπες καταγραφές είναι ιδιωτικές."),
])
def test_valid_or_ambiguous_context_not_rejected(before, after):
    ai._check_translation_recording_print(segments(before), segments(after), "en", "el")


def test_prompt_is_scoped_and_other_directions_unchanged():
    hint = "Recorded-media distinction"
    assert hint in ai._translation_context_guidance(segments(SOURCE), "en", "el")
    for text in ("The recording of the payment was delayed.", "The audio was saved.",
                 "The documents were printed."):
        assert hint not in ai._translation_context_guidance(segments(text), "en", "el")
    ai._check_translation_recording_print(segments(SOURCE), segments(OBSERVED), "en", "en")
    ai._check_translation_recording_print(segments(SOURCE), segments(OBSERVED), "fr", "el")


def test_worker_replay_preserves_library_highlights_and_backup(monkeypatch, tmp_path):
    import app
    import library
    import library_backup
    import zipfile

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, '_release_audio_models', lambda **kw: None)
    source = segments(SOURCE)
    calls = install(monkeypatch, [[OBSERVED]])
    job = app._new_job('uploaded:fixture.wav', 'Archive meeting')
    app._enhance_and_save(job.id, source, 'en', 'local_audio_ai', None, False, 'el', False,
                          highlights_enabled=True)
    assert job.status == 'done' and len(calls) == 1
    saved = library.get(job.id)
    assert saved['segments'] == source and saved['translations'] == {}
    assert saved['highlights'] is not None
    assert any('media recording into a printed copy' in w for w in job.warnings)
    assert saved['processing_metadata']['warnings'] == job.warnings
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert {'transcript.txt', 'highlights.json'} <= set(archive.namelist())
        assert 'translation_el.txt' not in archive.namelist()
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(job.id) == saved
