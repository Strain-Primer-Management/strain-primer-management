"""Tests for the suggestion list on the plasmid form (SCRUM-145)."""

from django.test import TestCase

from apps.plasmids.forms import PlasmidForm
from apps.plasmids.models import Plasmid


class PlasmidFormSuggestionsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        Plasmid.objects.create(plasmid_name="pEX-001", resistance_markers="Kanamycin")
        Plasmid.objects.create(plasmid_name="pEX-002", resistance_markers="Ampicillin")
        Plasmid.objects.create(plasmid_name="pEX-003", resistance_markers="Ampicillin")

    def test_resistance_markers_most_used_first(self):
        self.assertEqual(
            PlasmidForm().suggestions["resistance_markers"], ["Ampicillin", "Kanamycin"]
        )

    def test_empty_database_gives_an_empty_list(self):
        Plasmid.objects.all().delete()
        self.assertEqual(PlasmidForm().suggestions["resistance_markers"], [])

    def test_input_points_to_its_datalist(self):
        html = str(PlasmidForm()["resistance_markers"])
        self.assertIn('list="plasmid-markers-options"', html)

    def test_one_query(self):
        with self.assertNumQueries(1):
            PlasmidForm()

    def test_a_value_outside_the_list_still_saves(self):
        form = PlasmidForm({"plasmid_name": "pEX-500", "resistance_markers": "Something new"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().resistance_markers, "Something new")
