"""Tests for the strain lineage: ancestors(), descendants() and the detail page (SCRUM-144)."""

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.core.tests.helpers import make_user, stub_templates
from apps.strains.models import MAX_LINEAGE_DEPTH, Strain

# A tiny stand-in for the detail template: it prints the lineage the real page will receive.
STUBS = {
    "strains/strain_detail.html": (
        "{% for a in ancestors %} UP {{ a.strain }}:{{ a.depth }}{% endfor %}"
        "{% for d in descendants %} DOWN {{ d.strain }}:{{ d.depth }}{% endfor %}"
    ),
}


def make_strain(strain_id, parent=None):
    """Create a strain with only an ID and (optionally) a parent."""
    return Strain.objects.create(strain_id=strain_id, parent_strain=parent)


def as_pairs(lineage):
    """[{"strain", "depth"}, ...] -> [("Example-001", 1), ...], easy to compare."""
    return [(row["strain"].strain_id, row["depth"]) for row in lineage]


class StrainLineageTest(TestCase):
    def test_chain_of_three(self):
        # Example-001 -> Example-002 -> Example-003 (each made from the one before).
        first = make_strain("Example-001")
        second = make_strain("Example-002", first)
        third = make_strain("Example-003", second)
        self.assertEqual(as_pairs(third.ancestors()), [("Example-002", 1), ("Example-001", 2)])
        self.assertEqual(as_pairs(first.descendants()), [("Example-002", 1), ("Example-003", 2)])
        self.assertEqual(as_pairs(second.ancestors()), [("Example-001", 1)])
        self.assertEqual(as_pairs(second.descendants()), [("Example-003", 1)])

    def test_branching_children_come_in_tree_order(self):
        # Example-010 has two children; the first child has a child of its own.
        root = make_strain("Example-010")
        child_a = make_strain("Example-011", root)
        make_strain("Example-012", root)
        make_strain("Example-013", child_a)
        self.assertEqual(
            as_pairs(root.descendants()),
            [("Example-011", 1), ("Example-013", 2), ("Example-012", 1)],
        )

    def test_no_parent_and_no_children(self):
        alone = make_strain("Example-020")
        self.assertEqual(alone.ancestors(), [])
        self.assertEqual(alone.descendants(), [])

    def test_a_loop_in_bad_data_does_not_hang(self):
        # The form forbids loops, so the bad data is written straight into the database.
        first = make_strain("Example-030")
        second = make_strain("Example-031", first)
        Strain.objects.filter(pk=first.pk).update(parent_strain=second)
        first.refresh_from_db()
        self.assertEqual(as_pairs(first.ancestors()), [("Example-031", 1)])
        self.assertEqual(as_pairs(first.descendants()), [("Example-031", 1)])

    def test_a_strain_that_is_its_own_parent_does_not_hang(self):
        strain = make_strain("Example-040")
        Strain.objects.filter(pk=strain.pk).update(parent_strain=strain)
        strain.refresh_from_db()
        self.assertEqual(strain.ancestors(), [])
        self.assertEqual(strain.descendants(), [])

    def test_lineage_stops_after_the_depth_limit(self):
        chain = [make_strain("Example-100")]
        for number in range(1, MAX_LINEAGE_DEPTH + 3):
            chain.append(make_strain(f"Example-{100 + number}", chain[-1]))
        self.assertEqual(len(chain[-1].ancestors()), MAX_LINEAGE_DEPTH)
        self.assertEqual(len(chain[0].descendants()), MAX_LINEAGE_DEPTH)

    def test_query_count_stays_small(self):
        # Ten children and one grandchild: descendants needs one query per generation
        # (children, grandchildren, and one that finds nothing more), not one per strain.
        root = make_strain("Example-200")
        children = [make_strain(f"Example-2{number:02d}", root) for number in range(1, 11)]
        grandchild = make_strain("Example-299", children[0])
        with self.assertNumQueries(3):
            self.assertEqual(len(root.descendants()), 11)
        # Ancestors: the parent comes with select_related, the grandparent needs one query.
        grandchild = Strain.objects.select_related("parent_strain").get(pk=grandchild.pk)
        with self.assertNumQueries(1):
            self.assertEqual(
                as_pairs(grandchild.ancestors()), [("Example-201", 1), ("Example-200", 2)]
            )


@stub_templates(STUBS)
class StrainLineageViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", verbosity=0)
        cls.student = make_user("Student")
        cls.grandparent = make_strain("Example-300")
        cls.parent = make_strain("Example-301", cls.grandparent)
        cls.strain = make_strain("Example-302", cls.parent)
        make_strain("Example-303", cls.strain)

    def test_detail_page_shows_ancestors_and_descendants(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("strains:detail", args=[self.strain.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "UP Example-301:1 UP Example-300:2 DOWN Example-303:1")

    def test_detail_page_without_lineage_has_empty_lists(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("strains:detail", args=[self.grandparent.pk]))
        self.assertEqual(response.context["ancestors"], [])
        self.assertEqual(
            as_pairs(response.context["descendants"]),
            [("Example-301", 1), ("Example-302", 2), ("Example-303", 3)],
        )
