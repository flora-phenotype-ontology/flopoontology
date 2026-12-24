"""Build the Saudi-flora RDF dataset: FLOPO annotations from every Saudi source, one named graph each.

For each source corpus (stage-22 wire-format JSONL) the dataset contains

* ``<source>/assertions`` -- the source-scoped OWL assertion module of
  :mod:`flopo2.owl.assertions` (source statements, formal flora assertions linked to FAC annotation
  classes, strict taxon axioms, provenance);
* ``<source>/index`` -- a browse index on the same assertion IRIs (``fb:`` vocabulary): taxon,
  bearer, quality, FLOPO class, organ and trait group, numeric value, gate status, source text;
  plus every transcribed statement that is not (yet) a formal assertion, as ``fb:PendingStatement``
  with the reason;
* ``<source>/places`` -- taxon occurrence by Saudi region and named locality.

Shared graphs: ``taxa`` (accepted WFO taxa that merge the sources, printed names per source) and
``vocab`` (labels and groups for every PO/PATO/FLOPO term used, the region list, the sources).

The dataset is written as N-Quads to ``local-corpora/saudi-flora/rdf/`` (git-ignored: it contains
verbatim text of copyrighted guides) with a ``summary.json`` of coverage figures.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import filecmp
import json
import sys
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

from rdflib import OWL, RDF, RDFS, XSD, BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, SKOS

from flopo2.ingest.external import FLORA_SOURCES
from flopo2.owl.annotation_class import annotation_class_iri
from flopo2.owl.io import dedupe_ntriples
from flopo2.owl.assertions import (
    HAS_PHENOTYPE,
    UNIT_IRIS,
    _load_attributes,
    _Nodes,
    _phenotype_expression,
    _some,
    build_annotation_class_module,
    build_assertion_ontology,
    formal_assertion_iri,
    is_absence_of_part,
)
from flopo2.saudi.taxa import resolve
from flopo2.taxon.wcvp import TABLE_FIELDS, WCVP_NAMES, Wcvp, load_ipni_table
from flopo2.owl import position
from flopo2.saudi.vocab import ORGAN_GROUPS, TRAIT_GROUPS, Vocabulary, curie, iri

BASE = "http://phenomebrowser.net/flopo/"
FB = Namespace(BASE + "browse#")
GRAPH = BASE + "saudi-flora/graph/"
REGION = BASE + "geo/region/"
GEO = Namespace("http://www.opengis.net/ont/geosparql#")
OUT = Path("local-corpora/saudi-flora")
EXCLUSIVE = Path(__file__).with_name("exclusive_values.tsv")  # mutually exclusive values, reviewed

REGIONS = {
    "SA-01": "Riyadh", "SA-02": "Makkah", "SA-03": "Al Madinah", "SA-04": "Eastern Province",
    "SA-05": "Al Qassim", "SA-06": "Ha'il", "SA-07": "Tabuk", "SA-08": "Northern Borders",
    "SA-09": "Jazan", "SA-10": "Najran", "SA-11": "Al Bahah", "SA-12": "Al Jawf", "SA-14": "Asir",
}

SOURCES = {
    "ncvc": {
        "title": "Guide to the native plants of the Kingdom of Saudi Arabia (NCVC, 2024)",
        "short": "NCVC 2024",
        "corpus": Path("local-corpora/saudi-flora/ncvc-derived/ncvc-saudi-annotated.jsonl"),
        "raw": Path("local-corpora/saudi-ncvc-guide/raw"),
        "dispositions": Path("local-corpora/saudi-flora/ncvc-derived/ncvc-saudi-phenotype-dispositions.tsv"),
        "distribution": Path("local-corpora/saudi-ncvc-guide/derived/ncvc-saudi-distribution.tsv"),
        "growth": Path("local-corpora/saudi-ncvc-guide/derived/ncvc-saudi-growth-traits.tsv"),
        "taxa": Path("local-corpora/saudi-ncvc-guide/derived/ncvc-saudi-taxa.tsv"),
    },
    "collenette": {
        "title": "S. Collenette, An illustrated guide to the flowers of Saudi Arabia (1985)",
        "short": "Collenette 1985",
        "corpus": Path("local-corpora/saudi-collenette/derived/collenette-saudi-annotated.jsonl"),
        "raw_jsonl": Path("local-corpora/saudi-collenette/raw/collenette-qwen.jsonl"),
        "dispositions": Path("local-corpora/saudi-collenette/derived/collenette-saudi-dispositions.tsv"),
    },
    **{
        _k: {
            "title": _meta["title"],
            "short": _meta["short"],
            "corpus": Path(f"local-corpora/{_k}/derived/{_k}-annotated.jsonl"),
            "raw_jsonl": Path(f"local-corpora/{_k}/raw/{_k}-qwen.jsonl"),
            "dispositions": Path(f"local-corpora/{_k}/derived/{_k}-dispositions.tsv"),
        }
        for _k, _meta in FLORA_SOURCES.items()
    },
}

GROWTH_LABELS = {
    "flowering": "Flowering time", "growth_rate": "Growth rate", "drought": "Drought tolerance",
    "waterlogging": "Waterlogging tolerance", "soil_salinity_ppm": "Soil salinity tolerance",
    "temperature_c": "Temperature range", "frost": "Frost tolerance", "elevation_m": "Elevation",
    "propagation": "Propagation", "planting_time": "Planting time", "irrigation": "Irrigation need",
    "fertilization": "Fertilization need", "care": "Care", "toxicity_hazards": "Toxicity and hazards",
    "pests_diseases": "Pests and diseases", "common_stresses": "Common stresses",
}
MONTHS = "January February March April May June July August September October November December".split()


# ECO:0007319, author statement used in automatic assertion (see flopo2.owl.assertions)
EVIDENCE = URIRef("http://purl.obolibrary.org/obo/ECO_0007319")
UNIT_LABELS = {"UO_0000008": "m", "UO_0000015": "cm", "UO_0000016": "mm", "UO_0000017": "µm", "UO_0000189": "count", "UO_0000190": "ratio"}
UNIT_FACTOR = {"UO_0000008": 1.0, "UO_0000015": 0.01, "UO_0000016": 0.001, "UO_0000017": 1e-6, "UO_0000189": 1.0, "UO_0000190": 1.0}
UO_NAMES = {"UO_0000008": "meter", "UO_0000015": "centimeter", "UO_0000016": "millimeter", "UO_0000017": "micrometer", "UO_0000189": "count unit", "UO_0000190": "ratio"}


def unit_uo(unit: str) -> str:
    """Printed unit -> UO local id (UO_0000008 for m)."""

    return UNIT_IRIS.get(str(unit or "").strip().rstrip(".").lower(), "")


def _digest(*parts: object) -> str:
    return hashlib.sha256("\n".join(map(str, parts)).encode("utf-8")).hexdigest()[:24]


def _lit(value, datatype=None):
    return Literal(value, datatype=datatype) if datatype else Literal(value)


def _number(value) -> Literal | None:
    if value is None or value == "":
        return None
    try:
        return Literal(float(value), datatype=XSD.decimal)
    except (TypeError, ValueError):
        return None


class _NTriplesSink:
    """Write-only graph for the per-source index and places graphs: buffers ``add`` calls in a
    small rdflib graph and appends it to an N-Triples file every ``chunk`` triples, so eFlora of
    China's index never has to fit in memory at once (ws runs with strict overcommit)."""

    def __init__(self, path: Path, chunk: int = 200_000) -> None:
        self.path, self.chunk = path, chunk
        self.partial = path.with_name(path.name + ".partial")
        self.handle = self.partial.open("wb")
        self.graph = Graph()
        self.flushed = 0

    def add(self, triple) -> None:
        self.graph.add(triple)
        if len(self.graph) >= self.chunk:
            self._flush()

    def _flush(self) -> None:
        self.handle.write(self.graph.serialize(format="nt", encoding="utf-8"))
        self.graph = Graph()
        self.flushed += 1

    def close(self) -> Path:
        chunked = self.flushed
        self._flush()
        self.handle.close()
        if chunked:  # a triple may recur across chunks
            dedupe_ntriples(self.partial)
        self.partial.replace(self.path)
        return self.path


class Builder:
    def __init__(self, out: Path = OUT) -> None:
        self.out = out
        self.vocab = Vocabulary()
        self.used_terms: set[str] = set()
        self.taxa: dict[str, dict] = {}  # taxon IRI -> info
        self.names: dict[str, object] = {}
        self.aliases: dict[str, str] = {}
        self.not_names: set[str] = set()
        self.summary: dict[str, dict] = {}
        self.copies: dict | None = None  # descriptions held twice, loaded on first use
        from flopo2.verify import apply_bryophyte_terms as _bryophyte

        self.bryophyte_orders = _bryophyte.orders()
        self.bryophyte_families = _bryophyte.families()
        self._plant_group, self._misfiled = _bryophyte.group, _bryophyte.misfiled
        # (taxon, bearer, attribute) -> numeric records of every source, for merged ranges
        self.numeric: dict[tuple[str, str, str], list[dict]] = {}
        # taxon -> qualitative records, for contradiction detection (conflicts_graph)
        self.facts: dict[str, list[dict]] = defaultdict(list)

    # ------------------------------------------------------------------ taxa
    def resolve_names(self, names: list[str]) -> None:
        """Resolve printed names, applying WFO-verified OCR corrections (taxa.propose_name_fixes)."""

        fixes_path = self.out / "name-fixes.json"
        fixes = json.loads(fixes_path.read_text()) if fixes_path.exists() else {}
        self.aliases = {n: f["proposed"] for n, f in fixes.items() if f.get("verified")}
        self.not_names = {n for n, f in fixes.items() if f.get("verdict") == "not a name"}
        self.names = resolve(sorted({*names, *self.aliases.values()}), self.out / "taxon-cache.json")
        # IPNI/WCVP standard names (tools/match_taxa_ipni.py, tools/llm_taxon_names.py); empty if not built
        self.ipni = load_ipni_table()
        new = [n for n in self.names if n not in self.ipni]
        if new and WCVP_NAMES.exists():  # names that arrived after the last tools/match_taxa_ipni.py run
            wcvp = Wcvp()
            for n in new:
                r = self.names[n]
                m = wcvp.match(n, verified=r.matched, family=r.family, wfo_accepted=r.accepted_name)
                if m.how not in ("none", "ambiguous"):
                    self.ipni[n] = {k: getattr(m, k) for k in TABLE_FIELDS}
        # A name WCVP cannot match ("Aa paleacea" as WFO prints it, a moss name variant) joins the
        # IPNI-keyed taxon of its WFO taxon when exactly one IPNI taxon has that WFO taxon, instead
        # of becoming a second, WFO-keyed taxon of the same plant.
        targets: dict[str, set] = defaultdict(set)
        for n, std in self.ipni.items():
            r = self.names.get(n)
            if r and r.accepted_wfo_id and (std["accepted_ipni_id"] or std["accepted_wcvp_id"]):
                targets[r.accepted_wfo_id].add(n)
        self.wfo_to_ipni = {}
        for wfo, members in targets.items():
            keys = {(self.ipni[n]["accepted_ipni_id"], self.ipni[n]["accepted_wcvp_id"]) for n in members}
            if len(keys) == 1:
                self.wfo_to_ipni[wfo] = self.ipni[next(iter(members))]

    def taxon(self, name: str, source: str, *, family: str = "", page: object = "",
              bryophyte: bool | None = None) -> URIRef:
        """``bryophyte``: whether the description is one of a moss, liverwort or hornwort, where
        the caller knows. A name can be that of a moss and of a flowering plant (Girgensohnia);
        names are matched without their author, so the match may be the other plant. A match
        from the other group is not used: the taxon is then known by its printed name only."""

        resolved = self.names.get(self.aliases.get(name, name))
        other_group = False
        if bryophyte is not None and resolved and resolved.order:
            if (resolved.order in self.bryophyte_orders) != bryophyte:
                resolved, other_group = None, True
        if bryophyte:
            if family and family.strip().lower() not in self.bryophyte_families:
                family = ""  # the family of the flowering plant of the same name
        if resolved and not resolved.accepted_wfo_id and name in self.not_names:
            resolved = None
            label = f"Unidentified entry: “{name}”"
            taxon_iri = BASE + "taxon/name/" + quote(name.replace(" ", "_"))
            self.taxa.setdefault(taxon_iri, {"label": label, "authorship": "", "family": family, "order": "",
                                             "wfo": "", "names": {}, "extra": defaultdict(set)})
        taxon_iri = resolved.taxon_iri if resolved else BASE + "taxon/name/" + quote(name.replace(" ", "_"))
        if other_group and bryophyte:
            taxon_iri += "_-_bryophyte"  # apart from the flowering plant, should that be known by name only
        std = self.ipni.get(name) or self.ipni.get(self.aliases.get(name, name))
        if bryophyte:
            std = None  # the checklist of vascular plants has no mosses: a match is another plant
        via_wfo = False
        if not std and resolved and resolved.accepted_wfo_id:
            std = getattr(self, "wfo_to_ipni", {}).get(resolved.accepted_wfo_id)
            via_wfo = std is not None  # the taxon's IPNI name, not this printed name's
        if std and (std["accepted_ipni_id"] or std["accepted_wcvp_id"]) and not (resolved is None and name in self.not_names):
            # the taxon is the WCVP accepted name, keyed by its IPNI ID; the WFO IRI it replaces is kept
            former = taxon_iri if resolved and resolved.accepted_wfo_id else ""
            taxon_iri = BASE + "taxon/" + (f"ipni-{std['accepted_ipni_id']}" if std["accepted_ipni_id"] else f"wcvp-{std['accepted_wcvp_id']}")
            info = self.taxa.setdefault(
                taxon_iri,
                {
                    "label": std["accepted_name"],
                    "authorship": std["accepted_authors"],
                    "family": std["family"] or (resolved.family if resolved else family),
                    "order": resolved.order if resolved else "",
                    "wfo": resolved.accepted_wfo_id if resolved else "",
                    "ipni": std["accepted_ipni_id"],
                    "replaces": set(),
                    "names": {},
                    "extra": defaultdict(set),
                },
            )
            if former and former != taxon_iri:
                info["replaces"].add(former)
            if not info["wfo"] and resolved and resolved.accepted_wfo_id:
                info["wfo"] = resolved.accepted_wfo_id
        else:
            std = None
        info = self.taxa.setdefault(
            taxon_iri,
            {
                "label": (resolved.label if resolved else name) or name,
                "authorship": resolved.accepted_authorship if resolved else "",
                "family": (resolved.family if resolved and resolved.family else family),
                "order": resolved.order if resolved else "",
                "wfo": resolved.accepted_wfo_id if resolved else "",
                "ipni": "",
                "replaces": set(),
                "names": {},
                "extra": defaultdict(set),
            },
        )
        if not info["family"] and family:
            info["family"] = family
        entry = info["names"].setdefault((source, name), {"pages": set(), "status": ""})
        if str(page).strip().isdigit():
            entry["pages"].add(str(int(page)))
        if std and via_wfo:
            entry["status"] = resolved.status or resolved.match_type
        elif std:
            entry["status"] = std["status"]
            entry["ipni_name"] = std["ipni_id"]
            entry["standard_name"] = " ".join(x for x in (std["matched_name"], std["matched_authors"]) if x)
        elif resolved:
            entry["status"] = resolved.status or resolved.match_type
        return URIRef(taxon_iri)

    # ------------------------------------------------------------------ index
    def is_copy(self, key: str, record: dict) -> bool:
        """A description that another source of the atlas holds as well (an aggregator republishing
        a flora); the atlas keeps one of the two (tools/atlas_duplicates.py)."""

        if self.copies is None:
            from tools import atlas_duplicates

            self.copies = atlas_duplicates.load()
            self._text_key = atlas_duplicates.text_key
        if not self.copies:
            return False
        return (key, record.get("source_id", ""), self._text_key(record.get("text", ""))) in self.copies

    def higher_taxon_records(self, key: str, corpus: Path) -> dict[tuple[str, str], dict[tuple, list[URIRef]]]:
        """The records of the genus and family descriptions of a flora: (rank, name) -> trait key -> records."""

        if not hasattr(self, "_trait_keys"):
            self._trait_keys = _TraitKeys()
        found: dict[tuple[str, str], dict[tuple, list[URIRef]]] = defaultdict(lambda: defaultdict(list))
        corpora = [(key, corpus)] + [(k, SOURCES[k]["corpus"]) for k in INHERIT_FROM.get(key, ()) if k in SOURCES and SOURCES[k]["corpus"].exists()]
        for owner, path in corpora:
            for line in path.open(encoding="utf-8"):
                record = json.loads(line)
                rank, name = taxon_rank(record.get("taxon", ""), "genus" if owner in GENUS_SOURCES else record.get("taxon_rank", ""))
                if rank not in {"genus", "family"} or not record.get("assertions"):
                    continue
                if record.get("language") == "ar" or self.is_copy(owner, record) or self._misfiled(owner, record):
                    continue
                for index, assertion in enumerate(record["assertions"]):
                    if (assertion.get("gate") or {}).get("status") == "blocked":
                        continue
                    formal = formal_assertion_iri(assertion["source_statement_id"], index, assertion)
                    found[(rank, name)][self._trait_keys(assertion)].append(formal)
        return found

    def index_corpus(self, key: str, corpus: Path, graph: Graph) -> Counter:
        counts: Counter = Counter()
        higher = self.higher_taxon_records(key, corpus)
        own: dict[URIRef, set] = defaultdict(set)
        ancestors: dict[URIRef, tuple[str, str]] = {}
        source = URIRef(BASE + "saudi-flora/source/" + key)
        for line in corpus.open(encoding="utf-8"):
            record = json.loads(line)
            if record.get("language") == "ar":
                continue
            if self.is_copy(key, record):
                counts["copies_left_out"] += 1
                continue
            if self._misfiled(key, record):
                counts["misfiled_left_out"] += 1
                continue
            page = re.search(r"page-(\d+)", record.get("source_id", ""))
            taxon = self.taxon(record["taxon"], key, family=record.get("taxon_family", ""), page=page.group(1) if page else "",
                               bryophyte=self._plant_group(record.get("taxon_family", ""), record.get("text", "")))
            statements = {s["statement_id"]: s for s in record.get("source_statements") or []}
            text = record.get("text", "")
            rank, genus = taxon_rank(record["taxon"], record.get("taxon_rank", ""))
            family = (record.get("taxon_family") or "").split(" ")[0]
            inherits = rank == "species" and (("genus", genus) in higher or ("family", family) in higher)
            if inherits:
                ancestors[taxon] = (genus, family)
            for index, assertion in enumerate(record.get("assertions") or []):
                formal = formal_assertion_iri(assertion["source_statement_id"], index, assertion)
                self._index_assertion(graph, formal, assertion, taxon, source, statements, text)
                counts["assertions"] += 1
                counts[f"gate_{assertion['gate']['status']}"] += 1
                if inherits and assertion["gate"]["status"] != "blocked":
                    own[taxon].add(self._trait_keys(assertion))
            for span in record.get("unresolved_spans") or []:
                node = URIRef(BASE + "saudi-flora/pending/" + _digest(key, record["source_id"], span["start"], span["end"], span["reason"]))
                graph.add((node, RDF.type, FB.PendingStatement))
                graph.add((node, FB.taxon, taxon))
                graph.add((node, FB.source, source))
                graph.add((node, FB.text, Literal(span.get("surface_form", ""))))
                graph.add((node, FB.reason, Literal(span.get("reason", ""))))
                graph.add((node, FB.context, Literal(_sentence(text, span["start"], span["end"]))))
                for field, prop in (("transcribed_entity", FB.entityText), ("transcribed_quality", FB.qualityText)):
                    if span.get(field):
                        graph.add((node, prop, Literal(span[field])))
                if span.get("candidate_pato_id"):
                    graph.add((node, FB.quality, URIRef(iri(span["candidate_pato_id"]))))
                    self.used_terms.add(curie(span["candidate_pato_id"]))
                counts["pending"] += 1
        # A species states its own traits; what it leaves unsaid, its genus or else its family states.
        for taxon, (genus, family) in ancestors.items():
            mine = own.get(taxon, set())
            from_genus = higher.get(("genus", genus), {})
            for rank, stated in (("genus", from_genus), ("family", higher.get(("family", family), {}))):
                for trait, records in stated.items():
                    if trait in mine or (rank == "family" and trait in from_genus):
                        continue
                    for formal in records:
                        graph.add((taxon, FB.inherits, formal))
                    counts[f"inherited_from_{rank}"] += len(records)
                    counts["inherited_traits"] += 1
            if any(t not in mine for t in from_genus) or any(t not in mine for t in higher.get(("family", family), {})):
                counts["taxa_inheriting"] += 1
        return counts

    def _index_assertion(self, g: Graph, formal: URIRef, a: dict, taxon, source, statements, text) -> None:
        gate = a.get("gate") or {}
        bearer = a["po_id"]
        values = a.get("value_terms") or []
        relation = a.get("qualitative_value_relation") or {}
        quality = values[0] if values else (relation.get("from_value") or a["pato_id"])
        g.add((formal, RDF.type, FB.TraitRecord))
        g.add((formal, FB.taxon, taxon))
        g.add((taxon, FB.record, formal))  # so that a DESCRIBE of the taxon leads to its records
        g.add((formal, FB.source, source))
        g.add((formal, FB.bearer, URIRef(iri(bearer))))
        g.add((formal, FB.quality, URIRef(iri(quality))))
        g.add((formal, FB.evidence, EVIDENCE))  # the kind of evidence (ECO); the sentence is fb:text
        if (values or relation) and a.get("pato_id"):
            g.add((formal, FB.attribute, URIRef(iri(a["pato_id"]))))
        if relation:
            # Both endpoints are values of the record, so "ovate to oblong" is found under both.
            g.add((formal, FB.quality, URIRef(iri(relation["to_value"]))))
            g.add((formal, FB.fromValue, URIRef(iri(relation["from_value"]))))
            g.add((formal, FB.toValue, URIRef(iri(relation["to_value"]))))
            g.add((formal, FB.relation, Literal(relation["interpretation"])))
            g.add((formal, FB.connector, Literal(relation["connector_text"].strip())))
            g.add((formal, FB.fromText, Literal(relation["from_text"])))
            g.add((formal, FB.toText, Literal(relation["to_text"])))
            for side, prop in (("from", FB.fromDegree), ("to", FB.toDegree)):
                operand = relation.get(f"{side}_operand") or {}
                if operand.get("degree_qualifier", "unmodified") != "unmodified":
                    g.add((formal, prop, Literal(operand["degree_qualifier"])))
            self.used_terms.update({curie(relation["from_value"]), curie(relation["to_value"])})
        if a.get("value_operator") == "one_of" and len(values) > 1:
            # Every alternative is a value of the record, so "white or pink" is found under both
            # (as the two ends of a continuum are); fb:valueOperator says they are alternatives.
            for value in values[1:]:
                g.add((formal, FB.quality, URIRef(iri(value))))
            g.add((formal, FB.valueOperator, Literal("one_of")))
        self.used_terms.update({curie(bearer), curie(quality), curie(a.get("pato_id") or quality)})
        self.used_terms.update(curie(v) for v in values)  # every value of a union
        if a.get("bearer_container"):
            g.add((formal, FB.container, URIRef(iri(a["bearer_container"]))))
            self.used_terms.add(curie(a["bearer_container"]))
        if a.get("bearer_collection_size"):
            g.add((formal, FB.collectionSize, Literal(int(a["bearer_collection_size"]))))
        # Contexts (docs/annotation-context-patterns.md): the stage at which, the state in which,
        # and the part of the stated organ in which the quality is found.
        for stage in a.get("developmental_stage_contexts") or []:
            g.add((formal, FB.stage, URIRef(iri(stage["stage_term"]))))
            g.add((formal, FB.stageText, Literal(stage.get("stage_text", ""))))
            relation = stage.get("temporal_relation") or "present_during"
            if relation != "present_during":  # "after anthesis", "before flowering" (pattern 24)
                g.add((formal, FB.stageRelation, Literal(relation.removeprefix("present_"))))
        for state in a.get("bearer_context_qualities") or []:
            g.add((formal, FB.bearerState, URIRef(iri(state))))
            # 'basal leaf', 'lateral vein': the class FLOPO or PO has for this part in this position
            # (pattern 18), so that the part is found under its own name and synonyms
            named = position.positioned_parts().get((curie(bearer).replace(":", "_"), curie(state).replace(":", "_")))
            if named:
                g.add((formal, FB.positionedPart, URIRef(iri(named[0]))))
                self.used_terms.add(curie(named[0]))
        scope = a.get("bearer_scope") or {}
        if scope:
            g.add((formal, FB.statedBearer, URIRef(iri(scope["outer_bearer"]))))
            g.add((formal, FB.scope, URIRef(iri(scope["scope_class"]))))
            g.add((formal, FB.scopeText, Literal(scope.get("scope_text", ""))))
            self.used_terms.update({curie(scope["outer_bearer"]), curie(scope["scope_class"])})
        for part in a.get("part_restrictions") or []:
            for value in part.get("qualities") or []:
                g.add((formal, FB.partQuality, URIRef(iri(value))))
                self.used_terms.add(curie(value))
        target = a.get("towards") or {}
        if target:  # "shorter than the corolla tube"
            g.add((formal, FB.towards, URIRef(iri(target["target_term"]))))
            g.add((formal, FB.comparison, Literal(target.get("comparison_text", ""))))
            self.used_terms.add(curie(target["target_term"]))
            if target.get("implied"):  # "paler beneath": the same part at the opposite place (pattern 25)
                g.add((formal, FB.towardsImplied, Literal(True)))
                if target.get("counterpart_position"):
                    g.add((formal, FB.towardsPosition, URIRef(iri(target["counterpart_position"]))))
                    self.used_terms.add(curie(target["counterpart_position"]))
            for prop, field in ((FB.ratioLow, "ratio_low"), (FB.ratioHigh, "ratio_high")):
                number = _number(target.get(field))  # "2-3 times as long as the calyx"
                if number is not None:
                    g.add((formal, prop, number))
        carrier = a.get("carrier") or {}
        if carrier:  # "leaves alternate": the shoot axis has the arrangement of its leaves
            g.add((formal, FB.carrier, URIRef(iri(carrier["carrier_term"]))))
            g.add((formal, FB.carrierKind, Literal(carrier["kind"])))
            self.used_terms.add(curie(carrier["carrier_term"]))
        # Patterns of docs/odp/: the shapes in docs/odp/shapes/ describe these triples.
        whole = a.get("bearer_whole") or {}
        if whole:  # "calyx of male flowers"
            g.add((formal, FB.whole, URIRef(iri(whole["whole_term"]))))
            g.add((formal, FB.wholeText, Literal(whole.get("whole_text", ""))))
            for value in whole.get("qualities") or []:
                g.add((formal, FB.wholeQuality, URIRef(iri(value))))
        condition = a.get("specimen_condition") or {}
        if condition:  # "black when dry"
            g.add((formal, FB.specimenCondition, Literal(condition["condition"])))
            g.add((formal, FB.conditionText, Literal(condition.get("condition_text", ""))))
        word = a.get("count_word") or {}
        if word:  # "seeds numerous": present, and how many as a word
            g.add((formal, FB.countWord, Literal(word["amount"])))
            g.add((formal, FB.countText, Literal(word.get("count_text", ""))))
        count_position = a.get("count_position") or {}
        if count_position:  # "veins 4-6 on each side of the midrib"
            g.add((formal, FB.countPosition, Literal(count_position["kind"])))
            g.add((formal, FB.countPositionText, Literal(count_position.get("position_text", ""))))
            if count_position.get("landmark_term"):
                g.add((formal, FB.countLandmark, URIRef(iri(count_position["landmark_term"]))))
            if count_position.get("per_unit"):  # "5-7 teeth per cm" (pattern 29): the length or area counted on
                g.add((formal, FB.countPerValue, _number(count_position.get("per_value") or 1.0)))
                g.add((formal, FB.countPerUnitSymbol, Literal(
                    count_position["per_unit"] + ("2" if count_position["kind"] == "per_area" else ""))))
        at_least = a.get("maximum_at_least") or {}
        if at_least:  # "to more than 1.5 m" (pattern 19): the largest plants are at least this large
            g.add((formal, FB.maxAtLeast, _number(at_least["value"])))
            if not at_least.get("inclusive", True):
                g.add((formal, FB.maxAtLeastExclusive, Literal(True)))
            uo = unit_uo(at_least["unit"])
            g.add((formal, FB.unit, URIRef(iri(uo)) if uo else Literal(at_least["unit"])))
            g.add((formal, FB.unitSymbol, Literal(at_least["unit"])))
            if uo:
                self.used_terms.add(curie(uo))
        extent = a.get("extent") or {}
        if extent:  # "exserted 5-6 mm" (pattern 20): how far the state reaches
            for prop, field in ((FB.extentLow, "value_low"), (FB.extentHigh, "value_high")):
                number = _number(extent.get(field))
                if number is not None:
                    g.add((formal, prop, number))
            uo = unit_uo(extent["unit"])
            g.add((formal, FB.extentUnit, URIRef(iri(uo)) if uo else Literal(extent["unit"])))
            g.add((formal, FB.extentUnitSymbol, Literal(extent["unit"])))
            if uo:
                self.used_terms.add(curie(uo))
        unit_count = a.get("unit_count") or {}
        if unit_count:  # "5-merous", "3-seriate", "2-pinnate" (patterns 26 to 28): the number beside the value
            g.add((formal, FB.unitCountOf, Literal(unit_count["unit"])))
            for prop, field in ((FB.unitCountLow, "value_low"), (FB.unitCountHigh, "value_high"),
                                (FB.unitCountMinExtreme, "value_min_extreme"), (FB.unitCountMaxExtreme, "value_max_extreme")):
                number = _number(unit_count.get(field))
                if number is not None:
                    g.add((formal, prop, number))
            g.add((formal, FB.unitCountText, Literal(unit_count.get("cue_text", ""))))
        if a.get("presence_variable"):  # "with or without stipules" (pattern 23)
            g.add((formal, FB.presence, Literal("variable")))
            g.add((formal, FB.presenceText, Literal(a["presence_variable"].get("cue_text", ""))))
        if a.get("value_union_scope") == "across_attributes":  # "simple or branched"
            g.add((formal, FB.unionScope, Literal("across_attributes")))
        for operand in a.get("value_operands") or []:
            if (operand.get("frequency_qualifier") or "unspecified") == "unspecified":
                continue  # "dioecious or rarely monoecious": the frequency of one alternative
            node = URIRef(f"{formal}/alternative/{int(operand['operand_index'])}")
            g.add((formal, FB.alternative, node))
            g.add((node, RDF.type, FB.Alternative))
            g.add((node, FB.quality, URIRef(iri(operand["value"]))))
            g.add((node, FB.frequency, Literal(operand["frequency_qualifier"])))
            g.add((node, FB.text, Literal(operand.get("text", ""))))
        for prop, field in ((FB.minExtreme, "value_min_extreme"), (FB.maxExtreme, "value_max_extreme")):
            number = _number(a.get(field))  # "3-8(-11) cm"
            if number is not None:
                g.add((formal, prop, number))
        for prop, field in ((FB.lowExclusive, "value_low_inclusive"), (FB.highExclusive, "value_high_inclusive")):
            if a.get(field) is False:  # "less than 1 mm"
                g.add((formal, prop, Literal(True)))
        for prop, field in ((FB.ratioNumerator, "ratio_numerator"), (FB.ratioDenominator, "ratio_denominator")):
            if a.get(field):  # "2-3 times as long as wide"
                g.add((formal, prop, URIRef(iri(a[field]))))
                self.used_terms.add(curie(a[field]))
        self.used_terms.update(curie(t) for t in _context_terms(a))
        if gate.get("flopo_iri"):
            g.add((formal, FB.flopoClass, URIRef(gate["flopo_iri"])))
            self.used_terms.add(curie(gate["flopo_iri"]))
        if a.get("phenotype_class_iri"):
            g.add((formal, FB.phenotypeClass, URIRef(a["phenotype_class_iri"])))
        g.add((formal, FB.organGroup, FB["organ-" + self.vocab.organ_group(bearer)]))
        g.add((formal, FB.traitGroup, FB["trait-" + self.vocab.trait_group(quality, a.get("pato_id", ""))]))
        g.add((formal, FB.status, Literal(gate.get("status", ""))))
        g.add((formal, FB.negated, Literal(bool(a.get("negated")))))
        for prop, field in ((FB.low, "value_low"), (FB.high, "value_high")):
            number = _number(a.get(field))
            if number is not None:
                g.add((formal, prop, number))
        if a.get("unit"):
            uo = unit_uo(a["unit"])
            g.add((formal, FB.unit, URIRef(iri(uo)) if uo else Literal(a["unit"])))
            if uo:
                self.used_terms.add(curie(uo))
            g.add((formal, FB.unitSymbol, Literal(a["unit"])))
            if a.get("source_unit"):  # "15-30 feet", converted to metres
                g.add((formal, FB.sourceUnit, Literal(a["source_unit"])))
                g.add((formal, FB.unitFactor, Literal(float(a["unit_conversion_factor"]))))
            if uo and not condition and not count_position and (a.get("value_low") is not None or a.get("value_high") is not None):
                # Counts per container or of pairs are other traits than counts of the bare part;
                # a count at each place of a kind ("4-6 on each side") is merged with nothing.
                # So are measurements at a stage or of a state ("calyx 8 mm in fruit", "young leaves").
                context = "|".join(str(a.get(k) or "") for k in ("bearer_container", "bearer_collection_size"))
                context += "|" + ",".join(_context_terms(a))
                key_bearer = bearer if context == "||" else f"{bearer}|{context}"
                self.numeric.setdefault((str(taxon), key_bearer, a["pato_id"]), []).append(
                    {"record": formal, "source": source, "low": a.get("value_low"),
                     "high": a.get("value_high"), "uo": uo,
                     "context": {k: a[k] for k in _MERGE_CONTEXT if a.get(k)}}
                )
        if a.get("value_qualifier") not in (None, "", "exact"):
            g.add((formal, FB.qualifier, Literal(a["value_qualifier"])))
        if a.get("frequency_qualifier") not in (None, "", "unspecified"):
            g.add((formal, FB.frequency, Literal(a["frequency_qualifier"])))
        g.add((formal, FB.text, Literal(a.get("source_text", ""))))
        statement = statements.get(a.get("source_statement_id"))
        if statement:
            g.add((formal, FB.context, Literal(_sentence(text, statement["start"], statement["end"]))))
        g.add((formal, RDFS.label, Literal(self._label(a, bearer, quality))))
        # A union ("shrub or tree") states alternatives itself: it is not compared for conflicts.
        if not relation and a.get("value_operator") != "one_of" and a.get("value_low") is None and a.get("value_high") is None:
            self.facts[str(taxon)].append({
                "record": formal, "source": source, "bearer": curie(bearer), "quality": curie(quality),
                "negated": bool(a.get("negated")), "absence": a.get("negation_scope") == "absence",
                "part_absence": is_absence_of_part(a),  # the part itself is missing: so are its parts
                # a quality stated of a stage or state ("glabrous when young") is not a conflict
                # with another stated without it; like a frequency, it is not compared
                "frequency": a.get("frequency_qualifier") not in (None, "", "unspecified", "always")
                or bool(_context_terms(a)) or bool(a.get("part_restrictions")) or bool(a.get("towards"))
                or bool(condition),
            })
        elif a.get("value_low") is not None or a.get("value_high") is not None:
            self.facts[str(taxon)].append({"record": formal, "source": source, "bearer": curie(bearer),
                                           "quality": "", "negated": False, "absence": False, "frequency": False})

    def _label(self, a: dict, bearer: str, quality: str) -> str:
        parts = a.get("part_restrictions") or []
        if parts and (parts[0].get("qualities") or []):
            # "filaments white at base": the value is stated of a region of the organ; the
            # top-level quality is only its attribute
            value = parts[0]["qualities"][0]
            label = (f"{self.vocab.label(bearer)} "
                     f"{descriptive_word(curie(value), a.get('source_text', '')) or self.vocab.label(value)}")
        elif a.get("towards"):
            target = a["towards"]
            label = (f"{self.vocab.label(bearer)} {target.get('comparison_text') or self.vocab.label(quality)} "
                     f"{self.vocab.label(target['target_term'])}")
        else:
            label = self._plain_label(a, bearer, quality)
        contexts = [p.get("part_text", "") for p in parts]
        contexts += [s.get("stage_text", "") for s in a.get("developmental_stage_contexts") or []]
        contexts += [self.vocab.label(q) for q in a.get("bearer_context_qualities") or []]
        contexts += [(a.get("bearer_whole") or {}).get("whole_text", ""),
                     (a.get("specimen_condition") or {}).get("condition_text", ""),
                     (a.get("count_word") or {}).get("count_text", ""),
                     (a.get("count_position") or {}).get("position_text", "")]
        contexts = [c for c in contexts if c]
        return f"{label} ({', '.join(contexts)})" if contexts else label

    def _plain_label(self, a: dict, bearer: str, quality: str) -> str:
        organ = self.vocab.label(bearer)
        text = a.get("source_text", "")
        if a.get("value_low") is not None or a.get("value_high") is not None:
            low, high = a.get("value_low"), a.get("value_high")
            fmt = lambda v: f"{float(v):g}"  # noqa: E731
            if low is not None and high is not None and float(low) != float(high):
                value = f"{fmt(low)}–{fmt(high)}"
            elif low is None:
                value = f"{'under' if a.get('value_high_inclusive') is False else 'up to'} {fmt(high)}"
            elif high is None:
                value = f"{'over' if a.get('value_low_inclusive') is False else 'at least'} {fmt(low)}"
            else:
                value = fmt(low)
            if a.get("value_min_extreme") is not None:
                value = f"({fmt(a['value_min_extreme'])}–){value}"
            if a.get("value_max_extreme") is not None:
                value = f"{value}(–{fmt(a['value_max_extreme'])})"
            if a.get("ratio_numerator"):
                return (f"{organ} {self.vocab.label(a['ratio_numerator'])} to "
                        f"{self.vocab.label(a['ratio_denominator'])} ratio {value}")
            if unit_uo(a.get("unit", "")) == "UO_0000189":
                what = (f"{organ} pair" if a.get("bearer_collection_size") == 2
                        else f"{organ} group size" if a.get("bearer_collection") else organ)
                where = f" per {self.vocab.label(a['bearer_container'])}" if a.get("bearer_container") else ""
                return f"{what} {value}{where}" if a.get("bearer_collection") and not a.get("bearer_collection_size") else f"{what} count {value}{where}"
            unit = UNIT_LABELS.get(unit_uo(a.get("unit", "")), a.get("unit", ""))
            return f"{organ} {self.vocab.label(a['pato_id'])} {value} {unit}".strip()
        relation = a.get("qualitative_value_relation")
        if relation:
            return (f"{organ} {self.vocab.label(relation['from_value'])} "
                    f"{relation['connector_text'].strip()} {self.vocab.label(relation['to_value'])}")
        if a.get("value_operator") == "one_of" and len(a.get("value_terms") or []) > 1:
            prefix = "not " if a.get("negated") else ""
            return f"{organ} {prefix}" + " or ".join(
                descriptive_word(curie(v), text) or self.vocab.label(v) for v in a["value_terms"])
        if a.get("negated") and a.get("negation_scope") == "absence":
            return f"{organ} absent"
        prefix = "not " if a.get("negated") else ""
        return f"{organ} {prefix}{descriptive_word(curie(quality), text) or self.vocab.label(quality)}"

    # ------------------------------------------------------------------ places
    def ncvc_places(self, cfg: dict, g: Graph) -> int:
        count = 0
        source = URIRef(BASE + "saudi-flora/source/ncvc")
        with cfg["distribution"].open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                taxon = self.taxon(row["taxon"], "ncvc", family=row.get("taxon_family", ""))
                region = row.get("iso_3166_2") or row.get("gaz_admin1_iso_3166_2") or ""
                self._occurrence(
                    g, source, taxon, region, row.get("locality_name", ""), row.get("feature_type", ""),
                    row.get("gaz_lat", ""), row.get("gaz_lon", ""), row.get("basis", ""),
                )
                count += 1
        return count

    def _occurrence(self, g, source, taxon, region, locality, feature, lat, lon, basis, verbatim="") -> None:
        node = URIRef(BASE + "saudi-flora/occurrence/" + _digest(source, taxon, region, locality, verbatim))
        g.add((node, RDF.type, FB.Occurrence))
        g.add((node, FB.taxon, taxon))
        g.add((node, FB.source, source))
        if region in REGIONS:
            g.add((node, FB.region, URIRef(REGION + region)))
        if locality:
            g.add((node, FB.locality, Literal(locality)))
        if verbatim and verbatim != locality:
            g.add((node, FB.verbatimLocality, Literal(verbatim)))
        if feature:
            g.add((node, FB.featureType, Literal(feature)))
        if basis:
            g.add((node, FB.basis, Literal(basis)))
        if lat and lon:
            g.add((node, FB.lat, Literal(float(lat), datatype=XSD.decimal)))
            g.add((node, FB.lon, Literal(float(lon), datatype=XSD.decimal)))
            g.add((node, GEO.asWKT, Literal(f"POINT ({float(lon)} {float(lat)})", datatype=GEO.wktLiteral)))

    def ncvc_extras(self, cfg: dict, g: Graph) -> int:
        """Growth/cultivation table cells, vernacular names, native range and abundance."""

        source = URIRef(BASE + "saudi-flora/source/ncvc")
        count = 0
        with cfg["growth"].open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                taxon = self.taxon(row["taxon"], "ncvc")
                node = URIRef(BASE + "saudi-flora/growth/" + _digest("ncvc", row["source_id"], row["table"], row["trait"]))
                g.add((node, RDF.type, FB.GrowthTrait))
                g.add((node, FB.taxon, taxon))
                g.add((node, FB.source, source))
                g.add((node, FB.trait, Literal(row["trait"])))
                g.add((node, RDFS.label, Literal(GROWTH_LABELS.get(row["trait"], row["trait"].replace("_", " ")))))
                g.add((node, FB.value, Literal(row["value_en"])))
                if row.get("value_ar"):
                    g.add((node, FB.value, Literal(row["value_ar"], lang="ar")))
                for prop, field in ((FB.low, "low"), (FB.high, "high")):
                    number = _number(row.get(field))
                    if number is not None:
                        g.add((node, prop, number))
                if row.get("unit"):
                    g.add((node, FB.unit, Literal(row["unit"])))
                for month in filter(None, (row.get("months") or "").split("|")):
                    g.add((node, FB.month, Literal(int(month))))
                if row.get("ontology_hint"):
                    g.add((node, FB.ontologyHint, Literal(row["ontology_hint"])))
                count += 1
        with cfg["taxa"].open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                taxon = self.taxon(row["scientific_name"], "ncvc", page=row.get("pdf_page", ""))
                info = self.taxa[str(taxon)]["extra"]
                for name in filter(None, (row.get("arabic_names") or "").split("|")):
                    info["vernacular_ar"].add(name)
                if row.get("native_range_en"):
                    info["native_range"].add(row["native_range_en"])
                if row.get("abundance_en"):
                    info["abundance"].add(("ncvc", row["abundance_en"]))
        return count

    def collenette_extras(self, cfg: dict, g: Graph, key: str = "collenette") -> int:
        """Localities, elevation, abundance, habitat and flowering from the LLM transcription."""

        raw_path = cfg.get("raw_jsonl")
        if not raw_path or not raw_path.exists():
            return 0
        source = URIRef(BASE + "saudi-flora/source/" + key)
        gazetteer = _gazetteer()
        latest = {}
        for line in raw_path.open(encoding="utf-8"):
            if not line.strip():
                continue
            row = json.loads(line)
            if "error" not in row and row.get("source_id"):
                latest[row["source_id"]] = row
        count = 0
        for raw in latest.values():
            taxon = self.taxon(raw.get("taxon", ""), key, family=raw.get("family", ""))
            info = self.taxa[str(taxon)]["extra"]
            if raw.get("abundance_en"):
                info["abundance"].add((key, raw["abundance_en"]))
            if raw.get("habitat_en"):
                info["habitat"].add((key, raw["habitat_en"]))
            elevation = raw.get("elevation") or {}
            if elevation.get("low") or elevation.get("high"):
                low = elevation.get("low") if elevation.get("low") is not None else elevation.get("high")
                high = elevation.get("high") if elevation.get("high") is not None else elevation.get("low")
                unit_str = str(elevation.get("unit") or ("ft" if key == "collenette" else "m")).lower()
                scale = 0.3048 if unit_str in {"ft", "feet", "foot"} else 1.0
                try:
                    metres = [round(float(v) * scale) for v in (low, high)]
                    info["elevation_m"].update(metres)
                except (TypeError, ValueError):
                    pass
            for month in raw.get("flowering_months") or []:
                if isinstance(month, int) and 1 <= month <= 12:
                    node = URIRef(BASE + "saudi-flora/growth/" + _digest(key, raw["source_id"], "flowering"))
                    g.add((node, RDF.type, FB.GrowthTrait))
                    g.add((node, FB.taxon, taxon))
                    g.add((node, FB.source, source))
                    g.add((node, FB.trait, Literal("flowering")))
                    g.add((node, RDFS.label, Literal("Flowering time")))
                    g.add((node, FB.value, Literal(raw.get("flowering_text") or "")))
                    g.add((node, FB.month, Literal(month)))
            for loc in raw.get("localities") or []:
                name = loc.get("name_en", "")
                hit = gazetteer.get(name.lower())
                region = loc.get("region_iso_3166_2") or (hit or {}).get("region", "")
                self._occurrence(
                    g, source, taxon, region, name, loc.get("feature_type", ""),
                    (hit or {}).get("lat", ""), (hit or {}).get("lon", ""),
                    loc.get("region_basis", ""), verbatim=loc.get("verbatim", ""),
                )
                count += 1
        return count


    # ------------------------------------------------------------------ contradictions
    def conflicts_graph(self) -> tuple[Graph, Counter]:
        """Pairs of records of one taxon that cannot both hold of one plant.

        Three kinds: values declared mutually exclusive in ``exclusive_values.tsv`` (a herb is
        not a shrub), a statement and its negation (flower odorous / flower not odorous), and an
        absent part that other records describe (leafless / leaves 2 cm long). Records that state
        alternatives themselves (a qualitative relation "shrub or small tree") or carry a frequency
        qualifier ("sometimes spiny") are not compared.  A taxon is a class of plants, so two
        sources may each be right about different plants: a conflict is flagged for review, it is
        not an inconsistency.  For each exclusive pair the graph also carries the OWL axiom
        DisjointClasses(E and has_quality some A, E and has_quality some B): one plant part
        cannot have both values.
        """

        g, counts = Graph(), Counter()
        pairs: list[tuple[str, str, str, str, str]] = []
        with EXCLUSIVE.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                pairs.append((curie(row["value_a"]), curie(row["value_b"]), row["bearer"], row["group"], row["note"]))

        def ancestors(q: str) -> set[str]:
            return set(self.vocab._ancestors(self.vocab.pato, q, part_of=False)) | {q}

        wholes: dict[str, set[str]] = {}

        def whole_of(part: str) -> set[str]:
            """The Plant Ontology classes the part is a kind of or a part of."""
            if part not in wholes:
                wholes[part] = set(self.vocab._ancestors(self.vocab.po, part, part_of=True)) - {part}
            return wholes[part]

        has_quality = URIRef(iri("RO_0000053"))
        for a_id, b_id, bearer, group, note in pairs:
            if bearer == "*":
                continue
            axiom = BNode()
            members = []
            for value in (a_id, b_id):
                cls = BNode()
                restriction = BNode()
                g.add((restriction, RDF.type, OWL.Restriction))
                g.add((restriction, OWL.onProperty, has_quality))
                g.add((restriction, OWL.someValuesFrom, URIRef(iri(value))))
                g.add((cls, RDF.type, OWL.Class))
                intersection = BNode()
                Collection(g, intersection, [URIRef(iri(bearer)), restriction])
                g.add((cls, OWL.intersectionOf, intersection))
                members.append(cls)
            g.add((axiom, RDF.type, OWL.AllDisjointClasses))
            member_list = BNode()
            Collection(g, member_list, members)
            g.add((axiom, OWL.members, member_list))
            g.add((axiom, RDFS.comment, Literal(note)))

        for taxon, facts in sorted(self.facts.items()):
            label = self.taxa.get(taxon, {}).get("label", "")
            if len(label.replace("Unidentified entry:", "").split()) < 2:
                continue  # "Euphorbia sp." entries pool several species
            qualitative = [f for f in facts if f["quality"] and not f["frequency"]]
            found: set[tuple] = set()

            def add(kind: str, first: dict, second: dict, note: str) -> None:
                key = (kind, *sorted((str(first["record"]), str(second["record"]))))
                if key in found or first["record"] == second["record"]:
                    return
                found.add(key)
                node = URIRef(BASE + "saudi-flora/conflict/" + _digest(*key))
                g.add((node, RDF.type, FB.Conflict))
                g.add((node, FB.taxon, URIRef(taxon)))
                g.add((node, FB.kind, Literal(kind)))
                g.add((node, RDFS.comment, Literal(note)))
                g.add((node, FB.member, first["record"]))
                g.add((node, FB.member, second["record"]))
                g.add((node, FB.betweenSources, Literal(first["source"] != second["source"])))
                counts[kind] += 1

            positive = [f for f in qualitative if not f["negated"]]
            for i, x in enumerate(positive):
                for y in positive[i + 1:]:
                    if x["bearer"] != y["bearer"]:
                        continue
                    ax, ay = ancestors(x["quality"]), ancestors(y["quality"])
                    for a_id, b_id, bearer, group, note in pairs:
                        if bearer not in ("*", x["bearer"].replace(":", "_")):
                            continue
                        if (a_id in ax and b_id in ay) or (b_id in ax and a_id in ay):
                            add("exclusive values", x, y, f"{group}: {note}")
                            break
            for neg in (f for f in qualitative if f["negated"]):
                if neg["absence"]:
                    for other in facts:
                        if other["negated"]:
                            continue
                        if other["bearer"] == neg["bearer"]:
                            add("absent part described", neg, other,
                                f"the part {self.vocab.label(neg['bearer'])} is stated absent, yet described")
                        elif neg.get("part_absence") and neg["bearer"] in whole_of(other["bearer"]):
                            # not (has part some (part of some X)): no part of X either
                            add("absent part described", neg, other,
                                f"the part {self.vocab.label(neg['bearer'])} is stated absent, yet its part "
                                f"{self.vocab.label(other['bearer'])} is described")
                    continue
                for other in positive:
                    if other["bearer"] == neg["bearer"] and neg["quality"] in ancestors(other["quality"]):
                        add("negation", neg, other, "a statement and its negation")
        return g, counts

    # ------------------------------------------------------------------ merged numeric ranges
    def merged_graph(self) -> Graph:
        """One range per taxon, plant part and attribute over all sources' numeric values.

        Each source value lies in the merged range, so every source claim entails the merged
        class: ``taxon SubClassOf has_phenotype some (bearer and has_quality some (attribute and
        has_magnitude some xsd:decimal[>= low, <= high] and has_value_unit some UO))``.  A missing
        lower bound ("up to 1 m") leaves the merged range open below.
        """

        g = Graph()
        nodes = _Nodes()
        attributes = _load_attributes(Path("config/pato_lexicon.tsv"))
        for (taxon_iri, key_bearer, attribute), members in sorted(self.numeric.items()):
            if len(members) < 2:
                continue
            bearer = key_bearer.partition("|")[0]
            units = Counter(m["uo"] for m in members)
            uo = units.most_common(1)[0][0]
            factor = {m["uo"]: UNIT_FACTOR[m["uo"]] / UNIT_FACTOR[uo] for m in members}
            lows = [None if m["low"] is None else float(m["low"]) * factor[m["uo"]] for m in members]
            highs = [None if m["high"] is None else float(m["high"]) * factor[m["uo"]] for m in members]
            low = None if any(v is None for v in lows) else round(min(lows), 6)
            high = None if any(v is None for v in highs) else round(max(highs), 6)
            if low is None and high is None:
                continue
            assertion = {
                "po_id": bearer, "pato_id": attribute, "value_terms": [], "value_operator": "atomic",
                "value_low": low, "value_high": high, "value_low_inclusive": True,
                "value_high_inclusive": True, "unit": UNIT_LABELS[uo], "negated": False,
            }
            # the members share the context (it is part of the key): container, pair size,
            # stage, state of the bearer, qualified whole
            assertion.update(members[0]["context"])
            fac = URIRef(annotation_class_iri(assertion))
            expression, _numeric, _seasonal, _disjunctive = _phenotype_expression(g, nodes, assertion, attributes)
            g.add((fac, RDF.type, OWL.Class))
            g.add((fac, OWL.equivalentClass, expression))
            taxon = URIRef(taxon_iri)
            g.add((taxon, RDF.type, OWL.Class))
            g.add((taxon, RDFS.subClassOf, _some(g, nodes, HAS_PHENOTYPE, fac)))
            node = URIRef(BASE + "saudi-flora/merged/" + _digest(taxon_iri, key_bearer, attribute))
            g.add((node, RDF.type, FB.MergedTrait))
            g.add((node, FB.taxon, taxon))
            g.add((node, FB.bearer, URIRef(iri(bearer))))
            g.add((node, FB.attribute, URIRef(iri(attribute))))
            g.add((node, FB.phenotypeClass, fac))
            g.add((node, FB.unit, URIRef(iri(uo))))
            g.add((node, FB.unitSymbol, Literal(UNIT_LABELS[uo])))
            for prop, value in ((FB.low, low), (FB.high, high)):
                if value is not None:
                    g.add((node, prop, Literal(value, datatype=XSD.decimal)))
            fmt = lambda v: f"{v:g}"  # noqa: E731
            shown = (f"{fmt(low)}–{fmt(high)}" if low is not None and high is not None and low != high
                     else f"up to {fmt(high)}" if low is None else f"at least {fmt(low)}" if high is None else fmt(low))
            label = f"{self.vocab.label(bearer)} {self.vocab.label(attribute)} {shown} {UNIT_LABELS[uo]}"
            g.add((node, RDFS.label, Literal(label)))
            for member in members:
                g.add((node, FB.member, member["record"]))
                g.add((node, URIRef("http://www.w3.org/ns/prov#wasDerivedFrom"), member["record"]))
            g.add((node, FB.sourceCount, Literal(len({str(m["source"]) for m in members}))))
            self.used_terms.update({curie(bearer), curie(attribute), curie(uo)})
        return g

    # ------------------------------------------------------------------ shared graphs
    def taxa_graph(self) -> Graph:
        g = Graph()
        for taxon_iri, info in self.taxa.items():
            t = URIRef(taxon_iri)
            g.add((t, RDF.type, FB.Taxon))
            g.add((t, RDFS.label, Literal(info["label"])))
            if info["authorship"]:
                g.add((t, FB.authorship, Literal(info["authorship"])))
            if info["family"]:
                g.add((t, FB.family, Literal(info["family"])))
            if info["order"]:
                g.add((t, FB.order, Literal(info["order"])))
            if info["wfo"]:
                g.add((t, FB.wfo, Literal(info["wfo"])))
                g.add((t, SKOS.exactMatch, URIRef("https://list.worldfloraonline.org/" + info["wfo"])))
            if info.get("ipni"):
                g.add((t, FB.ipni, Literal(info["ipni"])))
                g.add((t, SKOS.exactMatch, URIRef("https://www.ipni.org/n/" + info["ipni"])))
                g.add((t, SKOS.exactMatch, URIRef("https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:" + info["ipni"])))
            for former in sorted(info.get("replaces", ())):
                g.add((t, DCTERMS.replaces, URIRef(former)))
            for (source, name), entry in info["names"].items():
                node = URIRef(taxon_iri.replace("/taxon/", "/taxon-name/", 1) + "/" + source + "/" + _digest(name)[:8])
                g.add((t, FB.printedName, node))
                g.add((node, FB.name, Literal(name)))
                g.add((node, FB.source, URIRef(BASE + "saudi-flora/source/" + source)))
                if entry["status"]:
                    g.add((node, FB.nameStatus, Literal(entry["status"])))
                if entry.get("ipni_name"):
                    g.add((node, FB.ipni, Literal(entry["ipni_name"])))
                if entry.get("standard_name"):
                    g.add((node, FB.standardName, Literal(entry["standard_name"])))
                for page in sorted(entry["pages"], key=lambda p: int(p) if p.isdigit() else 0):
                    g.add((node, FB.page, Literal(page)))
            extra = info["extra"]
            for name in extra.get("vernacular_ar", ()):
                g.add((t, FB.vernacularName, Literal(name, lang="ar")))
            for text in extra.get("native_range", ()):
                g.add((t, FB.nativeRange, Literal(text)))
            for prop, key in ((FB.abundance, "abundance"), (FB.habitat, "habitat")):
                for source, text in extra.get(key, ()):
                    node = URIRef(f"{taxon_iri}/{key}/{source}/{_digest(text)[:8]}")
                    g.add((t, prop, node))
                    g.add((node, RDFS.label, Literal(text)))
                    g.add((node, FB.source, URIRef(BASE + "saudi-flora/source/" + source)))
            metres = extra.get("elevation_m")
            if metres:
                g.add((t, FB.elevationMin, Literal(min(metres))))
                g.add((t, FB.elevationMax, Literal(max(metres))))
        return g

    def vocab_graph(self) -> Graph:
        g = Graph()
        for term in sorted(self.used_terms):
            if not term or ":" not in term:
                continue
            node = URIRef(iri(term))
            if term.startswith("UO:"):
                local = term.replace(":", "_")
                g.add((node, RDFS.label, Literal(UO_NAMES.get(local, term))))
                g.add((node, FB.symbol, Literal(UNIT_LABELS.get(local, ""))))
                g.add((node, FB.curie, Literal(term)))
                continue
            g.add((node, RDFS.label, Literal(self.vocab.label(term))))
            for name in self.vocab.other_names(term):  # for the search by label or synonym
                g.add((node, SKOS.altLabel, Literal(name)))
            g.add((node, FB.curie, Literal(term)))
            if term.startswith("PO:") or self.vocab.organ_group(term) != "other" and term.startswith("FLOPO:"):
                g.add((node, FB.organGroup, FB["organ-" + self.vocab.organ_group(term)]))
            if term.startswith(("PATO:", "FLOPO:098")):
                g.add((node, FB.traitGroup, FB["trait-" + self.vocab.trait_group(term)]))
        g.add((EVIDENCE, RDFS.label, Literal("author statement used in automatic assertion")))
        g.add((EVIDENCE, FB.curie, Literal("ECO:0007319")))
        for order, (key, label, _roots) in enumerate([*ORGAN_GROUPS, ("other", "Other parts", [])]):
            g.add((FB["organ-" + key], RDF.type, FB.OrganGroup))
            g.add((FB["organ-" + key], RDFS.label, Literal(label)))
            g.add((FB["organ-" + key], FB.order, Literal(order)))
        for order, (key, label, _roots) in enumerate([*TRAIT_GROUPS, ("other", "Other qualities", [])]):
            g.add((FB["trait-" + key], RDF.type, FB.TraitGroup))
            g.add((FB["trait-" + key], RDFS.label, Literal(label)))
            g.add((FB["trait-" + key], FB.order, Literal(order)))
        for code, name in REGIONS.items():
            g.add((URIRef(REGION + code), RDF.type, FB.Region))
            g.add((URIRef(REGION + code), RDFS.label, Literal(name)))
            g.add((URIRef(REGION + code), SKOS.notation, Literal(code)))
        for key, cfg in SOURCES.items():
            if key not in {"ncvc", "collenette"} and key not in self.summary and not cfg["corpus"].exists():
                continue
            node = URIRef(BASE + "saudi-flora/source/" + key)
            g.add((node, RDF.type, FB.Source))
            g.add((node, DCTERMS.title, Literal(cfg["title"])))
            g.add((node, RDFS.label, Literal(cfg["short"])))
        return g

    # ------------------------------------------------------------------ main
    def build(self, sources: list[str], rebuild_assertions: bool = False) -> dict:
        rdf = self.out / "rdf"
        rdf.mkdir(parents=True, exist_ok=True)
        names = []
        for key in sources:
            cfg = SOURCES[key]
            for line in cfg["corpus"].open(encoding="utf-8"):
                names.append(json.loads(line)["taxon"])
            if key == "ncvc":
                with cfg["distribution"].open(encoding="utf-8") as handle:
                    names += [r["taxon"] for r in csv.DictReader(handle, delimiter="\t")]
                with cfg["growth"].open(encoding="utf-8") as handle:
                    names += [r["taxon"] for r in csv.DictReader(handle, delimiter="\t")]
                with cfg["taxa"].open(encoding="utf-8") as handle:
                    names += [r["scientific_name"] for r in csv.DictReader(handle, delimiter="\t")]
            if key != "ncvc" and cfg.get("raw_jsonl") and cfg["raw_jsonl"].exists():
                names += [json.loads(line)["taxon"] for line in cfg["raw_jsonl"].open(encoding="utf-8") if line.strip() and "error" not in json.loads(line)]
        self.resolve_names(sorted(set(names)))

        files = {}
        for key in sources:
            cfg = SOURCES[key]
            # Shared taxon IRIs: the assertion module uses record["taxon_iri"] as the taxon class.
            tagged = rdf / f"{key}-corpus-tagged.jsonl"
            # Streamed through a temporary file: eFlora of China's corpus is 2.4 GB, and holding it
            # in memory three times over (lines, joined text, old file) raised MemoryError.
            fresh = tagged.with_name(tagged.name + ".new")
            with cfg["corpus"].open(encoding="utf-8") as src, fresh.open("w", encoding="utf-8") as dst:
                for line in src:
                    record = json.loads(line)
                    if self.is_copy(key, record) or self._misfiled(key, record):
                        continue
                    record["taxon_iri"] = str(self.taxon(
                        record["taxon"], key,
                        bryophyte=self._plant_group(record.get("taxon_family", ""), record.get("text", ""))))
                    dst.write(json.dumps(record, ensure_ascii=False) + "\n")
            # Rewrite only on change: the assertion module (minutes to build) follows its mtime.
            if tagged.exists() and filecmp.cmp(fresh, tagged, shallow=False):
                fresh.unlink()
            else:
                fresh.replace(tagged)
            assertions = rdf / f"{key}-assertions.ttl"
            if rebuild_assertions or not assertions.exists() or assertions.stat().st_mtime < tagged.stat().st_mtime:
                # Annotation classes are linked by IRI only; their definitions are in the shared
                # annotation-classes graph below, once each (embedded per flora, a class used by
                # 36 floras was defined 36 times).
                # N-Triples (valid Turtle, so the .ttl name stays): rdflib's Turtle writer is
                # superlinear and took 21 min for 283 treatments against 5 s for N-Triples; it never
                # finished eFlora of China (34k).
                build_assertion_ontology(
                    tagged, assertions, version="saudi-flora", output_format="nt",
                    embed_annotation_classes=False,
                )
            files[f"{key}/assertions"] = assertions

            index = _NTriplesSink(rdf / f"{key}-index.nt")
            places = _NTriplesSink(rdf / f"{key}-places.nt")
            counts = self.index_corpus(key, cfg["corpus"], index)
            if key == "ncvc":
                counts["occurrences"] = self.ncvc_places(cfg, places)
                counts["growth_traits"] = self.ncvc_extras(cfg, index)
            else:
                counts["occurrences"] = self.collenette_extras(cfg, places, key=key)
            if cfg.get("snapshot"):
                # The dispositions belong to the run that is rewriting the corpus, not to the snapshot
                # indexed here (WFO, 28 Nov 2026: 4.66M statements of the full run against the 343
                # assertions of the 15-record snapshot). Count the snapshot's own statements.
                counts["phenotype_rows"] = counts["assertions"] + counts["pending"]
                counts["rows_formalized"] = counts["assertions"]
            else:
                counts.update(_disposition_counts(cfg["dispositions"]))
            for name, sink in ((f"{key}/index", index), (f"{key}/places", places)):
                files[name] = sink.close()
            self.summary[key] = dict(counts)
        # One definition per annotation class: negation as ObjectComplementOf, numeric values as
        # xsd:decimal ranges with UO units (flopo2.owl.assertions.build_annotation_class_module).
        tagged_all = [rdf / f"{key}-corpus-tagged.jsonl" for key in sources if (rdf / f"{key}-corpus-tagged.jsonl").exists()]
        classes = rdf / "annotation-classes.nt"
        if rebuild_assertions or not classes.exists() or any(
            t.stat().st_mtime > classes.stat().st_mtime for t in tagged_all
        ):
            build_annotation_class_module(tagged_all, classes)
        files["annotation-classes"] = classes
        merged = self.merged_graph()
        self.summary["merged_ranges"] = len(set(merged.subjects(RDF.type, FB.MergedTrait)))
        conflicts, conflict_counts = self.conflicts_graph()
        self.summary["conflicts"] = dict(conflict_counts)
        for name, graph in (("merged", merged), ("conflicts", conflicts), ("taxa", self.taxa_graph()),
                            ("vocab", self.vocab_graph())):
            path = rdf / f"{name}.nt"
            graph.serialize(path, format="nt", encoding="utf-8")
            files[name] = path
        manifest = {name: {"graph": GRAPH + name, "file": str(path)} for name, path in files.items()}
        (self.out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
        self.summary["taxa"] = {
            "taxa": len(self.taxa),
            "with_wfo": sum(bool(i["wfo"]) for i in self.taxa.values()),
            "with_ipni": sum(bool(i.get("ipni")) for i in self.taxa.values()),
            "families": len({i["family"] for i in self.taxa.values() if i["family"]}),
            "per_source": {
                key: sum(any(s == key for s, _ in i["names"]) for i in self.taxa.values()) for key in sources
            },
            "in_all_sources": sum(len({s for s, _ in i["names"]}) == len(sources) for i in self.taxa.values()),
        }
        (self.out / "summary.json").write_text(json.dumps(self.summary, indent=1) + "\n")
        return self.summary


# ---------------------------------------------------------------------------------------------
# Traits stated for a genus or a family (user request of 2026-11-30): a flora that describes a genus
# or a family states its traits once, for all its species ("ovary inferior" in the description of the
# family). A species of that flora is linked to such a record with fb:inherits when the flora states
# nothing of that trait for the species itself; the genus comes before the family. Only within the
# flora: a family description is regional (Flora Zimbabwe's Gesneriaceae have a superior ovary,
# Caribbean Gesneria an inferior one). The records stay those of the genus or the family (their
# fb:taxon), so counts, contradictions and identification use only what a flora states of a species.

# A flora whose genus descriptions are published as a source of their own; that source states the rank
# "species" for every description, which are all genera.
INHERIT_FROM = {"fdac": ("fdac-genera",)}
GENUS_SOURCES = {"fdac-genera"}
OLD_FAMILY_NAMES = {"Compositae", "Gramineae", "Leguminosae", "Palmae", "Cruciferae", "Labiatae", "Umbelliferae", "Guttiferae"}
_AUTHOR_PARTICLES = {"de", "van", "von", "ex", "et", "du", "f.", "d'", "la", "le", "der", "den", "auct.", "hort."}
_INFRAGENERIC = {"sect.", "subg.", "subgen.", "ser.", "subsect.", "tribe", "trib."}


def taxon_rank(name: str, stated: str = "") -> tuple[str, str]:
    """('family'|'genus'|'species'|'', the genus or family name) of a printed name with its author."""

    words = name.replace("\u00d7", " \u00d7 ").split()
    if not words or not words[0][:1].isupper():
        return "", ""
    first = words[0]
    if first.endswith("aceae") or first in OLD_FAMILY_NAMES:
        return ("family", first) if len(words) == 1 or not words[1][:1].islower() or words[1] in _AUTHOR_PARTICLES else ("", "")
    if len(words) == 1:
        return ("genus", first)
    second = words[1]
    if second in _INFRAGENERIC:
        return "", ""
    if second == "\u00d7" or (second[:1].islower() and second not in _AUTHOR_PARTICLES):
        return "species", first
    # A capital second word is an author ("Celtis L.") or an old capitalised epithet ("Manilkara
    # Welwitschii", Flora Gabon): the flora's stated rank decides, a genus only when it says so.
    return ("genus", first) if (stated or "").lower() == "genus" else ("species", first)


class _TraitKeys:
    """What a record states a trait of: the part (with its position, its whole and its carrier) and the
    attribute (shape, length, ovary position)."""

    def __init__(self) -> None:
        from flopo2.verify.data_model import _load_attribute_ids, nearest_shared_attribute

        self._ids = _load_attribute_ids(Path("config/pato_lexicon.tsv"))
        self._nearest = nearest_shared_attribute
        self._cache: dict[str, str] = {}

    def attribute(self, a: dict) -> str:
        if a.get("value_terms") or a.get("qualitative_value_relation"):
            return a.get("pato_id") or ""
        quality = a.get("pato_id") or ""
        if quality not in self._cache:
            self._cache[quality] = self._nearest([quality], self._ids) or quality
        return self._cache[quality]

    def __call__(self, a: dict) -> tuple:
        return (
            a.get("po_id"), self.attribute(a),
            tuple(sorted(a.get("bearer_context_qualities") or [])),
            (a.get("bearer_whole") or {}).get("whole_term", ""),
            (a.get("carrier") or {}).get("carrier_term", ""),
        )


def _disposition_counts(path: Path) -> Counter:
    """Phenotype rows the transcription produced vs. rows that became formal assertions."""

    counts: Counter = Counter()
    if not path.exists():
        return counts
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            counts["phenotype_rows"] += 1
            if row["status"] in {"accepted", "review", "held", "blocked"}:
                counts["rows_formalized"] += 1
    return counts


# A flora's "long", "small", "narrow" names a PATO comparative quality ("increased length", "decreased
# size"): the PATO class is kept, but a record is labelled with the descriptive word of the source
# (the first of these that the source text uses, else the first).  The same applies to PATO classes
# whose label is not the botanical word: PATO:0001891 is the solid egg shape that pato-ontology/pato#627
# relabels "ovoid", a botanical ellipsoid is prolate, and botanical pubescence is "pubescent hair".
DESCRIPTIVE_WORDS = {
    "PATO:0000573": ("long", "elongated", "elongate"),
    "PATO:0000574": ("short",),
    "PATO:0000586": ("large", "big", "huge", "great"),
    "PATO:0000587": ("small", "tiny", "minute", "little", "dwarf"),
    "PATO:0000600": ("wide", "broad"),
    "PATO:0000599": ("narrow",),
    "PATO:0000570": ("tall", "high"),
    "PATO:0000569": ("low", "short", "dwarf"),
    "PATO:0000591": ("thick", "stout", "thickened"),
    "PATO:0000592": ("thin", "slender"),
    "PATO:0001714": ("wide", "broad"),
    "PATO:0001715": ("narrow",),
    "PATO:0000470": ("many", "numerous", "abundant"),
    "PATO:0001997": ("few", "sparse"),
    "PATO:0000374": ("distant", "far apart"),
    "PATO:0000375": ("close", "crowded"),
    "PATO:0001891": ("ovoid", "egg-shaped"),
    "PATO:0001866": ("ellipsoid", "ellipsoidal", "prolate"),
    "PATO:0000947": ("elliptic", "elliptical", "oval"),
    "PATO:0001320": ("pubescent", "downy"),
}


_MERGE_CONTEXT = ("bearer_container", "bearer_collection_size", "developmental_stage_contexts",
                  "developmental_stage_operator", "bearer_context_qualities", "bearer_whole")


def _context_terms(a: dict) -> list[str]:
    """Stage and bearer-state terms of an assertion (docs/annotation-context-patterns.md)."""

    whole = a.get("bearer_whole") or {}
    return [str(s["stage_term"]) for s in a.get("developmental_stage_contexts") or []] + [
        str(q) for q in a.get("bearer_context_qualities") or []
    ] + ([str(whole["whole_term"]), *map(str, whole.get("qualities") or [])] if whole else [])


def descriptive_word(quality: str, text: str) -> str:
    words = DESCRIPTIVE_WORDS.get(quality)
    if not words:
        return ""
    return next((w for w in words if re.search(rf"(?<!\w){re.escape(w)}(?![^\W-])", text, re.I)), words[0])


_CLAUSE_END = re.compile(r";|\.(?!\d)")  # a decimal point ("10.5 mm") ends no clause


def _sentence(text: str, start: int, end: int) -> str:
    breaks = [m.start() for m in _CLAUSE_END.finditer(text)]
    left = max([b for b in breaks if b < start], default=-1) + 1
    right = min([b for b in breaks if b >= end], default=len(text) - 1) + 1
    return text[left:right].strip()


def _gazetteer() -> dict[str, dict]:
    """English place name -> region and point, from the NCVC gazetteer (GeoNames/Wikidata)."""

    out: dict[str, dict] = {}
    path = Path("local-corpora/saudi-ncvc-guide/gazetteer.tsv")
    if not path.exists():
        return out
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            names = {row.get("name_en_canonical", ""), row.get("name_en", "")}
            for name in filter(None, names):
                if row.get("lat") and row.get("lon"):
                    out.setdefault(
                        name.lower(),
                        {"lat": row["lat"], "lon": row["lon"], "region": row.get("admin1_iso_3166_2", "")},
                    )
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", nargs="+", default=list(SOURCES))
    parser.add_argument("--rebuild-assertions", action="store_true")
    parser.add_argument("--include-unfinished", action="store_true",
                        help="also build sources whose full flora run has not completed")
    args = parser.parse_args(argv)
    available = [s for s in args.sources if SOURCES[s]["corpus"].exists()]
    unfinished = [] if args.include_unfinished else _unfinished_flora_runs(available)
    for key in unfinished:
        # Keep the state the atlas built last time: the tagged copy it saved (a JSONL corpus with
        # taxon_iri added), not the live corpus the run is rewriting.
        snapshot = RDF_DIR / f"{key}-corpus-tagged.jsonl"
        if snapshot.exists():
            SOURCES[key] = {**SOURCES[key], "corpus": snapshot, "snapshot": True}
            print(f"{key}: full run unfinished; using the previous atlas snapshot {snapshot}", file=sys.stderr)
        else:
            available.remove(key)
            print(f"{key}: full run unfinished and no previous snapshot; left out", file=sys.stderr)
    print(json.dumps(Builder().build(available, args.rebuild_assertions), indent=1))


RUN_LOGS = Path("local-corpora/run-logs")
RDF_DIR = OUT / "rdf"


def _unfinished_flora_runs(sources: list[str]) -> list[str]:
    """Sources the full flora run (tools/run_floras_full.sh) has started but not completed.

    Their annotated corpus is a partial snapshot that the run keeps rewriting, and building its
    assertion module takes long (eFlora of China), so the atlas keeps the snapshot of their
    earlier state until the run marks them done. Sources the run has not touched keep their
    pilot corpus.
    """

    return [s for s in sources if (RUN_LOGS / f"{s}.log").exists() and not (RUN_LOGS / "done" / s).exists()]


if __name__ == "__main__":
    main()
