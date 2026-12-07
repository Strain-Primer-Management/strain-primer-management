"""The plasmid forms (edit, link and filter). Choices and uniqueness rules live on the model."""

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Value
from django.db.models.functions import Lower, Replace
from django.urls import reverse

from apps.core.filters import FilterForm
from apps.core.suggestions import used_values
from apps.primers.models import Primer

from .models import Plasmid, PlasmidPrimerLink
from .snapgene import check_relative_path


class PlasmidForm(forms.ModelForm):
    """
    Create / edit form for a plasmid.

    Fields: plasmid_name (required) and the optional size_bp, resistance_markers, sequence_file,
    hessenbox_path, copy_number, promoter_type, description.

    - size_bp: a whole number of at least 1 (or empty).
    - copy_number: a dropdown with the model's choices (High, Medium, Low) and an empty choice.
    - sequence_file and hessenbox_path are plain text boxes.
    - hessenbox_path: empty, or a path inside the Hessenbox folder such as
      "Plasmids/pEX-12.dna" (rules in snapgene.py). Backslashes typed on Windows become "/";
      an absolute path, ".." or another file type is an error on the field.
    - A plasmid_name that exists already (any capitalisation) is an error in
      form.non_field_errors (the rule is the database constraint on the model).
    - A name that differs from ANOTHER plasmid's only in spaces (and case), e.g. "puc 19" and
      "pUC19": allowed, but after a submit form.duplicate_warnings lists those plasmids, one
      dict each with `message` ("Plasmid pUC19 has almost the same name."), `label` (its
      plasmid_name) and `url` (its detail page). The plasmid being edited does not count. The
      form only saves if the "Save anyway" box `confirm_duplicate` is ticked; otherwise the
      error is on that field. With no duplicate the list is empty.
    - suggestions: a dict of datalist values per field, the values already used most first
      (see apps/core/suggestions.py): `resistance_markers`. The input points to
      <datalist id="plasmid-markers-options">; render with
      {% for s in form.suggestions.resistance_markers %}<option value="{{ s }}">{% endfor %}.
      Any other text is still accepted.
    """

    size_bp = forms.IntegerField(min_value=1, required=False, label="Size (bp)")
    confirm_duplicate = forms.BooleanField(required=False, label="Save anyway")

    class Meta:
        model = Plasmid
        fields = [
            "plasmid_name",
            "size_bp",
            "resistance_markers",
            "sequence_file",
            "hessenbox_path",
            "copy_number",
            "promoter_type",
            "description",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "resistance_markers": forms.TextInput(attrs={"list": "plasmid-markers-options"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.duplicate_warnings = []
        # One query (see used_values).
        self.suggestions = {"resistance_markers": used_values(Plasmid, "resistance_markers")}

    def clean_hessenbox_path(self):
        """Turn Windows backslashes into "/", then accept only a safe path inside the folder."""
        path = self.cleaned_data["hessenbox_path"].replace("\\", "/")
        if path:
            check_relative_path(path)
        return path

    def clean(self):
        """Warn about other plasmids whose name differs only in spaces and case."""
        cleaned = super().clean()
        name = cleaned.get("plasmid_name")
        if name:
            # The same name in another case is already an error (model constraint), so only
            # names that differ in their spaces are warned about here.
            others = (
                Plasmid.objects.annotate(
                    name_key=Replace(Lower("plasmid_name"), Value(" "), Value(""))
                )
                .filter(name_key=name.lower().replace(" ", ""))
                .exclude(plasmid_name__iexact=name)
                .exclude(pk=self.instance.pk)
            )
            self.duplicate_warnings = [
                {
                    "message": f"Plasmid {other.plasmid_name} has almost the same name.",
                    "label": other.plasmid_name,
                    "url": reverse("plasmids:detail", args=[other.pk]),
                }
                for other in others.order_by("plasmid_name")
            ]
        if self.duplicate_warnings and not cleaned.get("confirm_duplicate"):
            self.add_error(
                "confirm_duplicate",
                'Another plasmid has almost the same name. Tick "Save anyway" to save it anyway.',
            )
        return cleaned


class PlasmidPrimerLinkForm(forms.ModelForm):
    """
    "This primer binds this plasmid": the small form on a plasmid's detail page.

    Fields: primer (a dropdown of all primers, required), orientation (Forward / Reverse or
    empty), binding_position (text such as "1240-1260") and notes.
    Create it with `PlasmidPrimerLinkForm(plasmid=plasmid)`; the plasmid is not a form field.
    The exact same link (same primer, orientation and position) twice is an error in
    form.non_field_errors, not a crash. The same primer may bind the same plasmid at another
    position or in the other orientation.
    """

    class Meta:
        model = PlasmidPrimerLink
        fields = ["primer", "orientation", "binding_position", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, plasmid, **kwargs):
        super().__init__(*args, **kwargs)
        self.plasmid = plasmid
        self.fields["primer"].queryset = Primer.objects.order_by("primer_id")

    def clean(self):
        """Reject a link that exists already with the same primer, orientation and position."""
        cleaned = super().clean()
        primer = cleaned.get("primer")
        if (
            primer
            and PlasmidPrimerLink.objects.filter(
                plasmid=self.plasmid,
                primer=primer,
                orientation=cleaned.get("orientation", ""),
                binding_position=cleaned.get("binding_position", ""),
            ).exists()
        ):
            raise ValidationError("This exact plasmid-primer link already exists.")
        return cleaned


class PlasmidFilterForm(FilterForm):
    """
    The search box and filters above the plasmid list (GET parameters, all optional).

    - q: words to find in plasmid_name, resistance_markers or description (all words must match).
    - resistance: resistance markers contain this text, case ignored.
    - copy_number: high, medium or low (the model's choices).
    - size_min, size_max: size range in bp, both included; whole numbers of at least 1.
    """

    q = forms.CharField(required=False, label="Search")
    resistance = forms.CharField(required=False, label="Resistance marker")
    copy_number = forms.ChoiceField(
        required=False,
        label="Copy number",
        choices=[("", "Any"), *Plasmid.CopyNumber.choices],
    )
    size_min = forms.IntegerField(required=False, min_value=1, label="Size from (bp)")
    size_max = forms.IntegerField(required=False, min_value=1, label="Size to (bp)")

    def filter_queryset(self, queryset, values):
        """Apply the search and each filter that has a valid value."""
        return (
            queryset.search(values.get("q"))
            .with_resistance(values.get("resistance"))
            .with_copy_number(values.get("copy_number"))
            .size_between(values.get("size_min"), values.get("size_max"))
        )
