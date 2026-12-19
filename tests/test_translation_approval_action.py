"""Focused synthetic controls for explicit approval/supervision substitution."""
from copy import deepcopy

import enhancements as ai
import pytest


def segments(*texts):
    return [{"text": text, "start": i, "end": i + 1} for i, text in enumerate(texts)]


@pytest.mark.parametrize("source,target,before,after", [
    ("en", "el", "Giannis approves the text.", "Ο Γιάννης επιβλέπει το κείμενο."),
    ("en", "el", "Anna approved the publication.", "Η Άννα επέβλεψε τη δημοσίευση."),
    ("en", "el", "Anna approved the publication.", "Η Άννα επέβλεπε τη δημοσίευση."),
    ("en", "el", "Anna approved the publication.", "Η Άννα επετηρούσε τη δημοσίευση."),
    ("en", "el", "They must approve the recording.", "Πρέπει να επιτηρούν την ηχογράφηση."),
    ("en", "el", "She is approving the text.", "Παρακολουθεί το κείμενο."),
    ("el", "en", "Ο Γιάννης εγκρίνει το κείμενο.", "Giannis supervises the text."),
    ("el", "en", "Η Άννα ενέκρινε τη δημοσίευση.", "Anna monitored the publication."),
    ("el", "en", "Το κείμενο εγκρίθηκε.", "The text was overseen."),
    ("el", "en", "Πρέπει να εγκρίνουν την απόφαση.", "They must oversee the decision."),
])
def test_conflicting_action_rejected_without_mutating_input(source, target, before, after):
    original, translated = segments(before), segments(after)
    snapshots = deepcopy((original, translated))
    with pytest.raises(ai.EnhancementError, match="changed approval into supervision"):
        ai._check_translation_approval_action(original, translated, source, target)
    assert (original, translated) == snapshots


@pytest.mark.parametrize("source,target,before,after", [
    ("en", "el", "Giannis approves the text.", "Ο Γιάννης εγκρίνει το κείμενο."),
    ("en", "el", "Anna approved the publication.", "Η Άννα συναίνεσε στη δημοσίευση."),
    ("el", "en", "Ο Γιάννης εγκρίνει το κείμενο.", "Giannis consents to the text."),
    ("el", "en", "Η Άννα ενέκρινε τη δημοσίευση.", "Anna authorized publication."),
    ("en", "el", "She supervises the recording.", "Επιβλέπει την ηχογράφηση."),
    ("en", "el", "She approves and monitors the recording.", "Επιβλέπει την ηχογράφηση."),
    ("el", "en", "Ενέκρινε και επέβλεψε το έργο.", "She oversaw the project."),
    ("el", "en", "Εγκρίνει και επιβλέπει το έργο.", "She monitors the project."),
    ("en", "el", "He approves the recording.", "Εγκρίνει την ηχογράφηση και την επιβλέπει."),
    ("en", "en", "She approves the recording.", "She monitors the recording."),
    (None, "el", "She approves the recording.", "Επιβλέπει την ηχογράφηση."),
])
def test_correct_or_out_of_scope_action_not_rejected(source, target, before, after):
    ai._check_translation_approval_action(segments(before), segments(after), source, target)


def test_correct_approval_in_another_entry_does_not_hide_substitution():
    with pytest.raises(ai.EnhancementError, match="changed approval into supervision"):
        ai._check_translation_approval_action(
            segments("Giannis approves the text.", "Anna approves the video."),
            segments("Ο Γιάννης επιβλέπει το κείμενο.", "Η Άννα εγκρίνει το βίντεο."),
            "en", "el",
        )
