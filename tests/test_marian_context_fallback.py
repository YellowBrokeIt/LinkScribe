import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import marian_translation as marian


class CoverageRetryTests(unittest.TestCase):
    source = "Η Άννα μίλησε. Έφυγε μετά."
    first = "Anna spoke."
    second = "She left afterwards."

    def test_contextual_retry_preserves_two_sentences(self):
        with patch.object(marian, "_translate_batch", side_effect=[[self.first], [self.first + " " + self.second]]) as infer:
            self.assertEqual(marian._translate_context_batch(None, None, None, [self.source], "el"),
                             [self.first + " " + self.second])
        self.assertEqual(infer.call_count, 2)
        self.assertEqual(infer.call_args_list[1].args[-1], [self.source])
        self.assertEqual(infer.call_args_list[1].kwargs, {"coverage_penalty": 0.2})

    def test_native_omission_replays_sentencewise_baseline(self):
        first = "Το κόκκινο κουτί θα έμενε δίπλα στο παράθυρο και το μπλε βιβλίο θα επέστρεφε στην ιδιοκτήτριά του την Παρασκευή."
        second = "Η Άννα θα ενημέρωνε τον κατάλογο μόνο μετά τον τελικό έλεγχο."
        omitted = "The red box would stay by the window and the blue book would return to its owner on Friday."
        restored = "Anna would only update the list after the final check."
        with patch.object(marian, "_translate_batch", side_effect=[[omitted], [omitted], [omitted, restored]]) as infer:
            result = marian._translate_context_batch(None, None, None, [first + " " + second], "el")
        self.assertEqual(result, [omitted + " " + restored])
        self.assertEqual(infer.call_count, 3)
        self.assertEqual(infer.call_args_list[2].args[-1], [first, second])
        self.assertEqual(infer.call_args_list[2].kwargs, {})

    def test_two_complete_sentences_keep_context(self):
        with patch.object(marian, "_translate_batch", return_value=[self.first + " " + self.second]) as infer:
            self.assertEqual(marian._translate_context_batch(None, None, None, [self.source], "el"), [self.first + " " + self.second])
        self.assertEqual(infer.call_count, 1)

    def test_merged_sentence_retries_conservatively(self):
        self.assertEqual(marian._context_fallback_parts(self.source, "Anna spoke; she left afterwards.", "el"),
                         ("Η Άννα μίλησε.", " ", "Έφυγε μετά."))

    def test_unpaired_layout_and_other_direction_untouched(self):
        for original, source in [("Η Άννα μίλησε.", "el"), ("Η Άννα μίλησε.\nΈφυγε μετά.", "el"),
                                 ("Η Άννα μίλησε. Έφυγε μετά", "el"), ("Anna spoke. She left.", "en")]:
            with self.subTest(original=original):
                self.assertIsNone(marian._context_fallback_parts(original, "One sentence.", source))

    def test_abbreviation_not_second_target_sentence(self):
        self.assertIsNotNone(marian._context_fallback_parts(self.source, "Dr. Anna spoke.", "el"))

    def test_failed_retry_propagates(self):
        with patch.object(marian, "_translate_batch", side_effect=[[self.first], RuntimeError("failed")]):
            with self.assertRaises(RuntimeError):
                marian._translate_context_batch(None, None, None, [self.source], "el")

    def test_only_failed_items_are_retried(self):
        with patch.object(marian, "_translate_batch", side_effect=[["Unpaired.", self.first], [self.first + " " + self.second]]) as infer:
            self.assertEqual(marian._translate_context_batch(None, None, None, ["Μίλησε.", self.source], "el"),
                             ["Unpaired.", self.first + " " + self.second])
        self.assertEqual(infer.call_args_list[1].args[-1], [self.source])

    def test_native_options_bounded_and_opt_in(self):
        engine = Mock()
        engine.translate_batch.return_value = [SimpleNamespace(hypotheses=[["Okay", "</s>"]])]
        sp = Mock()
        sp.encode.return_value = ["input"]
        sp.decode.return_value = "Okay"
        self.assertEqual(marian._translate_batch(engine, sp, sp, ["input"]), ["Okay"])
        self.assertNotIn("coverage_penalty", engine.translate_batch.call_args.kwargs)
        self.assertEqual(marian._translate_batch(engine, sp, sp, ["input"], coverage_penalty=0.2), ["Okay"])
        kwargs = engine.translate_batch.call_args.kwargs
        self.assertEqual(kwargs["coverage_penalty"], 0.2)
        self.assertEqual(kwargs["max_input_length"], 0)
        self.assertEqual(kwargs["beam_size"], 4)
        self.assertTrue(kwargs["return_end_token"])
        self.assertEqual(kwargs["max_decoding_length"], marian.MAX_TARGET_TOKENS)

    def test_invalid_native_result_rejected(self):
        engine = Mock()
        engine.translate_batch.return_value = [SimpleNamespace(hypotheses=[["partial"]])]
        sp = Mock()
        sp.encode.return_value = ["input"]
        with self.assertRaises(marian.TranslationError):
            marian._translate_batch(engine, sp, sp, ["input"], coverage_penalty=0.2)
