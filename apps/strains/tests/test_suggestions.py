"""Tests for the suggestion lists on the strain form (SCRUM-145)."""

from django.test import TestCase

from apps.strains.forms import BIOSAFETY_SUGGESTIONS, StrainForm
from apps.strains.models import Strain


class StrainFormSuggestionsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        for number, host in enumerate(["Yeast", "E. coli K-12", "E. coli K-12"]):
            Strain.objects.create(
                strain_id=f"Example-{number:03d}",
                host_organism=host,
                culturing_medium="LB",
                freezer_location="Freezer 2",
                biosafety_level="BSL-1" if number else "Lab level X",
            )

    def test_suggestions_for_each_field(self):
        suggestions = StrainForm().suggestions
        self.assertEqual(suggestions["host_organism"], ["E. coli K-12", "Yeast"])
        self.assertEqual(suggestions["culturing_medium"], ["LB"])
        self.assertEqual(suggestions["freezer_location"], ["Freezer 2"])
        self.assertEqual(suggestions["biosafety_level"], [*BIOSAFETY_SUGGESTIONS, "Lab level X"])

    def test_empty_database_gives_only_the_starter_list(self):
        Strain.objects.all().delete()
        suggestions = StrainForm().suggestions
        self.assertEqual(suggestions["host_organism"], [])
        self.assertEqual(suggestions["biosafety_level"], BIOSAFETY_SUGGESTIONS)

    def test_inputs_point_to_their_datalists(self):
        html = str(StrainForm()["host_organism"])
        self.assertIn('list="strain-host-options"', html)

    def test_one_query_per_field(self):
        with self.assertNumQueries(4):
            StrainForm()

    def test_a_value_outside_the_list_still_saves(self):
        form = StrainForm({"strain_id": "Example-500", "host_organism": "A brand-new host"})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().host_organism, "A brand-new host")
