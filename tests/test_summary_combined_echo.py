import unittest
from enhancements import _summary_instruction_placeholder


class CombinedSummaryEchoTests(unittest.TestCase):
    def test_actual_combined_native_response_fields(self):
        for value in (
            'A concise factual summary of the transcript in English, at most 8 key points',
            'A list of at most 8 concise key points, each a distinct complete proposition',
            'Each key point must be a concrete fact from the transcript',
            'A short chapter title directly from the transcript',
        ):
            with self.subTest(value=value):
                self.assertTrue(_summary_instruction_placeholder(value))

    def test_existing_and_normalized_echoes(self):
        for value in (
            'A concise factual summary of the transcript content in Greek, at most 8 key points.',
            '  A SHORT CHAPTER TITLE directly from the transcript.  ',
            'A list of at most 3 concise key points, each a distinct complete proposition.',
        ):
            with self.subTest(value=value):
                self.assertTrue(_summary_instruction_placeholder(value))

    def test_legitimate_source_facts(self):
        for value in (
            'The editor asked for a short chapter title directly from the transcript.',
            'Each key point must be checked with its speaker before publication.',
            'The committee agreed to publish a concise factual summary of the transcript in English.',
            'Jack would become Eva’s happy husband.',
            'Η επιτροπή ενέκρινε τη δημοσίευση της συνέντευξης.',
        ):
            with self.subTest(value=value):
                self.assertFalse(_summary_instruction_placeholder(value))


if __name__ == '__main__':
    unittest.main()
