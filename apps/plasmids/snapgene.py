"""
SnapGene "click to open" rules for plasmid files (decision D26), kept in ONE place.

A browser page cannot open a file on the lab PC, so the plasmid page shows a link with a
custom protocol: "snapgene-open:Plasmids/pEX-12.dna". A setup script on each lab PC (its own
ticket) registers that protocol and opens the file from that PC's synced Hessenbox folder.
The link holds only the path INSIDE the folder, so the same link works on every PC.

- SNAPGENE_PROTOCOL, ALLOWED_EXTENSIONS: change them here.
- check_relative_path(): the hessenbox_path rule from docs/DOMAIN.md (used by the form).
- snapgene_url(): the link for a plasmid, or None.
- file_found(): is the file in the server's read-only copy of the folder (PLASMID_FILES_ROOT)?
"""

from pathlib import Path, PurePosixPath
from urllib.parse import quote

from django.conf import settings
from django.core.exceptions import ValidationError

SNAPGENE_PROTOCOL = "snapgene-open"

# File types SnapGene opens for the lab. Case is ignored ("pEX-12.DNA" is fine).
ALLOWED_EXTENSIONS = (".dna", ".gb", ".fa")


def check_relative_path(path):
    """
    Raise ValidationError unless `path` is a safe path inside the Hessenbox folder.

    Safe means: forward slashes only, no leading "/", no drive letter ("C:"), no ".." part,
    and a name ending in one of ALLOWED_EXTENSIONS. Example: "Plasmids/pEX-12.dna".
    """
    if "\\" in path or ":" in path or path.startswith("/"):
        raise ValidationError(
            'Enter the path inside the Hessenbox folder with "/", e.g. "Plasmids/pEX-12.dna".',
            code="not_relative",
        )
    if ".." in PurePosixPath(path).parts:
        raise ValidationError('The path may not contain "..".', code="parent_folder")
    if not path.lower().endswith(ALLOWED_EXTENSIONS):
        raise ValidationError(
            "The file must end in %(allowed)s.",
            params={"allowed": ", ".join(ALLOWED_EXTENSIONS)},
            code="extension",
        )


def snapgene_url(plasmid):
    """
    Return the SnapGene link for this plasmid, e.g. "snapgene-open:Plasmids/pEX%2012.dna".

    None when the plasmid has no hessenbox_path, or when the stored path is not safe (old or
    imported data that never passed the form check).
    """
    path = plasmid.hessenbox_path
    if not path:
        return None
    try:
        check_relative_path(path)
    except ValidationError:
        return None
    return f"{SNAPGENE_PROTOCOL}:{quote(path)}"


def file_found(path):
    """
    True if `path` (already checked with check_relative_path) is a file in PLASMID_FILES_ROOT.

    The path is resolved first, so a symbolic link that leads outside the folder counts as
    not found. Only the file's existence is checked; it is never opened or logged.
    """
    root = Path(settings.PLASMID_FILES_ROOT).resolve()
    target = (root / path).resolve()
    return target.is_relative_to(root) and target.is_file()
