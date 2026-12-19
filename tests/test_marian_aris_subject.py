"""Conservative source-bound repair of an observed personal-name mistranslation."""
from copy import deepcopy

import pytest
import enhancements as ai
import marian_translation as mt


@pytest.mark.parametrize("original,wrong,expected", [
    ("Ο Άρης μέτρησε απόσταση 0.48 χιλιομέτρων.", "Mars measured a distance of 0.48 km.", "Aris measured a distance of 0.48 km."),
    ("Πριν από την ανάρτηση, ο Άρης ζήτησε μια αλλαγή.", "Before posting, Mars requested a change.", "Before posting, Aris requested a change."),
    ("Ο Άρης ζήτησε βοήθεια.", "Mars asked for help.", "Aris asked for help."),
])
def test_source_and_target_predicate_agree(original, wrong, expected):
    assert mt._repair_aris_subject(original, wrong, "el", "en") == expected


@pytest.mark.parametrize("original,wrong", [
    ("Ο Άρης είναι πλανήτης.", "Mars is a planet."),
    ("Ο Άρης ζήτησε κάτι στον μύθο του θεού.", "Mars requested something in the myth of the god."),
    ("Ο Άρης ζήτησε βοήθεια από τον Άρη.", "Mars requested help."),
    ("Ο Άρης ζήτησε βοήθεια.", "Mars requested help from Mars."),
    ("Ο Άρης ζήτησε βοήθεια.", "Mars requested help from Aris."),
    ("Ο Άρης μέτρησε την απόσταση.", "Mars requested the distance."),
    ("Ο Άρης μέτρησε την απόσταση.", "Aris measured the distance."),
    ("Ο Άρης μέτρησε την απόσταση.", "Ares measured the distance."),
    ("Ο Άρης μέτρησε την απόσταση.", "The distance to Mars was measured."),
    ("Ο Άρης μέτρησε την απόσταση.", "Planet Mars measured the distance."),
    ("Ο Άρης ζήτησε βοήθεια.\n", "Mars asked for help."),
    ("«Ο Άρης ζήτησε βοήθεια.»", "Mars asked for help."),
    ("Ο Άρης ζήτησε βοήθεια.", "Super-Mars asked for help."),
    ("Ο Άρης ζήτησε βοήθεια.", "mars asked for help."),
])
def test_unbound_or_ambiguous_names_are_unchanged(original, wrong):
    assert mt._repair_aris_subject(original, wrong, "el", "en") == wrong


def test_other_direction():
    assert mt._repair_aris_subject("Ο Άρης ζήτησε βοήθεια.", "Mars asked for help.", "en", "el") == "Mars asked for help."


def test_native_fragment_replay_preserves_metadata(monkeypatch):
    # Observed native replies, artifact 16600560099; these are exposed cases.
    source = [{"start": 0.75, "end": 180.0, "speaker": "Speaker 7", "text":
               "Ο Άρης μέτρησε απόσταση 0.48 χιλιομέτρων και διόρθωσε μια πινακίδα που έγραφε 4.8."},
              {"start": 180.0, "end": 190.0, "speaker": "Speaker 7", "text":
               "Πριν από την προγραμματισμένη ανάρτηση του χάρτη GR-95, ο Άρης ζήτησε να αφαιρεθεί η διαδρομή πρόσβασης στην ιδιωτική κατοικία του φύλακα."}]
    replies = ["Mars measured a distance of 0.48 km and fixed a sign that read 4.8.",
               "Prior to the scheduled posting of the GR-95 map, Mars requested that the access route to the keeper's private residence be removed."]
    before = deepcopy(source)
    calls = []

    class Tokens:
        def encode(self, text, out_type=str):
            return text.split()

    def infer(*args):
        calls.extend(args[-1])
        return [replies[[s["text"] for s in source].index(text)] for text in args[-1]]

    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setattr(mt, "_load_model", lambda *args: (object(), Tokens(), Tokens()))
    monkeypatch.setattr(mt, "release_model", lambda: None)
    monkeypatch.setattr(mt, "_translate_batch", infer)
    assert ai.translate_segments(source, "en", "el") == [
        {**s, "text": reply.replace("Mars", "Aris")} for s, reply in zip(source, replies)]
    assert calls == [s["text"] for s in source] and source == before
