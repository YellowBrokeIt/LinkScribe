"""Grouping punctuation must not silently become a decimal separator."""
import pytest

import enhancements as ai


@pytest.mark.parametrize("separator", [" ", "\u00a0", "\u202f", "'", "’"])
@pytest.mark.parametrize("source, target, decimal", [("en", "el", ","), ("el", "en", ".")])
def test_grouping_only_separator_does_not_become_decimal(separator, source, target, decimal):
    original = [{"text": f"12{separator}34"}]
    translated = [{"text": f"12{decimal}34"}]
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai._check_translation_numbers(original, translated, source, target)
    with pytest.raises(ai.EnhancementError, match="numeric value"):
        ai._check_translation_numbers(translated, original, target, source)


@pytest.mark.parametrize("separator", [" ", "\u00a0", "\u202f", "'", "’"])
def test_valid_three_digit_grouping_and_ambiguous_copy_remain_supported(separator):
    ai._check_translation_numbers([{"text": f"12{separator}345"}], [{"text": "12.345"}], "en", "el")
    ai._check_translation_numbers([{"text": f"12{separator}34"}], [{"text": f"12{separator}34"}], "en", "el")


@pytest.mark.parametrize("original, translated", [("84,75", "84,75"), ("84.75", "84,75"), ("1,234.50", "1.234,50")])
def test_existing_decimal_and_locale_handling_remains_supported(original, translated):
    ai._check_translation_numbers([{"text": original}], [{"text": translated}], "en", "el")
