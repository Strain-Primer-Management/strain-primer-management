"""Tests for the suggestion lists on the primer form (SCRUM-145)."""

from django.test import TestCase

from apps.primers.forms import PURPOSE_SUGGESTIONS, PrimerForm
from apps.primers.models import Primer


class PrimerFormSuggestionsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        Primer.objects.create(
            primer_id="P-001", sequence="ATGC", purpose="PCR", freezer_location="Oligo Box 1"
        )
        Primer.objects.create(
            primer_id="P-002", sequence="GGCC", purpose="Gibson", freezer_location="Oligo Box 1"
        )

    def test_purpose_starts_with_the_fixed_list_then_the_used_values(self):
        self.assertEqual(PrimerForm().suggestions["purpose"], [*PURPOSE_SUGGESTIONS, "Gibson"])

    def test_freezer_location_lists_the_used_values(self):
        self.assertEqual(PrimerForm().suggestions["freezer_location"], ["Oligo Box 1"])

    def test_inputs_point_to_their_datalists(self):
        html = str(PrimerForm()["freezer_location"])
        self.assertIn('list="primer-location-options"', html)

    def test_one_query_per_field(self):
        with self.assertNumQueries(2):
            PrimerForm()

    def test_a_value_outside_the_list_still_saves(self):
        form = PrimerForm({"primer_id": "P-500", "sequence": "TTAA", "purpose": "Something new"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().purpose, "Something new")
