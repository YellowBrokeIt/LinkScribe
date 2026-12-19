"""Greek grammatical case must not be confused with distinct personal names."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as ai


# Actual Marian paragraph-context output, artifact 16600560099 (not semantic approval).
OBSERVED_TEXT = "In the rail model workshop, Philip tried a small freight train, not a passenger train. The license plates numbered 46 and 62 stated lines of the model rather than times of departure of actual trains. Angeliki recorded the route on a sheet with code MR-64, so that the same test could be repeated.\n\nChristos had loaned Angeliki the track change controller for the workshop. She could use it but not give it to another. Philip controlled the connections, without taking ownership of the controller. After the test, Angeliki would return it to Christos before the club's exhibition opened.\n\nIn the list of spare parts, a small wheel pack cost €31.80 rather than €318.00. The price was for the entire package, not each wheel separately. Philip did not state that he bought the package; he simply compared the listed price to an older offer. No purchase should be added to the expenses just because a price was mentioned.\n\nIf the switch had been broken, the train would have stopped before the bridge. This did not happen. The train passed under the bridge and stopped at the checkpoint, because Philip requested it. Angeliki stressed that a hypothetical fault should not be written as a real incident in the report.\n\nIn the end, Christos allowed a photo of the model to be posted in the newsletter. He did not allow his personal phone to be published that appeared on a rough paper next to it. The photo needed a cut before it was used. The MR-64 report would describe the route under the bridge, the intentional termination and return of the controller to its owner."


def segments(*texts):
    return [{"start": i, "end": i + 1, "text": text, "speaker": "Speaker 1"}
            for i, text in enumerate(texts)]


def test_actual_native_railway_name_case_forms_are_not_distinct():
    corpus = json.loads((Path(__file__).parent / "fixtures/translation_quality_validation_v2.json").read_text(encoding="utf-8"))
    case = next(c for c in corpus["cases"] if c["id"] == "v2-long-el-en-model-railway")
    source = case["segments"]
    before = deepcopy(source)
    target = [{**source[0], "text": OBSERVED_TEXT}]
    assert ai._translation_result(source, target, "el", "en") == target
    assert source == before


@pytest.mark.parametrize("nominative,accusative,english", [
    ("Χρήστος", "Χρήστο", "Christos"),
    ("Νίκος", "Νίκο", "Nikos"),
    ("Γιώργος", "Γιώργο", "Giorgos"),
])
@pytest.mark.parametrize("separate", [False, True])
def test_complete_name_for_both_cases(nominative, accusative, english, separate):
    before = [f"Ο {nominative} μίλησε.", f"Η Μαρία μίλησε στον {accusative}."]
    after = [f"{english} spoke.", f"Maria spoke to {english}."]
    source = segments(*before) if separate else segments(" ".join(before))
    result = segments(*after) if separate else segments(" ".join(after))
    assert ai._translation_result(source, result, "el", "en") == result


@pytest.mark.parametrize("extra", [
    "Ο Χρήστο είναι άλλος άνθρωπος.",  # distinct nominative mention
    "Χρήστο, άκουσέ με.",              # unmarked mention is not admitted
    "Στη λίστα υπήρχε Χρήστο.",
    "Ο Χρίστος μίλησε επίσης.",       # transliteration collision
    "Του Χρήστο ανήκει το βιβλίο.",   # unsupported article/case combination
])
def test_ambiguous_spelling_keeps_existing_guard(extra):
    source = segments("Ο Χρήστος μίλησε. Η Μαρία μίλησε στον Χρήστο. " + extra)
    result = segments("Christos spoke. Maria spoke to Christos. There was another mention.")
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names"):
        ai._translation_result(source, result, "el", "en")


def test_no_full_name_in_output_does_not_exempt_oblique_spelling():
    source = segments("Ο Χρήστος μίλησε. Η Μαρία μίλησε στον Χρήστο.")
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names"):
        ai._translation_result(source, segments("Christo spoke. Maria spoke to Christo."), "el", "en")


def test_real_distinct_pair_still_rejected_with_case_forms_present():
    source = segments("Ο Χρήστος μίλησε στην Ελένη, όχι στην Έλενα. Η Μαρία μίλησε στον Χρήστο.")
    with pytest.raises(ai.EnhancementError, match="collapsed distinct Greek personal names"):
        ai._translation_result(source, segments("Christos spoke to Elena, not Elena. Maria spoke to Christos."), "el", "en")
