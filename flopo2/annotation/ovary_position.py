"""Ovary position stated as a fraction: "ovary 1/2 inferior", "less than 1/2 superior", "ca. 1/3-inferior".

A transcription reads such a statement as the word it ends with (inferior, superior); the flora states a
partly inferior ovary, which is FLOPO:0991133 half-inferior (semi-inferior, partly inferior). The rule
takes the fraction printed directly before the value word as the evidence; "almost wholly superior" or
"nearly superior" have no fraction and keep their value (the approximation is the qualifier's job).

Used by the annotator (``ncvc_annotate``) and, for corpora annotated before 2026-11-30, by
``python -m flopo2.verify.apply_ovary_position``.
"""

from __future__ import annotations

import re

OVARY = "PO_0009072"
SUPERIOR, INFERIOR, HALF = "FLOPO_0991131", "FLOPO_0991132", "FLOPO_0991133"
_FRACTION = r"(?:\d+\s*/\s*\d+\s*\+?|half|one-third|two-thirds?|one-quarter|three-(?:quarters?|fourths?)|partly|partially|semi|demi|à\s+moitié)"
_VALUE = r"(?:superior|inferior|supère|infère|supere|infere)"
PATTERN = re.compile(rf"{_FRACTION}[\s-]*{_VALUE}", re.IGNORECASE)


def apply(assertion: dict) -> bool:
    """Make a fractional superior/inferior ovary half-inferior. True when the record changed."""

    if assertion.get("po_id") != OVARY or (assertion.get("value_operator") or "atomic") != "atomic":
        return False
    if list(assertion.get("value_terms") or []) not in ([SUPERIOR], [INFERIOR]):
        return False
    found = PATTERN.search(assertion.get("source_text") or "")
    if not found:
        return False
    before = assertion["value_terms"][0]
    assertion["value_terms"] = [HALF]
    gate = assertion.get("gate") or {}
    if gate.get("flopo_signature"):
        gate["flopo_signature"] = f"EQ|{OVARY}|{HALF}"
    if isinstance(assertion.get("composition"), dict):
        assertion["composition"]["quality_label"] = "half-inferior"
    assertion.setdefault("mapping_provenance", []).append(
        f"quality: '{found.group(0)}' states a partly inferior ovary: {before} -> {HALF} half-inferior "
        "(flopo2.annotation.ovary_position, 2026-11-30)"
    )
    if assertion.get("phenotype_class_iri"):
        from flopo2.owl.annotation_class import annotation_class_iri

        assertion["phenotype_class_iri"] = annotation_class_iri(assertion)
    return True
