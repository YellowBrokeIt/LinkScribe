"""Bound the sentence-boundary lookbehind without changing source units."""
import random
import re
import unicodedata

import pytest
import marian_translation as mt


def reference(text, source):
    punctuation = r"[.!?;\u037e]" if source == "el" else r"[.!?]"
    abbreviations = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc",
                     "e.g", "i.e", "κ", "κα", "δρ", "π.χ", "μ.μ", "π.μ"}
    start = 0
    for boundary in re.finditer(f"({punctuation})(\\s+)", text):
        if boundary.group(1) == ".":
            # Independent whole-prefix oracle: classify composed spelling,
            # but keep all source offsets and original text slices.
            match = re.search(r"([\w.]+)$", unicodedata.normalize("NFC", text[:boundary.start()]))
            preceding = match.group(1) if match else ""
            if (preceding.casefold() in abbreviations or
                    (len(preceding) == 1 and preceding.isupper()) or
                    (preceding.replace(".", "").isupper() and
                     re.fullmatch(r"(?:[^\W\d_]\.)+[^\W\d_]", preceding))):
                continue
        yield text[start:boundary.end()]
        start = boundary.end()
    if start < len(text):
        yield text[start:]


@pytest.mark.parametrize("language", ["en", "el"])
@pytest.mark.parametrize("extended", [False, True])
def test_sentence_scan_parity(language, extended):
    rng = random.Random(20261226)
    pieces = ["Dr.", "κ.", "Α.Β.", "π.χ.", "Mr.", "X.", "a_9", "²", "Ⅳ",
              "α\u0301", "λέξη", "0.875", ".", "!", "?", ";", "\u037e", ",", " ", "\t", "\r\n", "😀"]
    if extended:
        pieces += ["E\u0301.", "Α\u0301.", "É.", "Ά.", "\u0301", "X\u0338"]
    for _ in range(1200):
        text = "".join(rng.choices(pieces, k=rng.randrange(1, 80)))
        actual = list(mt._sentence_units(text, language))
        assert actual == list(reference(text, language))
        assert "".join(actual) == text


@pytest.mark.parametrize("letter", ["a", "α", "Ⅳ"])
def test_long_nonmatching_prefix_is_not_rescanned(letter):
    text = letter * 24990 + ",. End."
    # Instrument the actual regex search boundary rather than a flaky wall-clock cap.
    original_search = mt.re.search

    def bounded_search(pattern, string, *args, **kwargs):
        if pattern == r"([\w.]+)$":
            assert len(string) < 100, "sentence scan must not search a long unrelated prefix"
        return original_search(pattern, string, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(mt.re, "search", bounded_search)
        assert list(mt._sentence_units(text, "en")) == [text[:-4], "End."]
