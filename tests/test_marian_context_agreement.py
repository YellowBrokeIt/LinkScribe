import unittest
from marian_context_agreement import reconcile_subject


class SubjectAgreementTests(unittest.TestCase):
    def test_exact_agreement_preserves_context_and_boundary(self):
        first = "I didn't say Anna sold all the books."
        second = "I said he didn't sell any yesterday."
        paired = "I didn't say Anna sold all the books, I said she didn't sell any yesterday."
        self.assertEqual(reconcile_subject(first, second, paired, paired),
                         (first, "I said she didn't sell any yesterday."))

    def test_omission_is_not_accepted(self):
        self.assertEqual(reconcile_subject('She went home.', 'I said he would wait.',
                                          'She went home.', 'She went home.'),
                         ('She went home.', 'I said he would wait.'))

    def test_disagreeing_decodes_are_not_accepted(self):
        self.assertEqual(reconcile_subject('She went home.', 'I said he would wait.',
                                          'She went home, I said she would wait.',
                                          'She went home; I said she would wait.'),
                         ('She went home.', 'I said he would wait.'))

    def test_other_word_change_is_not_accepted(self):
        paired = 'She went home, I said she would leave.'
        self.assertEqual(reconcile_subject('She went home.', 'I said he would wait.', paired, paired),
                         ('She went home.', 'I said he would wait.'))

    def test_multiple_subjects_are_not_accepted(self):
        paired = 'She went home, I said she knew he would wait.'
        self.assertEqual(reconcile_subject('She went home.', 'I said he knew he would wait.', paired, paired),
                         ('She went home.', 'I said he knew he would wait.'))

    def test_semicolon_can_join_exact_match(self):
        paired = 'He went home; I said he would wait.'
        self.assertEqual(reconcile_subject('He went home.', 'I said she would wait.', paired, paired),
                         ('He went home.', 'I said he would wait.'))

    def test_quotation_is_not_rewritten(self):
        paired = 'She went home, I said "she would wait".'
        self.assertEqual(reconcile_subject('She went home.', 'I said "he would wait".', paired, paired),
                         ('She went home.', 'I said "he would wait".'))

    def test_no_pronoun_no_change(self):
        paired = 'She went home, I said we would wait.'
        self.assertEqual(reconcile_subject('She went home.', 'I said we would wait.', paired, paired),
                         ('She went home.', 'I said we would wait.'))

    def test_changed_case_not_accepted(self):
        paired = 'She went home, I said She would wait.'
        self.assertEqual(reconcile_subject('She went home.', 'I said he would wait.', paired, paired),
                         ('She went home.', 'I said he would wait.'))


if __name__ == '__main__':
    unittest.main()
