"""Public IRIs of the FLOPO Trait Atlas knowledge graph.

Since 2026-12-16 the knowledge graph names its resources under ``https://flopo.phenomebrowser.net/``,
the address the atlas is served from. The flora pipeline (``flopo2/owl``, ``flopo2/saudi/build.py``)
still writes ``http://phenomebrowser.net/flopo/``; ``tools/atlas_release.py`` maps every IRI through
:func:`public_iri` when it writes a release, so the index, the downloads and the website see only the
new names. The old addresses redirect to the new ones (deploy/atlas/frontend-phenomebrowser.conf).

The published FLOPO ontology keeps its own terms: the annotation properties it defines under
``http://phenomebrowser.net/flopo/annotation/`` (:data:`ONTOLOGY_TERMS`) are left unchanged, in the
graph as everywhere else.
"""

from __future__ import annotations

import re

OLD_BASE = "http://phenomebrowser.net/flopo/"
BASE = "https://flopo.phenomebrowser.net/"

# Annotation properties defined by the published ontology (ontology/flopo.owl, flopo-inferred.owl).
ONTOLOGY_TERMS = frozenset(OLD_BASE + "annotation/" + name for name in (
    "automaticReviewModel", "automaticReviewRun", "curator_override", "machine_adjudicator",
    "machine_evidence", "machine_review_campaign", "machine_reviewer", "machine_review_item",
    "machine_review_rule", "machine_review_signature", "machine_review_status",
    "supported_by_assertion", "traitOrPhenotype", "traitPhenotypeBasis",
))


def public_iri(iri: str) -> str:
    """The knowledge-graph IRI for ``iri``: the old namespace moved to :data:`BASE`."""

    if iri.startswith(OLD_BASE) and iri not in ONTOLOGY_TERMS:
        return BASE + iri[len(OLD_BASE):]
    return iri


_IRI_REF = re.compile(r"<http://phenomebrowser\.net/flopo/([^>]*)>")


def _ref(match: re.Match) -> str:
    return "<" + public_iri(OLD_BASE + match[1]) + ">"


def public_nquads_line(line: str) -> str:
    """One N-Triples/N-Quads line with every IRI reference mapped by :func:`public_iri`.

    Only ``<...>`` references change; literals that quote an old address are kept, as written."""

    if OLD_BASE not in line:
        return line
    if '"' not in line:
        return _IRI_REF.sub(_ref, line)
    # literals may contain "<http://...>" text: rewrite only outside quoted strings
    out, i, n = [], 0, len(line)
    while i < n:
        q = line.find('"', i)
        if q < 0:
            out.append(_IRI_REF.sub(_ref, line[i:]))
            break
        out.append(_IRI_REF.sub(_ref, line[i:q]))
        j = q + 1
        while j < n and line[j] != '"':
            j += 2 if line[j] == "\\" else 1
        out.append(line[q:j + 1])
        i = j + 1
    return "".join(out)
