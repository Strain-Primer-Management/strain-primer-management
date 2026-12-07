"""Tests for the near-duplicate name warning on the plasmid form (SCRUM-143)."""

from django.test import TestCase
from django.urls import reverse

from apps.plasmids.forms import PlasmidForm
from apps.plasmids.models import Plasmid


class PlasmidDuplicateWarningTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.existing = Plasmid.objects.create(plasmid_name="pUC19")

    def make_form(self, instance=None, **changes):
        """A bound PlasmidForm with a new plasmid's data, changed by `changes`."""
        return PlasmidForm({"plasmid_name": "puc 19", **changes}, instance=instance)

    def test_same_name_ignoring_spaces_and_case_shows_a_warning_with_a_link(self):
        form = self.make_form()
        form.is_valid()
        self.assertEqual(
            form.duplicate_warnings,
            [
                {
                    "message": "Plasmid pUC19 has almost the same name.",
                    "label": "pUC19",
                    "url": reverse("plasmids:detail", args=[self.existing.pk]),
                }
            ],
        )

    def test_cannot_save_without_save_anyway(self):
        form = self.make_form()
        self.assertFalse(form.is_valid())
        self.assertIn("confirm_duplicate", form.errors)
        self.assertEqual(Plasmid.objects.count(), 1)

    def test_can_save_with_save_anyway(self):
        form = self.make_form(confirm_duplicate="on")
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertTrue(Plasmid.objects.filter(plasmid_name="puc 19").exists())

    def test_unique_name_has_no_warning(self):
        form = self.make_form(plasmid_name="pEX-12")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.duplicate_warnings, [])

    def test_exact_name_in_other_case_is_an_error_not_a_warning(self):
        # Already blocked by the model's unique rule, so no extra warning is added.
        form = self.make_form(plasmid_name="PUC19", confirm_duplicate="on")
        self.assertFalse(form.is_valid())
        self.assertEqual(form.duplicate_warnings, [])

    def test_own_record_does_not_count_when_editing(self):
        form = self.make_form(instance=self.existing, plasmid_name="pUC 19")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.duplicate_warnings, [])

    def test_unbound_form_has_no_warning(self):
        self.assertEqual(PlasmidForm().duplicate_warnings, [])
