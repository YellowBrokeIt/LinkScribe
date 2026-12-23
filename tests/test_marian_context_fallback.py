import unittest
from unittest.mock import patch

import marian_translation as marian


class ContextFallbackTests(unittest.TestCase):
    def test_native_omission_replays_sentencewise_baseline(self):
        first = "Το κόκκινο κουτί θα έμενε δίπλα στο παράθυρο και το μπλε βιβλίο θα επέστρεφε στην ιδιοκτήτριά του την Παρασκευή."
        second = "Η Άννα θα ενημέρωνε τον κατάλογο μόνο μετά τον τελικό έλεγχο."
        omitted = "The red box would stay by the window and the blue book would return to its owner on Friday."
        restored = "Anna would only update the list after the final check."
        with patch.object(marian, "_translate_batch", side_effect=[[omitted], [omitted, restored]]) as infer:
            result = marian._translate_context_batch(None, None, None, [first + " " + second], "el")
        self.assertEqual(result, [omitted + " " + restored])
        self.assertEqual(infer.call_count, 2)
        self.assertEqual(infer.call_args_list[1].args[-1], [first, second])

    def test_two_complete_sentences_keep_context(self):
        original = "Η Άννα μίλησε. Έφυγε μετά."
        output = "Anna spoke. She left afterwards."
        with patch.object(marian, "_translate_batch", return_value=[output]) as infer:
            self.assertEqual(marian._translate_context_batch(None, None, None, [original], "el"), [output])
        self.assertEqual(infer.call_count, 1)

    def test_merged_sentence_retries_conservatively(self):
        original = "Η Άννα μίλησε. Έφυγε μετά."
        self.assertEqual(marian._context_fallback_parts(original, "Anna spoke; she left afterwards.", "el"),
                         ("Η Άννα μίλησε.", " ", "Έφυγε μετά."))

    def test_unpaired_layout_and_other_direction_untouched(self):
        for original, source in [("Η Άννα μίλησε.", "el"), ("Η Άννα μίλησε.\nΈφυγε μετά.", "el"),
                                 ("Η Άννα μίλησε. Έφυγε μετά", "el"), ("Anna spoke. She left.", "en")]:
            with self.subTest(original=original):
                self.assertIsNone(marian._context_fallback_parts(original, "One sentence.", source))

    def test_abbreviation_not_second_target_sentence(self):
        self.assertIsNotNone(marian._context_fallback_parts("Η Άννα μίλησε. Έφυγε μετά.", "Dr. Anna spoke.", "el"))

    def test_failed_retry_propagates(self):
        with patch.object(marian, "_translate_batch", side_effect=[["Anna spoke."], RuntimeError("failed")]):
            with self.assertRaises(RuntimeError):
                marian._translate_context_batch(None, None, None, ["Η Άννα μίλησε. Έφυγε μετά."], "el")
