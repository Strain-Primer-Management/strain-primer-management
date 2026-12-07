"""
Shared DNA sequence helper functions (no database, no web).

Used across apps so sequence cleaning, reverse complement, GC content, and
block formatting follow one set of rules.

Note: melting_temperature() is intentionally omitted until the client confirms
the Tm formula in docs/DECISIONS.md.
"""

import re

from django.core.exceptions import ValidationError

# Only the four standard DNA bases are allowed until the client confirms
# whether IUPAC ambiguity codes (N, R, Y, ...) should be accepted.
ALLOWED_BASES = "ACGT"

_COMPLEMENT_TABLE = str.maketrans("ACGT", "TGCA")


def clean_sequence(text):
    """
    Return a cleaned uppercase DNA sequence, or raise ValidationError.

    Removes whitespace, 5'- and -3' end markers, and digits (such as position
    numbers copied from sequence viewers). Raises ValidationError if any
    remaining character is not in ALLOWED_BASES. Empty input returns "".
    """
    cleaned = re.sub(r"\s+", "", text or "").upper()
    cleaned = re.sub(r"^5['’′]-?", "", cleaned)
    cleaned = re.sub(r"-?3['’′]$", "", cleaned)
    cleaned = re.sub(r"\d+", "", cleaned)

    bad_chars = sorted(set(cleaned) - set(ALLOWED_BASES))
    if bad_chars:
        raise ValidationError(
            "The sequence may only contain the letters %(allowed)s. Not allowed: %(bad)s.",
            params={"allowed": ", ".join(ALLOWED_BASES), "bad": ", ".join(bad_chars)},
            code="invalid_sequence",
        )
    return cleaned


def reverse_complement(seq):
    """
    Return the reverse complement (5'->3') of a DNA sequence.

    Pairs A<->T and C<->G, then reverses the string. Cleans/validates the input
    first; empty input returns "".
    """
    cleaned = clean_sequence(seq)
    return cleaned.translate(_COMPLEMENT_TABLE)[::-1]


def gc_content(seq):
    """
    Return the percentage of G and C bases rounded to 1 decimal place.

    Cleans/validates the input first; empty input returns 0.0.
    """
    cleaned = clean_sequence(seq)
    if not cleaned:
        return 0.0
    gc_count = cleaned.count("G") + cleaned.count("C")
    return round((gc_count / len(cleaned)) * 100, 1)


def format_blocks(seq, size=10):
    """
    Group a DNA sequence into space-separated blocks of `size` characters.

    Cleans/validates the input first; empty input returns "".
    Raises ValueError if `size` is not positive.
    """
    if size <= 0:
        raise ValueError("Block size must be a positive integer.")
    cleaned = clean_sequence(seq)
    if not cleaned:
        return ""
    return " ".join(cleaned[i : i + size] for i in range(0, len(cleaned), size))
