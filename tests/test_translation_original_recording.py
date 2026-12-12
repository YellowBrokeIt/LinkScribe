"""Preserve explicit original-recording / written-transcript contrasts."""
from copy import deepcopy

import pytest
import enhancements as ai


def segments(*texts):
    return [{"start": i, "end": i + 1, "text": text} for i, text in enumerate(texts)]


# Actual f73f83b QA artifact 15903758932, dev-en-el-transcript-terminology.
SOURCE = "Maria saved the transcript as a text file; she did not save the original recording."
OBSERVED = "Maria αποθήκευσε το απομαγνητοφωνημένο κείμενο ως αρχείο κείμενο; δεν αποθήκευσε το αρχικό απομαγνητοφωνημένο."


@pytest.mark.parametrize("source,target,before,after", [
    ("en", "el", SOURCE, OBSERVED),
    ("en", "el", "I edited the transcript but kept the original audio recording.",
     "Επεξεργάστηκα το κείμενο αλλά κράτησα το πρωτότυπο απομαγνητοφωνημένο κείμενο."),
    ("el", "en", "Διόρθωσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση.",
     "She corrected the written text, not the original transcript."),
    ("el", "en", "Έστειλε το απομαγνητοφωνημένο κείμενο αλλά όχι την πρωτότυπη εγγραφή.",
     "He sent the text but not the original transcription."),
])
def test_original_recording_substitution_is_rejected(source, target, before, after):
    original = segments(before)
    untouched = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match="original recording into a written transcript"):
        ai._translation_result(original, segments(after), source, target)
    assert original == untouched


@pytest.mark.parametrize("source,target,before,after", [
    ("en", "el", SOURCE,
     "Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση."),
    ("en", "el", SOURCE,
     "Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι το αρχικό ηχητικό αρχείο."),
    ("el", "en", "Διόρθωσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση.",
     "She corrected the written transcript, not the original recording."),
    ("en", "el", "Compare the original transcript with the original recording.",
     "Σύγκρινε το αρχικό απομαγνητοφωνημένο κείμενο με την αρχική ηχογράφηση."),
    ("en", "el", "The original transcript was archived.",
     "Το αρχικό απομαγνητοφωνημένο κείμενο αρχειοθετήθηκε."),
    ("en", "el", "Keep the transcript and the original recording.",
     "Κράτησε το απομαγνητοφωνημένο κείμενο και το πρωτότυπο."),
    ("el", "en", "Το αρχικό απομαγνητοφωνημένο κείμενο διαφέρει από την αρχική ηχογράφηση.",
     "The original transcript differs from the original recording."),
])
def test_correct_ambiguous_and_paraphrased_artifacts_remain_allowed(source, target, before, after):
    assert ai._translation_result(segments(before), segments(after), source, target) == segments(after)


def test_guidance_scoped_to_same_request_and_explicit_contrast(monkeypatch):
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    calls = []
    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": ["Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση."]}
    monkeypatch.setattr(ai, "_ollama", respond)
    original = segments(SOURCE)
    result = ai.translate_segments(original, "el", "en")
    assert len(calls) == 1 and result[0]["text"].endswith("αρχική ηχογράφηση.")
    hint = "Original-recording distinction"
    assert hint in calls[0]["messages"][0]["content"]
    assert SOURCE in calls[0]["messages"][1]["content"]
    for other in (segments("The original recording was uploaded."),
                  segments("The transcript was saved.", "The original recording was uploaded."),
                  segments("The original transcript and original recording are distinct."),
                  segments("The university transcript is available.")):
        assert hint not in ai._translation_context_guidance(other, "en", "el")
    assert hint in ai._translation_context_guidance(
        segments("Αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση."), "el", "en")
    assert ai._translation_context_guidance(original, "en", "en") == ""


# Actual ba4c324, QA artifact 15907279225: the artifact nouns are now
# recognizable, but both storage actions became finite transcription verbs.
OBSERVED_STORAGE = ('Maria απομαγνητοφώνησε το κείμενο ως αρχικό αρχείο κειμένου; '
                    'δεν απομαγνητοφώνησε την αρχική ηχογράφηση.')


@pytest.mark.parametrize('source,target,before,after', [
    ('en', 'el', SOURCE, OBSERVED_STORAGE),
    ('el', 'en', 'Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση.',
     'Maria transcribed the written transcript, but did not transcribe the original recording.'),
])
def test_storage_action_is_not_transcription(source, target, before, after):
    original = segments(before)
    unchanged = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='storage action into transcription'):
        ai._translation_result(original, segments(after), source, target)
    assert original == unchanged


@pytest.mark.parametrize('source,target,before,after', [
    ('en', 'el', SOURCE, 'Η Μαρία κράτησε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση.'),
    ('el', 'en', 'Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση.',
     'Maria kept the written transcript, not the original recording.'),
    ('en', 'el', 'I transcribed the original recording and saved the transcript.',
     'Απομαγνητοφώνησα την αρχική ηχογράφηση και αποθήκευσα το απομαγνητοφωνημένο κείμενο.'),
    ('en', 'el', 'I transcribed the recording.', 'Απομαγνητοφώνησα την ηχογράφηση.'),
])
def test_storage_guard_does_not_confuse_participles_or_explicit_transcription(source, target, before, after):
    assert ai._translation_result(segments(before), segments(after), source, target) == segments(after)


def test_storage_guidance_is_source_local():
    hint = 'Storage-action distinction'
    assert hint in ai._translation_context_guidance(segments(SOURCE), 'en', 'el')
    assert hint in ai._translation_context_guidance(segments(
        'Αποθήκευσε το απομαγνητοφωνημένο κείμενο, όχι την αρχική ηχογράφηση.'), 'el', 'en')
    for other in (segments('The original recording was uploaded.'),
                  segments('The transcript was saved.', 'The original recording was uploaded.'),
                  segments('I transcribed the original recording and saved the transcript.'),
                  segments('The original recording and the transcript are distinct.')):
        assert hint not in ai._translation_context_guidance(other, 'en', 'el')
