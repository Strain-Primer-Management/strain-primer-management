"""The primer forms. Sequence rules live in sequence.py; uniqueness lives on the model."""

from django import forms
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.core.filters import FilterForm
from apps.core.suggestions import used_values

from .models import Primer
from .sequence import clean_sequence as clean_bases

# Suggestions for the "purpose" box (a datalist). ONE place to change them; other text is accepted.
PURPOSE_SUGGESTIONS = ["Sequencing", "PCR", "Colony PCR", "Cloning", "Mutagenesis", "qPCR"]


class PrimerForm(forms.ModelForm):
    """
    Create / edit form for a primer.

    Fields: primer_id and sequence (both required), purpose and freezer_location (optional).
    Length and melting temperature are filled in automatically when the primer is saved, so
    they are not form fields; show them read-only from the saved `object`.

    - sequence: 5'-/-3' marks, spaces and lower case are cleaned; letters other than A, C, G, T
      are an error on the sequence field.
    - A primer_id that exists already (any capitalisation) is an error in form.non_field_errors
      (the rule is the database constraint on the model).
    - purpose_suggestions: the list for the datalist. The input already points to
      <datalist id="primer-purpose-options">; render it with
      {% for s in form.purpose_suggestions %}<option value="{{ s }}">{% endfor %}.
    - Same sequence as ANOTHER primer (the primer being edited does not count): allowed, but
      after a submit form.duplicate_warnings lists those primers, one dict each with `message`
      ("Primer P-017 has the same sequence."), `label` (its primer_id) and `url` (its detail
      page). The form only saves if the "Save anyway" box `confirm_duplicate` is ticked;
      otherwise the error is on that field. With no duplicate the list is empty.
    - suggestions: a dict of datalist values per field, the values already used most first
      (see apps/core/suggestions.py): `purpose` (PURPOSE_SUGGESTIONS first) and
      `freezer_location`. The inputs point to <datalist id="primer-purpose-options"> and
      "primer-location-options"; render with
      {% for s in form.suggestions.purpose %}<option value="{{ s }}">{% endfor %}.
      Any other text is still accepted.
    """

    purpose_suggestions = PURPOSE_SUGGESTIONS

    confirm_duplicate = forms.BooleanField(required=False, label="Save anyway")

    class Meta:
        model = Primer
        fields = ["primer_id", "sequence", "purpose", "freezer_location"]
        widgets = {
            "sequence": forms.Textarea(attrs={"rows": 3}),
            "purpose": forms.TextInput(attrs={"list": "primer-purpose-options"}),
            "freezer_location": forms.TextInput(attrs={"list": "primer-location-options"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The model allows an empty sequence (rows may be imported without one); this form does not.
        self.fields["sequence"].required = True
        self.duplicate_warnings = []
        # One query per field (see used_values).
        self.suggestions = {
            "purpose": used_values(Primer, "purpose", PURPOSE_SUGGESTIONS),
            "freezer_location": used_values(Primer, "freezer_location"),
        }

    def clean_sequence(self):
        """Return the cleaned letters, or an error if a letter is not allowed or nothing is left."""
        sequence = clean_bases(self.cleaned_data["sequence"])
        if not sequence:
            raise ValidationError("Enter a sequence.", code="required")
        return sequence

    def clean(self):
        """Warn about other primers with the same sequence; then saving needs "Save anyway"."""
        cleaned = super().clean()
        sequence = cleaned.get("sequence")
        if sequence:
            others = Primer.objects.filter(sequence=sequence).exclude(pk=self.instance.pk)
            self.duplicate_warnings = [
                {
                    "message": f"Primer {other.primer_id} has the same sequence.",
                    "label": other.primer_id,
                    "url": reverse("primers:detail", args=[other.pk]),
                }
                for other in others.order_by("primer_id")
            ]
        if self.duplicate_warnings and not cleaned.get("confirm_duplicate"):
            self.add_error(
                "confirm_duplicate",
                'Another primer has the same sequence. Tick "Save anyway" to save it anyway.',
            )
        return cleaned


class PrimerFilterForm(FilterForm):
    """
    The search box and filters above the primer list (GET parameters, all optional).

    - q: words to find in primer_id, purpose, sequence or freezer_location (all words must match).
    - purpose: exactly this purpose, case ignored.
    - has_plasmid: "yes" (linked to a plasmid), "no" (linked to none) or empty (all).
    """

    q = forms.CharField(required=False, label="Search")
    purpose = forms.CharField(required=False, label="Purpose")
    has_plasmid = forms.TypedChoiceField(
        required=False,
        label="Linked to a plasmid",
        choices=[("", "Any"), ("yes", "Yes"), ("no", "No")],
        coerce=lambda answer: answer == "yes",
        empty_value=None,
    )

    def filter_queryset(self, queryset, values):
        """Apply the search and each filter that has a valid value."""
        return (
            queryset.search(values.get("q"))
            .with_purpose(values.get("purpose"))
            .has_plasmid(values.get("has_plasmid"))
        )
