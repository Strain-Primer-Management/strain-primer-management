"""
Plasmid pages: list, detail, create, edit. CONTRACT FOR THE FRONTEND.

Templates (Django's default names; the frontend creates them in templates/plasmids/):
list = plasmid_list.html, detail = plasmid_detail.html, create and edit = plasmid_form.html.
Server messages (e.g. "saved") arrive through the messages framework.

URL name -> context:
- plasmids:list (/plasmids/list/): `page_obj`, `object_list`, `is_paginated`. Newest first,
  25 per page (`?page=2`). Each row has plasmid_name, size_bp, resistance_markers, copy_number
  (use `get_copy_number_display` for the label). Needs plasmids.view_plasmid.
  Search and filters (GET parameters, all optional; see PlasmidFilterForm): `q` (words that
  must all be found in plasmid_name, resistance_markers or description), `resistance` (text
  inside resistance_markers), `copy_number` (`high`, `medium` or `low`), `size_min` and
  `size_max` (bp, both included). Example: /plasmids/list/?resistance=amp&size_max=5000.
  Extra context: `filter_form` (the bound form with its values and errors; a wrong value is a
  field error and only that filter is skipped), `result_count` (matching plasmids on all
  pages) and `active_filters` (one dict per filter in use: `label`, `value`, `remove_url`).
  Sorting: `sort` = plasmid_name, size_bp or resistance_markers, with a leading `-` for
  descending (e.g. `?sort=-size_bp`); anything else keeps newest first.
  Context `sort_links` (per sortable field: `url`, `direction`) and `querystring_without_page`
  (for page links that keep search, filters and sort); see RecordListView in apps/core.
- plasmids:detail (/plasmids/<id>/): `object` (the plasmid, all fields), `primer_links` (one row
  per primer link: `primer`, `orientation`, `binding_position`, `notes`) and `strains` (the
  strains that carry it) and `link_form` (the "add a primer" form, see below; None when the
  user may not change plasmids). The two lists are empty when there is nothing linked.
  SnapGene (decision D26, rules in snapgene.py): `snapgene_url` is the link that opens the file
  in SnapGene on a lab PC, e.g. "snapgene-open:Plasmids/pEX-12.dna", or None when the plasmid
  has no (valid) hessenbox_path. `snapgene_file_found` is True when the server sees the file
  in its copy of the folder, False when it does not, None when there is no link. Needs
  plasmids.view_plasmid.
- plasmids:create (/plasmids/new/) and plasmids:update (/plasmids/<id>/edit/): `form` (fields
  plasmid_name, size_bp, resistance_markers, sequence_file, hessenbox_path, copy_number,
  promoter_type, description) and, on update only, `object`. A valid POST redirects to the
  detail page. Create needs plasmids.add_plasmid, update needs plasmids.change_plasmid.
- plasmids:link_primer (POST /plasmids/<id>/link-primer/): the form fields are `primer` (the
  primer's id), `orientation` (forward / reverse / empty), `binding_position` and `notes`.
  Valid: the link is saved, a message is shown, redirect to the detail page. Invalid (e.g. the
  exact same link exists already): the detail page is shown again with the same context and
  `link_form` holding the errors (form.non_field_errors). Needs plasmids.change_plasmid.
- plasmids:unlink_primer (POST /plasmids/<id>/unlink-primer/<link_id>/): removes that link
  row only; both the plasmid and the primer stay. `link_id` is the `id` of a row of
  `primer_links`. Redirects to the detail page. Needs plasmids.change_plasmid. Both link URLs
  accept POST only (send the CSRF token).
Anonymous visitors go to the login page; a logged-in user without the permission gets a 403.
- plasmids:delete (/plasmids/<id>/delete/): the shared "delete with a choice" page, see
  apps/core/delete.py (context `object`, `linked_exclusive`, `linked_shared`, `form`). The linked
  records of a plasmid are its primers and the strains that carry it. A primer is "exclusive"
  when this plasmid is its only link; a strain is exclusive when this plasmid is the only one
  it carries and it has no parent or child strain. Needs plasmids.delete_plasmid.
(plasmids:index is the old placeholder page and is left unchanged.)
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, TemplateView, UpdateView, View

from apps.core.delete import DeleteWithChoiceView
from apps.core.mixins import (
    AuditedFormMixin,
    PermissionRequiredMixin,
    RecordListView,
    SuccessMessageMixin,
)
from apps.primers.models import Primer
from apps.strains.models import Strain

from .forms import PlasmidFilterForm, PlasmidForm, PlasmidPrimerLinkForm
from .models import Plasmid, PlasmidPrimerLink
from .snapgene import file_found, snapgene_url


class IndexView(TemplateView):
    """PLACEHOLDER so the page and navigation exist from day one.

    Replace with the real list view in the Jira ticket for plasmids. Context contract for the
    frontend: document every variable you pass to the template in the view's docstring.
    """

    template_name = "plasmids/index.html"


class PlasmidListView(RecordListView):
    """Plasmids, newest first, 25 per page, narrowed by the search and filters in the address."""

    model = Plasmid
    permission_required = "plasmids.view_plasmid"
    ordering = ["-created_at", "-id"]
    filter_form_class = PlasmidFilterForm
    sort_fields = ["plasmid_name", "size_bp", "resistance_markers"]


class PlasmidDetailView(PermissionRequiredMixin, DetailView):
    """One plasmid, the primers linked to it and the strains that carry it."""

    model = Plasmid
    permission_required = "plasmids.view_plasmid"

    def get_context_data(self, **kwargs):
        """Add `primer_links`, `strains` (one query each), the SnapGene link and `link_form`."""
        context = super().get_context_data(**kwargs)
        context["primer_links"] = self.object.plasmidprimerlink_set.select_related(
            "primer"
        ).order_by("primer__primer_id", "id")
        context["strains"] = self.object.strains.order_by("strain_id")
        context["snapgene_url"] = snapgene_url(self.object)
        context["snapgene_file_found"] = (
            file_found(self.object.hessenbox_path) if context["snapgene_url"] else None
        )
        # The "add a primer" form is only for people who may change plasmids. When the link
        # view shows the page again after an error, it passes its own form (with the errors).
        if "link_form" not in context:
            may_change = self.request.user.has_perm("plasmids.change_plasmid")
            context["link_form"] = (
                PlasmidPrimerLinkForm(plasmid=self.object) if may_change else None
            )
        return context


class PlasmidFormMixin(AuditedFormMixin, SuccessMessageMixin):
    """What create and edit share: the form, the audit fields, the message and the redirect."""

    model = Plasmid
    form_class = PlasmidForm

    def get_success_url(self):
        """After saving, go to the detail page of the plasmid."""
        return reverse("plasmids:detail", args=[self.object.pk])


class PlasmidCreateView(PermissionRequiredMixin, PlasmidFormMixin, CreateView):
    """Add a plasmid."""

    permission_required = "plasmids.add_plasmid"

    def get_success_message(self):
        return f"Plasmid {self.object.plasmid_name} was created."


class PlasmidUpdateView(PermissionRequiredMixin, PlasmidFormMixin, UpdateView):
    """Change a plasmid."""

    permission_required = "plasmids.change_plasmid"

    def get_success_message(self):
        return f"Plasmid {self.object.plasmid_name} was saved."


class PlasmidLinkPrimerView(PlasmidDetailView):
    """Add a primer to a plasmid (POST). On errors the detail page is shown again."""

    permission_required = "plasmids.change_plasmid"
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        """Save the link, or show the detail page again with the form errors."""
        self.object = self.get_object()
        form = PlasmidPrimerLinkForm(request.POST, plasmid=self.object)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(link_form=form))
        link = form.save(commit=False)
        link.plasmid = self.object
        link.created_by = link.updated_by = request.user
        link.save()
        messages.success(request, f"Primer {link.primer} was linked to {self.object}.")
        return redirect("plasmids:detail", pk=self.object.pk)


class PlasmidUnlinkPrimerView(PermissionRequiredMixin, View):
    """Remove one primer link (POST). The plasmid and the primer are kept."""

    permission_required = "plasmids.change_plasmid"
    http_method_names = ["post"]

    def post(self, request, pk, link_pk):
        """Delete only the link row, then go back to the plasmid."""
        link = get_object_or_404(
            PlasmidPrimerLink.objects.select_related("primer"), pk=link_pk, plasmid_id=pk
        )
        link.delete()
        messages.success(request, f"Primer {link.primer} is no longer linked to this plasmid.")
        return redirect("plasmids:detail", pk=pk)


class PlasmidDeleteView(DeleteWithChoiceView):
    """Delete a plasmid; optionally also the primers and strains only this plasmid is linked to."""

    model = Plasmid
    permission_required = "plasmids.delete_plasmid"
    success_url = reverse_lazy("plasmids:list")

    def get_linked_records(self):
        """The primers bound to this plasmid and the strains that carry it."""
        primers = Primer.objects.filter(plasmidprimerlink__plasmid=self.object)
        strains = Strain.objects.filter(strainplasmid__plasmid=self.object)
        return [
            *primers.distinct().order_by("primer_id"),
            *strains.distinct().order_by("strain_id"),
        ]

    def is_exclusive(self, record):
        """A primer or strain linked to anything besides this plasmid is shared."""
        if isinstance(record, Primer):
            return not record.plasmidprimerlink_set.exclude(plasmid=self.object).exists()
        has_other_plasmid = record.strainplasmid_set.exclude(plasmid=self.object).exists()
        has_lineage = record.parent_strain_id is not None or record.child_strains.exists()
        return not (has_other_plasmid or has_lineage)
