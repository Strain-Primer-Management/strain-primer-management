"""Unit tests for the shared DNA sequence helpers in apps/core/sequence.py."""

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.core.sequence import clean_sequence, format_blocks, gc_content, reverse_complement


class CleanSequenceTest(SimpleTestCase):
    def test_uppercases_and_strips_whitespace_digits_and_end_markers(self):
        # "5'-" and "-3'" removed, digits "1" and "10" removed, spaces/newlines removed, uppercased
        self.assertEqual(clean_sequence("5'- 1 atg ctA\n 10 gc-3'"), "ATGCTAGC")

    def test_strips_unicode_prime_markers(self):
        # Unicode prime (′) and curly apostrophe (’) markers are stripped too
        self.assertEqual(clean_sequence("5′-atgc-3’"), "ATGC")

    def test_empty_and_none_return_empty_string(self):
        self.assertEqual(clean_sequence(""), "")
        self.assertEqual(clean_sequence("   \n\t  "), "")
        self.assertEqual(clean_sequence(None), "")

    def test_invalid_letters_raise_validation_error(self):
        with self.assertRaises(ValidationError) as ctx:
            clean_sequence("ATGXZ")
        self.assertIn("X, Z", ctx.exception.messages[0])


class ReverseComplementTest(SimpleTestCase):
    def test_hand_checked_reverse_complement(self):
        # Input:      5'-ATGCTAGC-3'
        # Complement:    TACGATCG
        # Reversed:      GCTAGCAT
        self.assertEqual(reverse_complement("ATGCTAGC"), "GCTAGCAT")

    def test_asymmetric_sequence(self):
        # Input:      AAACCCGGT
        # Complement: TTTGGGCCA
        # Reversed:   ACCGGGTTT
        self.assertEqual(reverse_complement("AAACCCGGT"), "ACCGGGTTT")

    def test_cleans_before_reverse_complement(self):
        # Cleaned: "AAGT" -> complement "TTCA" -> reversed "ACTT"
        self.assertEqual(reverse_complement("5'-aa gt-3'"), "ACTT")

    def test_empty_returns_empty_string(self):
        self.assertEqual(reverse_complement(""), "")

    def test_invalid_letter_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            reverse_complement("ATGCN")


class GcContentTest(SimpleTestCase):
    def test_hand_checked_fifty_percent(self):
        # "ATGC": 2 G/C out of 4 bases = (2 / 4) * 100 = 50.0%
        self.assertEqual(gc_content("ATGC"), 50.0)

    def test_hand_checked_rounding_to_one_decimal(self):
        # "ATGCGAT": G, C, G = 3 G/C out of 7 bases = 300 / 7 = 42.8571...% -> 42.9%
        self.assertEqual(gc_content("ATGCGAT"), 42.9)

    def test_all_at_is_zero_and_all_gc_is_hundred(self):
        # 0 / 4 * 100 = 0.0%; 4 / 4 * 100 = 100.0%
        self.assertEqual(gc_content("AATT"), 0.0)
        self.assertEqual(gc_content("GGCC"), 100.0)

    def test_empty_returns_zero(self):
        self.assertEqual(gc_content(""), 0.0)

    def test_invalid_letter_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            gc_content("ATGB")


class FormatBlocksTest(SimpleTestCase):
    def test_default_block_size_of_ten(self):
        # 18 bases -> 10 + 8: "ATGCTAGCTT GACCGTAC"
        self.assertEqual(format_blocks("ATGCTAGCTTGACCGTAC"), "ATGCTAGCTT GACCGTAC")

    def test_custom_block_size(self):
        # 10 bases in blocks of 4 -> 4 + 4 + 2: "ACGT ACGT AC"
        self.assertEqual(format_blocks("ACGTACGTAC", size=4), "ACGT ACGT AC")

    def test_shorter_than_block_size_has_no_spaces(self):
        self.assertEqual(format_blocks("ACGT", size=10), "ACGT")

    def test_empty_returns_empty_string(self):
        self.assertEqual(format_blocks(""), "")

    def test_non_positive_size_raises_value_error(self):
        with self.assertRaises(ValueError):
            format_blocks("ACGT", size=0)
        with self.assertRaises(ValueError):
            format_blocks("ACGT", size=-5)
