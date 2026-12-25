"""NCVC Saudi guide EQ phenotype classes (staged module, 2026-09-18)."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from rdflib import DCTERMS, OWL, RDF, RDFS, Graph, Literal, URIRef
from rdflib.collection import Collection
from rdflib.compare import isomorphic

from flopo2.owl.build import _definition
from tools.build_flopo_ncvc_eq_extension import (
    ABNORMAL_PATO,
    HAS_PART,
    HAS_QUALITY,
    HOMONYM_PATO,
    IAO_DEFINITION,
    ID_BLOCK,
    OBO,
    PART_OF,
    QUALITY_ROOT,
    ROOT_CLASS,
    blocked_qualities,
    build_module,
    other_block_numbers,
    propose,
    registry_index,
)
from tools.update_flopo_ncvc_eq_release import (
    BEGIN_MARKER,
    END_MARKER,
    _allocations,
    _without_generated_block,
    module_fragment,
)


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "curation" / "ncvc_saudi_eq_classes_20260918.tsv"
REGISTRY = ROOT / "config" / "flopo_ncvc_eq_id_registry.tsv"
FLOPO_REGISTRY = ROOT / "config" / "flopo_id_registry.tsv"
COMBINATIONS = ROOT / "config" / "valid_combinations.tsv"
MODULE_PATH = ROOT / "ontology" / "flopo-ncvc-eq-extension.ttl"
DATE = "2026-09-18"


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


@pytest.fixture(scope="module")
def spec() -> list[dict[str, str]]:
    return _rows(SPEC)


@pytest.fixture(scope="module")
def module() -> Graph:
    return Graph().parse(MODULE_PATH.as_posix(), format="turtle")


def test_every_accepted_row_is_an_allowed_pair_with_canonical_label_and_definition(spec):
    allowed = {
        (row["po_id"], row["pato_id"])
        for row in _rows(COMBINATIONS)
        if row["status"] == "allowed"
    }
    accepted = [row for row in spec if row["decision"] == "accept"]
    assert accepted
    for row in accepted:
        assert (row["po_id"], row["pato_id"]) in allowed
        assert row["pato_id"].startswith("PATO_")
        assert row["signature"] == f"EQ|{row['po_id']}|{row['pato_id']}"
        assert row["label"] == f"{row['po_label']} {row['pato_label']}"
        assert row["definition"] == _definition(row["po_label"], row["pato_label"])


def test_screen_excludes_homonyms_abnormal_senses_and_live_duplicates(spec):
    live, _labels, _numbers = registry_index(FLOPO_REGISTRY)
    excluded = {row["signature"]: row["reason"] for row in spec if row["decision"] == "exclude"}
    for row in spec:
        if row["decision"] != "accept":
            continue
        assert row["pato_id"] not in HOMONYM_PATO
        assert row["pato_id"] not in ABNORMAL_PATO
        if row["signature"] in live:
            # The live registry can move ahead of this staged proposal (e.g. this exact batch
            # has since been released for real, under the same reserved block): that is fine as
            # long as the live class is the one this proposal itself describes, not a collision
            # with something unrelated.
            # The flora corrections module relabelled PATO:0001891 classes off flat organs "ovoid".
            ovoid = row["label"].removesuffix(" ovate") + " ovoid"
            assert live[row["signature"]][1] in {row["label"], ovoid}, row["signature"]
    assert excluded, "the screen must keep a reasoned exclusion list"
    assert all(reason.strip() for reason in excluded.values())
    homonyms = [row for row in spec if row["pato_id"] in HOMONYM_PATO]
    assert homonyms and all(row["decision"] == "exclude" for row in homonyms)


def test_sex_phenotypes_are_live_classes_of_the_sex_quality_module(spec):
    # The phenotypic-sex class axiom was removed on 2026-10-05; the NCVC sex rows that it had
    # blocked are now released by ontology/flopo-sex-quality-extension.ttl, not by this module.
    blocked = blocked_qualities()
    assert not {"PATO_0001894", "PATO_0001340", "PATO_0000383", "PATO_0000384"} & set(blocked)
    sex_rows = [
        row for row in spec if row["pato_id"] in {"PATO_0001340", "PATO_0000383", "PATO_0000384"}
    ]
    assert sex_rows and all(row["decision"] == "exclude" for row in sex_rows)
    sex_module = (ROOT / "ontology" / "flopo-sex-quality-extension.ttl").read_text(encoding="utf-8")
    for row in sex_rows:
        assert f'"{row["label"]}"' in sex_module, row["label"]


def _canonical_colour(signature: str) -> str:
    from flopo2.verify.migrate_colour_backbone import load_rules

    rules = load_rules(live_equivalents=True)
    kind, bearer, quality = signature.split("|")
    rule = rules.get(quality)
    return f"{kind}|{bearer}|{rule.new}" if rule else signature


def _canonical_shape(signature: str) -> str:
    """"ovate" on a flat organ was re-pointed to the plane ovate FLOPO:0991024 on 2026-10-14."""

    from tools.build_flopo_flora_corrections import FLAT_BEARERS

    kind, bearer, quality = signature.split("|")
    if quality == "PATO_0001891" and bearer in FLAT_BEARERS:
        return f"{kind}|{bearer}|FLOPO_0991024"
    return signature


BLOCKED_AFTER_FREEZE = {"EQ|PO_0000282|PATO_0104357", "EQ|PO_0000282|PATO_0104358"}
# A released class that got its definition by part and quality after the freeze: 'whole plant
# climbing phenotype' FLOPO:0985031 (2026-12-24). The frozen run has "climbing shrub" rows that are
# not linked to it, so the signature is listed, excluded, as one with a FLOPO-local value.
DEFINED_AFTER_FREEZE = {"EQ|PO_0000003|FLOPO_0991108"}


def test_proposal_is_current_for_the_annotated_corpus(spec):
    """The frozen spec's 292 accepted rows have since been released for real (their FLOPO ids are
    live), so ``propose()`` -- which only considers still-*unlinked* EQ signatures -- correctly
    stops proposing them at all; that is not drift, it is the intended lifecycle. What must stay
    true is that every one of the 108 rows this batch did *not* accept is still reproduced
    identically (module the ``parent`` field, which legitimately now resolves to a live class
    instead of a not-yet-released ``PHENO|...`` placeholder once sibling accepted rows land), and
    that a fresh run surfaces no signature this frozen spec never considered."""

    normalized = {
        row["signature"]: {
            **row,
            "assertions": int(row["assertions"]),
            "accepted_assertions": int(row["accepted_assertions"]),
            "taxa": int(row["taxa"]),
        }
        for row in spec
    }
    fresh = {row["signature"]: row for row in propose()}

    # Check "actually released" against the FLOPO id this batch's own registry allocated, rather
    # than the live registry's re-derived ``EQ|...`` signature: a colour-bearing accepted class
    # (e.g. "seed trichome yellow") had its quality filler re-pointed to an ISCC-NBS backbone
    # class by the 2026-09-18 colour backbone migration, which changes the shape
    # ``flopo2.ids.registry._signature_of`` expects, so the live registry now records it as
    # signature "OTHER" even though the class itself is live and unchanged in identity.
    allocations = {row["proposal_key"]: row["flopo_id"] for row in _rows(REGISTRY)}
    with FLOPO_REGISTRY.open(encoding="utf-8", newline="") as handle:
        live_by_id = {
            row["flopo_iri"].rsplit("/", 1)[-1]: row for row in csv.DictReader(handle, delimiter="\t")
        }

    accepted = {sig for sig, row in normalized.items() if row["decision"] == "accept"}
    assert accepted, "the frozen spec must still record what this batch accepted"
    for signature in accepted:
        assert signature not in fresh, signature
        flopo_id = allocations[signature]
        live_row = live_by_id.get(flopo_id)
        assert live_row is not None, f"{signature}: allocated {flopo_id} is missing from the live registry"
        assert live_row["deprecated"] in {"0", "", "false", "False"}, f"{signature}: {flopo_id} is deprecated"

    still_open = set(normalized) - accepted
    assert still_open, "the frozen spec must still record at least one undecided candidate"
    # Later releases move undecided rows on in two ways. The colour backbone renames a colour
    # quality to its backbone class (the annotation step writes colours on the backbone), and a
    # row that a later module released (2026-10-05: the flower sex classes; 'trichome white' for
    # the obsolete 'silvery') is linked and no longer proposed.
    live_signatures = {
        row["signature"] for row in live_by_id.values() if row["deprecated"] in {"0", "", "false", "False"}
    }
    canonical = {signature: _canonical_colour(signature) for signature in still_open}
    # Released = now a live class AND no longer proposed (unlinked negated rows of a live signature
    # are still proposed, as "duplicate of live" exclusions).
    still_open = {s for s in still_open if not (canonical[s] in live_signatures and canonical[s] not in fresh)}
    assert still_open, "the frozen spec must still record at least one undecided candidate"
    # The frozen default run still writes "ovate" on a flat organ as PATO:0001891; since
    # 2026-10-14 the live class of that phenotype uses the plane ovate, so the run no longer links
    # to it and re-proposes the signature (as a duplicate of the live class).
    repointed = {s for s in fresh if _canonical_shape(s) != s and _canonical_shape(s) in live_signatures}
    # Pairs blocked after the freeze. PATO 2026-10-01 released lanate and sericeous, so "woolly
    # hairs" and "silky hairs" became PO x PATO pairs on the trichome; the EQ review of 2026-11-08
    # had rejected both there (they are qualities of the indumentum: FLOPO:0993018 indumentum
    # lanate), and config/valid_combinations.tsv blocks the pairs since 2026-11-13.
    blocked_later = {s for s in fresh if s in BLOCKED_AFTER_FREEZE}
    assert all(fresh[s]["decision"] == "exclude" and "blocked" in fresh[s]["reason"] for s in blocked_later)
    defined_later = {s for s in fresh if s in DEFINED_AFTER_FREEZE}
    assert all(fresh[s]["decision"] == "exclude" and s in live_signatures for s in defined_later)
    assert set(fresh) - repointed - blocked_later - defined_later == {canonical[s] for s in still_open}
    assert all(fresh[s]["decision"] == "exclude" for s in repointed)
    # Fields derived from a live label (parent, *_label, label, definition, reason) can
    # legitimately drift for an "exclude" row too: e.g. FLOPO_0980092 "silvery" is one of the 78
    # colour value classes the 2026-09-18 backbone migration obsoleted, so its live label is now
    # "obsolete silvery". Trust ``propose()``'s own construction of those fields (checked below
    # for internal consistency) rather than the frozen copy, and compare everything else exactly.
    # pair_status/pair_source move from "novel" to "allowed" when a later release promotes the
    # (bearer, quality) combination (2026-10-25 automatic EQ review); that is lifecycle, not drift.
    label_derived = {"po_label", "pato_label", "label", "definition", "parent", "reason", "pair_status", "pair_source"}
    for signature in still_open:
        if canonical[signature] != signature:
            continue  # quality renamed by the colour backbone: the PATO fields differ by design
        fresh_row = fresh[signature]
        expected_row = {k: v for k, v in normalized[signature].items() if k not in label_derived}
        actual_row = {k: v for k, v in fresh_row.items() if k not in label_derived}
        if normalized[signature]["pair_status"] == "novel" and fresh_row["pair_status"] == "allowed":
            # The guide annotated again after the pair was allowed accepts its statements ("large bulb",
            # allowed 2026-11-15, annotated again 2026-12-25); before, a novel pair had none accepted.
            assert expected_row.pop("accepted_assertions") <= actual_row.pop("accepted_assertions"), signature
        assert actual_row == expected_row, signature
        assert fresh_row["label"] == f"{fresh_row['po_label']} {fresh_row['pato_label']}", signature
        assert fresh_row["definition"] == _definition(fresh_row["po_label"], fresh_row["pato_label"]), signature


def test_identifiers_are_unique_inside_the_reserved_block_and_collide_with_nothing():
    allocations = _rows(REGISTRY)
    numbers = [int(row["flopo_id"].removeprefix("FLOPO_")) for row in allocations]
    assert len(numbers) == len(set(numbers))
    assert all(ID_BLOCK[0] <= number <= ID_BLOCK[1] for number in numbers)
    labels_by_number = {int(row["flopo_id"].removeprefix("FLOPO_")): row["label"] for row in allocations}
    _live, live_labels, released = registry_index(FLOPO_REGISTRY)
    assert not set(numbers) & other_block_numbers(ROOT / "config", ROOT / "ontology")
    # An overlap with the global registry is fine once this reserved block has actually been
    # released for real (the global registry is only populated by a release resync): every such
    # number must denote the same class this file allocated it to, not an unrelated collision.
    for number in set(numbers) & released:
        flopo_id = f"FLOPO_{number:07d}"
        label = labels_by_number[number]
        # The flora corrections module relabelled PATO:0001891 classes off flat organs "ovoid".
        assert live_labels.get(flopo_id) in {label, label.removesuffix(" ovate") + " ovoid"}, flopo_id


def test_registry_covers_exactly_the_accepted_rows_and_their_bearer_parents(spec):
    allocations = {row["proposal_key"]: row for row in _rows(REGISTRY)}
    accepted = [row for row in spec if row["decision"] == "accept"]
    expected = {row["signature"] for row in accepted}
    expected |= {row["parent"] for row in accepted if row["parent"].startswith("PHENO|")}
    assert set(allocations) == expected
    for row in accepted:
        assert allocations[row["signature"]]["label"] == row["label"]


def test_module_matches_a_fresh_build(module):
    assert isomorphic(module, build_module(SPEC, REGISTRY, FLOPO_REGISTRY, COMBINATIONS, DATE))


def test_every_class_has_the_eq_pattern_provenance_and_a_parent(module, spec):
    allocations = {row["proposal_key"]: row["flopo_id"] for row in _rows(REGISTRY)}
    accepted = [row for row in spec if row["decision"] == "accept"]
    for row in accepted:
        cls = URIRef(OBO + allocations[row["signature"]])
        assert (cls, RDF.type, OWL.Class) in module
        assert (cls, RDFS.label, Literal(row["label"], lang="en")) in module
        assert (cls, IAO_DEFINITION, Literal(row["definition"], lang="en")) in module
        assert (cls, DCTERMS.contributor, URIRef("https://orcid.org/0000-0001-8149-5890")) in module
        sources = {str(value) for value in module.objects(cls, DCTERMS.source)}
        assert any("ncvc-saudi-native-plants-guide-2024" in value for value in sources)
        assert "curation/curator-2026-09-18-po-pato-approvals.tsv" in sources
        note = " ".join(str(value) for value in module.objects(cls, URIRef(OBO + "IAO_0000116")))
        assert "Curator decision D1" in note
        equivalents = list(module.objects(cls, OWL.equivalentClass))
        assert len(equivalents) == 1
        assert module.value(equivalents[0], OWL.onProperty) == HAS_PART
        filler = module.value(equivalents[0], OWL.someValuesFrom)
        members = list(Collection(module, module.value(filler, OWL.intersectionOf)))
        assert members[0] == URIRef(OBO + row["po_id"])
        assert module.value(members[1], OWL.onProperty) == HAS_QUALITY
        assert module.value(members[1], OWL.someValuesFrom) == URIRef(OBO + row["pato_id"])
        parents = list(module.objects(cls, RDFS.subClassOf))
        assert len(parents) == 1
        if row["parent"].startswith("PHENO|"):
            assert parents[0] == URIRef(OBO + allocations[row["parent"]])
        else:
            assert parents[0] == URIRef(OBO + row["parent"])


def test_minted_bearer_parents_use_the_phenotype_pattern(module):
    for row in _rows(REGISTRY):
        if row["kind"] != "phenotype_parent":
            continue
        cls = URIRef(OBO + row["flopo_id"])
        bearer = URIRef(OBO + row["signature"].split("|", 1)[1])
        assert (cls, RDFS.subClassOf, ROOT_CLASS) in module
        equivalent = next(module.objects(cls, OWL.equivalentClass))
        filler = module.value(equivalent, OWL.someValuesFrom)
        members = list(Collection(module, module.value(filler, OWL.intersectionOf)))
        assert module.value(members[0], OWL.onProperty) == PART_OF
        assert module.value(members[0], OWL.someValuesFrom) == bearer
        assert module.value(members[1], OWL.someValuesFrom) == QUALITY_ROOT


def test_release_fragment_holds_only_minted_classes_and_round_trips(module):
    allocations = _allocations(REGISTRY)
    fragment, minted = module_fragment(module, allocations)
    assert len(minted) == len(allocations)
    assert "flopo-ncvc-eq-extension.owl" not in fragment
    for identifier in ("PO_0030100", "PATO_0000467"):
        assert f'rdf:about="{OBO}{identifier}"' not in fragment
    text = f'<rdf:RDF>\n{BEGIN_MARKER}\n{fragment}\n{END_MARKER}\n</rdf:RDF>\n'
    assert _without_generated_block(text) == "<rdf:RDF>\n</rdf:RDF>\n"


def test_build_refuses_a_pair_the_whitelist_does_not_allow(tmp_path):
    rows = _rows(SPEC)
    accepted = next(row for row in rows if row["decision"] == "accept")
    combinations = tmp_path / "valid_combinations.tsv"
    with combinations.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["po_id", "pato_id", "status", "source", "example_label"],
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        for row in _rows(COMBINATIONS):
            if (row["po_id"], row["pato_id"]) == (accepted["po_id"], accepted["pato_id"]):
                row["status"] = "novel"
            writer.writerow(row)
    with pytest.raises(ValueError, match="pair is not allowed"):
        build_module(SPEC, REGISTRY, FLOPO_REGISTRY, combinations, DATE)
