"""Captured 084217e native reply (archive request index 7); reference is human text."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

SOURCE = "Nikos also explained the local processing arrangement. The language model received transcript text, while the audio stayed in the transcription pipeline. The group had disabled outside network access during review. They could still edit a speaker's name in the saved text, but an edited transcript would need a new translation; the previous translation could no longer be assumed to match."
OBSERVED = "Νικός επίσης εξήγησε την τοπική διατάξη της επεξεργασίας. Το πρότυπο γλώσσας λαμβάνει το απομαγνητοφωνημένο κείμε. Η ομάδα είχε απενεργοποιήσει την εξωτερική πρόσβαση στο δίκτυο κατά τη διαδικασία. Μπορούσαν να επεξεργαστούν το όνομα ενός μουσικού στο αποθηκευμένο κείμενο, αλλά ένα επεξεργασμένο απομαγνητοφωνημένο κείμενο θα απαιτούσε μια νέα μετάφραση; το προηγούμενο μετάφραση δεν μπορεί να υποθεταστεί να αντιστοιχεί."
REFERENCE = "Ο Νίκος εξήγησε επίσης τον τρόπο τοπικής επεξεργασίας. Το γλωσσικό μοντέλο λάμβανε το κείμενο της απομαγνητοφώνησης, ενώ ο ήχος παρέμενε στη διαδικασία απομαγνητοφώνησης. Η ομάδα είχε απενεργοποιήσει την εξωτερική πρόσβαση στο δίκτυο κατά τον έλεγχο. Μπορούσαν ακόμη να επεξεργαστούν το όνομα ενός ομιλητή στο αποθηκευμένο κείμενο, αλλά ένα επεξεργασμένο κείμενο απομαγνητοφώνησης θα χρειαζόταν νέα μετάφραση· δεν μπορούσαν πλέον να θεωρούν δεδομένο ότι η προηγούμενη μετάφραση αντιστοιχούσε στο κείμενο."


def test_actual_speaker_substitution(monkeypatch):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [[OBSERVED]])
    with pytest.raises(ai.EnhancementError, match="changed a speaker's name"):
        ai.translate_segments(source, "el", "en")
    assert source == original and len(calls) == 1
    assert "Speaker-name distinction" in calls[0]["messages"][0]["content"]


def test_reference_preserves_metadata(monkeypatch):
    source = segments(SOURCE)
    calls = install(monkeypatch, [[REFERENCE]])
    assert ai.translate_segments(source, "el", "en") == [{**source[0], "text": REFERENCE}]
    assert len(calls) == 1


@pytest.mark.parametrize("before,after", [
    ("Edit the speaker’s name.", "Επεξεργαστείτε το όνομα του μουσικού."),
    ("Check the name of the speaker.", "Ελέγξτε το όνομα της μουσικού."),
    ("Check the speakers' names.", "Ελέγξτε τα ονόματα των μουσικών."),
])
def test_explicit_incompatible_identity(before, after):
    with pytest.raises(ai.EnhancementError, match="changed a speaker's name"):
        ai._translation_result(segments(before), segments(after), "en", "el")


@pytest.mark.parametrize("before,after", [
    ("Edit the speaker's name.", "Επεξεργαστείτε το όνομα του ομιλητή."),
    ("Edit the speaker's name.", "Αλλάξτε το όνομα του προσώπου που μιλάει."),
    ("Check the speaker's name and the musician's name.", "Ελέγξτε το όνομα του μουσικού και του ομιλητή."),
    ("The guitarist was the speaker. Edit the speaker's name.", "Ο κιθαρίστας ήταν ο ομιλητής. Αλλάξτε το όνομα του μουσικού."),
    ("Edit the speaker's name. They interviewed an artist.", "Αλλάξτε το όνομα του μουσικού."),
    ("Edit the speaker's name.", "Ελέγξτε το όνομα του ομιλητή και του μουσικού."),
])
def test_valid_or_ambiguous_context(before, after):
    assert ai._translation_result(segments(before), segments(after), "en", "el") == segments(after)


def test_guidance_is_request_local():
    assert "Speaker-name distinction" in ai._translation_context_guidance(segments(SOURCE), "en", "el")
    for before in ("The speaker was on the table.", "Edit the musician's name.", "The speaker's name and the singer's name were checked."):
        assert "Speaker-name distinction" not in ai._translation_context_guidance(segments(before), "en", "el")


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
    assert any("changed a speaker's name" in w for w in job.warnings)
    assert saved['processing_metadata']['warnings'] == job.warnings
    with zipfile.ZipFile(job.workdir / 'transcript.zip') as archive:
        assert {'transcript.txt', 'highlights.json'} <= set(archive.namelist())
        assert 'translation_el.txt' not in archive.namelist()
    backup, count = library_backup.make_backup()
    assert count == 1
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'restored.sqlite3')
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(job.id) == saved
