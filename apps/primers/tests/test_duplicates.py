"""Tests for the duplicate-sequence warning on the primer form (SCRUM-143)."""

from django.test import TestCase
from django.urls import reverse

from apps.primers.forms import PrimerForm
from apps.primers.models import Primer


class PrimerDuplicateWarningTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.existing = Primer.objects.create(primer_id="P-017", sequence="ATGCTAGCTTGACCGTAC")

    def make_form(self, instance=None, **changes):
        """A bound PrimerForm with a new primer's data, changed by `changes`."""
        data = {"primer_id": "P-018", "sequence": "ATGCTAGCTTGACCGTAC", **changes}
        return PrimerForm(data, instance=instance)

    def test_same_sequence_shows_a_warning_with_a_link(self):
        # Typed differently (lower case, spaces, 5'/3' marks), but the cleaned letters match.
        form = self.make_form(sequence="5'-atgcta gcttgaccgtac-3'")
        form.is_valid()
        self.assertEqual(
            form.duplicate_warnings,
            [
                {
                    "message": "Primer P-017 has the same sequence.",
                    "label": "P-017",
                    "url": reverse("primers:detail", args=[self.existing.pk]),
                }
            ],
        )

    def test_cannot_save_without_save_anyway(self):
        form = self.make_form()
        self.assertFalse(form.is_valid())
        self.assertIn("confirm_duplicate", form.errors)
        self.assertEqual(Primer.objects.count(), 1)

    def test_can_save_with_save_anyway(self):
        form = self.make_form(confirm_duplicate="on")
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertTrue(Primer.objects.filter(primer_id="P-018").exists())

    def test_unique_sequence_has_no_warning(self):
        form = self.make_form(sequence="GGGCCCAAATTT")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.duplicate_warnings, [])

    def test_own_record_does_not_count_when_editing(self):
        form = self.make_form(instance=self.existing, primer_id="P-017")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.duplicate_warnings, [])

    def test_unbound_form_has_no_warning(self):
        self.assertEqual(PrimerForm().duplicate_warnings, [])
