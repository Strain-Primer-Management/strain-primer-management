"""
Suggestion lists for free-text form fields (shared backend code).

used_values() is the ONE rule for "values already typed in this field", used by the strain,
primer and plasmid forms to fill an HTML <datalist>. It guides people towards an existing
spelling ("E. coli K-12") but never blocks a new value: the field stays free text.
"""

from django.db.models import Count

# The most values one suggestion list offers (the starter list comes on top).
SUGGESTION_LIMIT = 50


def used_values(model, field, starters=()):
    """
    Return the distinct non-empty values of `model.field`, most used first, at most
    SUGGESTION_LIMIT. Values used equally often are sorted alphabetically.

    `starters` (an optional fixed list, e.g. the client's purposes) come first, in their own
    order; a used value that is already a starter is not repeated. One database query.

        used_values(Strain, "host_organism") -> ["E. coli K-12", "Yeast"]
    """
    rows = (
        model.objects.exclude(**{field: ""})
        .values(field)
        .annotate(uses=Count("pk"))
        .order_by("-uses", field)[:SUGGESTION_LIMIT]
    )
    return [*starters, *(row[field] for row in rows if row[field] not in starters)]
