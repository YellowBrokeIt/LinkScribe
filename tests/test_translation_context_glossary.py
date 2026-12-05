"""Contextual terminology hints for audio transcripts; synthetic replies only."""
from copy import deepcopy

import enhancements as ai


def run_translation(monkeypatch, segments, target, source_language, replies):
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_MODEL", raising=False)
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_MODEL", raising=False)
    calls = []

    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": list(replies)}

    monkeypatch.setattr(ai, "_ollama", respond)
    before = deepcopy(segments)
    result = ai.translate_segments(segments, target, source_language)
    assert segments == before
    assert len(calls) == 1
    return calls[0], result


def test_english_audio_transcript_gets_distinct_greek_terms(monkeypatch):
    source = [
        {"start": 0, "end": 4,
         "text": "Maria saved the transcript as a text file; she did not save the original recording."},
        {"start": 4, "end": 8,
         "text": "Transcription took 12 minutes. Translation into Greek has not started yet."},
    ]
    replies = [
        "Η Μαρία αποθήκευσε το απομαγνητοφωνημένο κείμενο ως αρχείο κειμένου· δεν αποθήκευσε την αρχική ηχογράφηση.",
        "Η απομαγνητοφώνηση διήρκεσε 12 λεπτά. Η μετάφραση στα ελληνικά δεν έχει αρχίσει ακόμη.",
    ]
    request, result = run_translation(monkeypatch, source, "el", "en", replies)
    system = request["messages"][0]["content"]
    user = request["messages"][1]["content"]
    assert "Audio-transcription terminology for this context" in system
    assert "απομαγνητοφωνημένο κείμενο" in system
    assert "απομαγνητοφώνηση" in system and "μετάφραση" in system
    assert "Maria saved the transcript" in user and "Translation into Greek" in user
    assert result[1]["text"] == replies[1]


def test_greek_audio_transcript_gets_distinct_english_terms(monkeypatch):
    source = [{"start": 0, "end": 5,
               "text": "Η απομαγνητοφώνηση της ηχογράφησης αποθηκεύτηκε ως κείμενο. Η μετάφραση δεν έχει αρχίσει."}]
    replies = ["The transcription of the recording was saved as text. Translation has not started."]
    request, result = run_translation(monkeypatch, source, "en", "el", replies)
    system = request["messages"][0]["content"]
    assert "Audio-transcription terminology for this context" in system
    assert "'transcript'" in system and "'transcription'" in system and "'translation'" in system
    assert result[0]["text"] == replies[0]


def test_academic_transcript_does_not_receive_audio_glossary(monkeypatch):
    source = [{"start": 0, "end": 3,
               "text": "The university transcript lists completed courses and grades."}]
    request, _ = run_translation(
        monkeypatch, source, "el", "en",
        ["Το πανεπιστημιακό αντίγραφο καταγράφει τα ολοκληρωμένα μαθήματα και τους βαθμούς."],
    )
    assert "Audio-transcription terminology" not in request["messages"][0]["content"]


def test_recording_without_transcript_term_does_not_receive_audio_glossary(monkeypatch):
    source = [{"start": 0, "end": 3, "text": "The recording was uploaded yesterday."}]
    request, _ = run_translation(monkeypatch, source, "el", "en", ["Η ηχογράφηση μεταφορτώθηκε χθες."])
    assert "Audio-transcription terminology" not in request["messages"][0]["content"]


def test_greek_manuscript_transcription_does_not_receive_audio_glossary(monkeypatch):
    source = [{"start": 0, "end": 3,
               "text": "Η μεταγραφή του χειρογράφου παραμένει πιστή στο πρωτότυπο."}]
    request, _ = run_translation(
        monkeypatch, source, "en", "el", ["The manuscript transcription remains faithful to the original."],
    )
    assert "Audio-transcription terminology" not in request["messages"][0]["content"]
