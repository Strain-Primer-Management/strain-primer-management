"""Tests for the SnapGene link, the hessenbox_path rule and the file check (SCRUM-141)."""

import tempfile
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.core.tests.helpers import make_user, stub_templates
from apps.plasmids.forms import PlasmidForm
from apps.plasmids.models import Plasmid
from apps.plasmids.snapgene import check_relative_path, file_found, snapgene_url

# A tiny stand-in for the detail template: it prints the SnapGene context.
STUBS = {
    "plasmids/plasmid_detail.html": "URL {{ snapgene_url }} FOUND {{ snapgene_file_found }}",
}


class CheckRelativePathTest(SimpleTestCase):
    def test_safe_paths_are_accepted(self):
        for path in ["pEX-12.dna", "Plasmids/pEX-12.dna", "Plasmids/Old/pEX-12.GB", "a/b.fa"]:
            with self.subTest(path=path):
                check_relative_path(path)  # no error

    def test_unsafe_or_wrong_paths_are_rejected(self):
        for path in [
            "../pEX-12.dna",
            "Plasmids/../../pEX-12.dna",
            "/etc/pEX-12.dna",
            "C:/Users/pEX-12.dna",
            "C:\\Users\\pEX-12.dna",
            "Plasmids\\pEX-12.dna",
            "Plasmids/notes.txt",
            "Plasmids/pEX-12",
        ]:
            with self.subTest(path=path), self.assertRaises(ValidationError):
                check_relative_path(path)


class SnapgeneUrlTest(SimpleTestCase):
    def test_link_for_a_valid_path(self):
        plasmid = Plasmid(plasmid_name="pEX-12", hessenbox_path="Plasmids/pEX 12.dna")
        self.assertEqual(snapgene_url(plasmid), "snapgene-open:Plasmids/pEX%2012.dna")

    def test_no_path_gives_none(self):
        self.assertIsNone(snapgene_url(Plasmid(plasmid_name="pEX-12")))

    def test_an_unsafe_stored_path_gives_none(self):
        plasmid = Plasmid(plasmid_name="pEX-12", hessenbox_path="../secret.dna")
        self.assertIsNone(snapgene_url(plasmid))


class FileFoundTest(SimpleTestCase):
    def setUp(self):
        # A throw-away folder plays the role of PLASMID_FILES_ROOT; nothing real is read.
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.root = base / "plasmid-files"
        (self.root / "Plasmids").mkdir(parents=True)
        (self.root / "Plasmids" / "pEX-12.dna").write_text("fake")
        (base / "outside.dna").write_text("fake")
        (self.root / "Plasmids" / "escape.dna").symlink_to(base / "outside.dna")

    def test_existing_file_is_found(self):
        with override_settings(PLASMID_FILES_ROOT=self.root):
            self.assertTrue(file_found("Plasmids/pEX-12.dna"))

    def test_missing_file_is_not_found(self):
        with override_settings(PLASMID_FILES_ROOT=self.root):
            self.assertFalse(file_found("Plasmids/missing.dna"))

    def test_symbolic_link_out_of_the_folder_is_not_found(self):
        with override_settings(PLASMID_FILES_ROOT=self.root):
            self.assertFalse(file_found("Plasmids/escape.dna"))


class PlasmidFormPathTest(TestCase):
    def make_form(self, path):
        return PlasmidForm({"plasmid_name": "pEX-500", "hessenbox_path": path})

    def test_valid_path_saves(self):
        form = self.make_form("Plasmids/pEX-500.dna")
        self.assertTrue(form.is_valid(), form.errors)

    def test_windows_backslashes_become_slashes(self):
        form = self.make_form("Plasmids\\pEX-500.dna")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["hessenbox_path"], "Plasmids/pEX-500.dna")

    def test_empty_path_is_fine(self):
        self.assertTrue(self.make_form("").is_valid())

    def test_unsafe_paths_are_errors_on_the_field(self):
        for path in ["../pEX-500.dna", "C:\\Users\\pEX-500.dna", "/pEX-500.dna", "pEX-500.txt"]:
            with self.subTest(path=path):
                form = self.make_form(path)
                self.assertFalse(form.is_valid())
                self.assertIn("hessenbox_path", form.errors)


@stub_templates(STUBS)
class PlasmidDetailSnapgeneTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("setup_roles", verbosity=0)
        cls.student = make_user("Student")
        cls.with_file = Plasmid.objects.create(
            plasmid_name="pEX-600", hessenbox_path="Plasmids/pEX-600.dna"
        )
        cls.without_file = Plasmid.objects.create(plasmid_name="pEX-601")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.client.force_login(self.student)

    def get_detail(self, plasmid):
        with override_settings(PLASMID_FILES_ROOT=self.root):
            return self.client.get(reverse("plasmids:detail", args=[plasmid.pk]))

    def test_link_and_file_found(self):
        (self.root / "Plasmids").mkdir()
        (self.root / "Plasmids" / "pEX-600.dna").write_text("fake")
        response = self.get_detail(self.with_file)
        self.assertContains(response, "URL snapgene-open:Plasmids/pEX-600.dna FOUND True")

    def test_link_but_file_missing(self):
        response = self.get_detail(self.with_file)
        self.assertContains(response, "URL snapgene-open:Plasmids/pEX-600.dna FOUND False")

    def test_no_file_set_gives_none(self):
        response = self.get_detail(self.without_file)
        self.assertIsNone(response.context["snapgene_url"])
        self.assertIsNone(response.context["snapgene_file_found"])

    def test_user_without_permission_gets_403(self):
        nobody = make_user("Student", "nobody")
        nobody.groups.clear()
        self.client.force_login(nobody)
        self.assertEqual(self.get_detail(self.with_file).status_code, 403)
