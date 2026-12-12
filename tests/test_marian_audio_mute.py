"""Source-bound repair of an observed native audio-channel command error."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
import enhancements as ai
import marian_translation as mt

# Actual retained native outputs, artifact 16600560099 (already exposed).
SOURCE = [
    {"start": 0.75, "end": 8.0, "speaker": "Speaker 6", "text":
     "Phoebe quoted a stage cue: 'Mute the audience channel and announce that rehearsal is over.'"},
    {"start": 8.0, "end": 15.25, "speaker": "Speaker 6", "text":
     "She was explaining the script, not asking the software to end the session."},
]
REPLIES = {
    "Phoebe quoted a stage cue:": "Η Φοίβη παρέθεσε ένα σκηνικό σύνθημα:",
    "Mute the audience channel and announce that rehearsal is over.":
        "Κούνησε το κανάλι του κοινού και ανήγγειλε ότι η πρόβα τελείωσε.",
    "She was explaining the script, not asking the software to end the session.":
        "Εξηγούσε το σενάριο, δεν ζητούσε από το λογισμικό να τελειώσει τη συνεδρία.",
}


def test_actual_native_reply_replay_through_application(monkeypatch):
    class Tokens:
        def encode(self, text, out_type=str):
            return list(text)

        def decode(self, tokens):
            return "".join(tokens)

    calls = []

    def infer(batch, **kwargs):
        assert kwargs["return_end_token"] is True
        texts = ["".join(tokens) for tokens in batch]
        calls.extend(texts)
        return [SimpleNamespace(hypotheses=[list(REPLIES[text]) + ["</s>"]]) for text in texts]

    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setattr(mt, "_load_model", lambda *args: (SimpleNamespace(translate_batch=infer), Tokens(), Tokens()))
    monkeypatch.setattr(mt, "release_model", lambda: None)
    before = deepcopy(SOURCE)
    assert ai.translate_segments(SOURCE, "el", "en") == [
        {**SOURCE[0], "text": REPLIES["Phoebe quoted a stage cue:"] + " '" +
         REPLIES["Mute the audience channel and announce that rehearsal is over."].replace("Κούνησε", "Σίγασε") + "'"},
        {**SOURCE[1], "text": REPLIES[SOURCE[1]["text"]]},
    ]
    assert SOURCE == before and calls == list(REPLIES)


@pytest.mark.parametrize("original,wrong,expected", [
    ("Mute the audio channel.", "Κούνησε το κανάλι ήχου.", "Σίγασε το κανάλι ήχου."),
    ("mute the microphone channel", "κούνησε το κανάλι του μικροφώνου", "σίγασε το κανάλι του μικροφώνου"),
    ("Mute the audience channel and announce the result.", "Κούνησε το κανάλι του κοινού και ανακοίνωσε το αποτέλεσμα.",
     "Σίγασε το κανάλι του κοινού και ανακοίνωσε το αποτέλεσμα."),
])
def test_explicit_matched_object(original, wrong, expected):
    assert mt._repair_audio_mute(original, wrong, "en", "el") == expected


@pytest.mark.parametrize("original,wrong", [
    ("Shake the audience channel.", "Κούνησε το κανάλι του κοινού."),
    ("Do not mute the audience channel.", "Κούνησε το κανάλι του κοινού."),
    ("Mute the channel.", "Κούνησε το κανάλι του κοινού."),
    ("Mute the audio channel.", "Κούνησε το κανάλι του κοινού."),
    ("Mute the audience channel.", "Σίγασε το κανάλι του κοινού."),
    ("Mute the audience channel.", "Βάλε σε σίγαση το κανάλι του κοινού."),
    ("Mute the audience channel and shake the box.", "Κούνησε το κανάλι του κοινού και το κουτί."),
    ("Mute the audience channel and unmute the monitor.", "Κούνησε το κανάλι του κοινού και την οθόνη."),
    ("Mute the audience channel and the audio channel.", "Κούνησε το κανάλι του κοινού."),
    ("Mute the audience channel only if asked.", "Κούνησε το κανάλι του κοινού."),
    ("Mute the audience channel.", "Κούνησε το κανάλι του κοινού μόνο αν χρειαστεί."),
    ("Mute the audience channel.", "Κούνησε το κανάλι του κοινού και κούνησε το κουτί."),
    ("Mute the audience channel.", "Κούνησε το κανάλι του κοινού και το κανάλι ήχου."),
    ('Mute the audience channel and say "hello".', "Κούνησε το κανάλι του κοινού."),
    ("Mute the audience channel.", '"Κούνησε το κανάλι του κοινού."'),
    ("Mute the audience channel.", "Μην κούνησε το κανάλι του κοινού."),
    ("Mute the audience channel and announce the result.", "Κούνησε το κανάλι του κοινού."),
    ("Mute the audience channel.", "Κούνησε το κανάλι του κοινού και ανακοίνωσε το αποτέλεσμα."),
])
def test_ambiguous_or_already_correct_fragments_are_unchanged(original, wrong):
    assert mt._repair_audio_mute(original, wrong, "en", "el") == wrong


def test_other_translation_directions_are_unchanged():
    assert mt._repair_audio_mute("Mute the audio channel.", "Κούνησε το κανάλι ήχου.", "el", "en") == "Κούνησε το κανάλι ήχου."
