"""Actual 980876e translation artifact, request 6; corrected reply is reference text."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

SOURCE = "The team then divided the review work. Maria would check the spelling of personal names, Nikos would check dates against the recording log, and Eleni would compare translated sentences with the original transcript. Eleni was not responsible for approving publication. That decision belonged to Sofia, who had to confirm that each speaker had given permission for the particular interview being released."
OBSERVED = "Ο ομαδικός έχει διαμορφώσει την εξέταση της εργασίας. Μαρία θα ελέγχει την ορθότητα των ονομάτων, Νίκος θα ελέγχει τις ημερομηνίες αντίστοιχα με το ημερολόγιο της καταγραφής, και Ελένι θα συγκρίνει τα μεταφρασμένα κείμενα με το απομαγνητοφωνημέ. Ελένι δεν είναι υπεύθυνη για την εγκρίση δημοσίευσης. Αυτή η απόφαση ανήκει στη Σοφία, η οποία πρέπει να επιβεβαιώσει ότι κάθε μιλώντας έχει δώσει άδεια για την εκτύπωση της επισκέψεως."
REFERENCE = "Στη συνέχεια η ομάδα μοίρασε τη δουλειά του ελέγχου. Η Μαρία θα έλεγχε την ορθογραφία των ονομάτων, ο Νίκος θα έλεγχε τις ημερομηνίες με βάση το ημερολόγιο ηχογράφησης και η Ελένη θα συνέκρινε τις μεταφρασμένες προτάσεις με το αρχικό κείμενο απομαγνητοφώνησης. Η Ελένη δεν ήταν υπεύθυνη για την έγκριση της δημοσίευσης. Αυτή η απόφαση ανήκε στη Σοφία, η οποία έπρεπε να επιβεβαιώσει ότι κάθε ομιλητής είχε δώσει άδεια για τη συγκεκριμένη συνέντευξη που θα δημοσιευόταν."


def test_actual_visit_genitive_is_rejected(monkeypatch):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [[OBSERVED]])
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai.translate_segments(source, "el", "en")
    assert source == original and len(calls) == 1
    assert "Keep interviews as the object" in calls[0]["messages"][0]["content"]


def test_reference_keeps_source_metadata(monkeypatch):
    source = segments(SOURCE)
    calls = install(monkeypatch, [[REFERENCE]])
    assert ai.translate_segments(source, "el", "en") == [{**source[0], "text": REFERENCE}]
    assert len(calls) == 1


@pytest.mark.parametrize("before,after,source,target", [
    ("They approved release of the interview.", "Ενέκριναν τη δημοσίευση της επισκέψεως.", "en", "el"),
    ("They approved release of the interview.", "Ενέκριναν τη δημοσίευση των επισκέψεων.", "en", "el"),
    ("Η δημοσίευση της συνεντεύξεως εγκρίθηκε.", "Publication of the visit was approved.", "el", "en"),
])
def test_inflected_conflicts(before, after, source, target):
    with pytest.raises(ai.EnhancementError, match="changed an interview"):
        ai._check_translation_interview_objects(segments(before), segments(after), source, target)


@pytest.mark.parametrize("before,after,source,target", [
    ("They approved release of the interview.", "Ενέκριναν τη δημοσίευση της συνεντεύξεως.", "en", "el"),
    ("They discussed the interview and the visit.", "Συζήτησαν περί της συνεντεύξεως και της επισκέψεως.", "en", "el"),
    ("Συζήτησαν περί της συνεντεύξεως και της επισκέψεως.", "They discussed the interview and visit.", "el", "en"),
    ("They discussed the interview and the visit.", "Συζήτησαν για την επίσκεψη και τη συνομιλία.", "en", "el"),
])
def test_valid_or_mixed_objects(before, after, source, target):
    ai._check_translation_interview_objects(segments(before), segments(after), source, target)


def test_passive_publication_guidance_is_scoped():
    for before in (SOURCE, "The interview being released was approved.", "The interviews to be published were approved."):
        assert "Keep interviews as the object" in ai._translation_context_guidance(segments(before), "en", "el")
    for before in ("The interview was private.", "The interview about a published book was private."):
        assert "Keep interviews as the object" not in ai._translation_context_guidance(segments(before), "en", "el")


def test_worker_preserves_original_and_validated_backup(monkeypatch, tmp_path):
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
    assert any('changed an interview' in w for w in job.warnings)
    assert saved['processing_metadata']['warnings'] == job.warnings
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert {'transcript.txt', 'highlights.json'} <= set(archive.namelist())
        assert 'translation_el.txt' not in archive.namelist()
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(job.id) == saved
