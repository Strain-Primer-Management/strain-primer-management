"""Tests for used_values(), the shared suggestion-list helper (SCRUM-145)."""

from django.test import TestCase

from apps.core.suggestions import SUGGESTION_LIMIT, used_values
from apps.strains.models import Strain


def make_strains(host, count):
    """Create `count` strains with this host organism (IDs are made unique)."""
    start = Strain.objects.count()
    for number in range(count):
        Strain.objects.create(strain_id=f"Example-{start + number:03d}", host_organism=host)


class UsedValuesTest(TestCase):
    def test_empty_database_gives_an_empty_list(self):
        self.assertEqual(used_values(Strain, "host_organism"), [])

    def test_most_used_first_then_alphabetical(self):
        make_strains("Yeast", 1)
        make_strains("E. coli K-12", 3)
        make_strains("B. subtilis", 1)
        self.assertEqual(
            used_values(Strain, "host_organism"), ["E. coli K-12", "B. subtilis", "Yeast"]
        )

    def test_empty_values_are_left_out(self):
        make_strains("", 2)
        make_strains("Yeast", 1)
        self.assertEqual(used_values(Strain, "host_organism"), ["Yeast"])

    def test_at_most_the_limit(self):
        for number in range(SUGGESTION_LIMIT + 5):
            make_strains(f"Host {number:03d}", 1)
        self.assertEqual(len(used_values(Strain, "host_organism")), SUGGESTION_LIMIT)

    def test_starters_come_first_and_are_not_repeated(self):
        make_strains("BSL-2", 2)
        make_strains("Lab-special", 1)
        self.assertEqual(
            used_values(Strain, "host_organism", ["BSL-1", "BSL-2"]),
            ["BSL-1", "BSL-2", "Lab-special"],
        )

    def test_one_query(self):
        make_strains("Yeast", 2)
        with self.assertNumQueries(1):
            used_values(Strain, "host_organism")
