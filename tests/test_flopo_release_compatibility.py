from __future__ import annotations

import json
from pathlib import Path

import pytest
from rdflib import OWL, RDF, RDFS, Graph, Literal, URIRef

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "ontology" / "flopo.owl"
ARCHIVE = ROOT / "releases" / "2026-07-15"
OBO = "http://purl.obolibrary.org/obo/"
FLOPO_ROOT = URIRef(OBO + "FLOPO_0000000")
REPLACED_BY = URIRef(OBO + "IAO_0100001")


def _graph() -> Graph:
    return Graph().parse(RELEASE.as_posix())


def _flopo_classes(graph: Graph) -> set[str]:
    return {
        str(cls)
        for cls in graph.subjects(RDF.type, OWL.Class)
        if isinstance(cls, URIRef) and str(cls).startswith(OBO + "FLOPO_")
    }


def _deprecated(graph: Graph) -> set[URIRef]:
    return {
        cls
        for cls, value in graph.subject_objects(OWL.deprecated)
        if isinstance(cls, URIRef)
        and str(cls).startswith(OBO + "FLOPO_")
        and isinstance(value, Literal)
        and str(value).casefold() == "true"
    }


def test_every_archived_public_identifier_is_preserved():
    graph = _graph()
    baseline = {
        line.strip()
        for line in (ARCHIVE / "flopo-class-iris.txt").read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    }
    current = _flopo_classes(graph)

    assert len(baseline) == 24689
    assert baseline <= current
    assert not (baseline - current)


def test_archive_manifest_records_the_exact_previous_public_release():
    manifest = json.loads((ARCHIVE / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_commit"] == "f82bc9f6124c0f2cc22af2f19ac26d570d2a0f16"
    assert manifest["version_info"] == "2026-07-15"
    assert manifest["flopo_class_count"] == 24689
    assert manifest["deprecated_class_count"] == 1161
    assert (
        manifest["artifacts"]["flopo.owl"]["sha256"]
        == "a76bd4d1120ee9896ce396d4bb28558018c8dbedc77a4114223be7f9e3f24bc6"
    )


PUBLIC_ARCHIVES = {
    # release: (source commit, class count, deprecated count)
    "2026-07-31": ("f3e3029ce87edc43dfaf2c3a09a97958eda63c8f", 24689, 1166),
    "2026-09-18": ("12f8214afac2ea36218bdbf58f0c433592b79e24", 24642, 1267),
    "2026-10-05": ("b25541b99e4d32e70cabed240143ea8785902167", 25817, 1286),
    "2026-10-13": ("3ab6467012cdc256cda142f9a8df9a81f99ff942", 25844, 1286),
    "2026-10-14": ("f3f4a3de1656618dfdbd26937d813a35fdb5e253", 25846, 1286),
    "2026-10-25": ("5739f0dcc5471975f392a9d5173ebb9bb27bc57c", 27437, 1286),
    "2026-11-08": ("d0cf911e22c6ea5bb70c6cf708c0c9815302ebbc", 27987, 1306),
    "2026-11-13": ("c97956c5154771ac8266e634bc5ebf1be0d11ffb", 28146, 1306),
    "2026-11-15": ("8002570af7ec16508dee372bc9e9f794ba3caad0", 28399, 1306),
    "2026-11-21": ("a9f8c64f96fcd032d1d700c3f2bc6e3157e9f113", 28403, 1306),
    "2026-11-22": ("a55d6e94c1c967eeba3d09a1a88e8cdc8c60bbae", 28403, 1306),
    "2026-11-23": ("4baa4d1d8e98bcdbdb8128873205eac2b2e0e96c", 28446, 1306),
    "2026-11-24": ("258b148c6c90428f5f33987560cbc3912c9f2b50", 28498, 1306),
    "2026-11-30": ("4dc003bd3860c67a213b55666a69a55ed5f58fd7", 28502, 1306),
    "2026-12-24": ("d2c86fd0185d3b40a1221eaac64c462d17fd75a1", 28565, 1306),
}


@pytest.mark.parametrize("release", sorted(PUBLIC_ARCHIVES))
def test_later_public_releases_are_preserved(release):
    # 2026-09-18 was built on a branch without the 2026-07-31 release and lost 1,173 colour
    # phenotypes; every identifier of every public release must survive into the current one.
    archive = ROOT / "releases" / release
    manifest = json.loads((archive / "manifest.json").read_text(encoding="utf-8"))
    commit, classes, deprecated = PUBLIC_ARCHIVES[release]
    assert manifest["source_commit"] == commit
    assert manifest["version_info"] == release
    assert manifest["flopo_class_count"] == classes
    assert manifest["deprecated_class_count"] == deprecated
    baseline = set((archive / "flopo-class-iris.txt").read_text(encoding="utf-8").splitlines())
    assert len(baseline) == classes
    graph = _graph()
    assert baseline <= _flopo_classes(graph)
    # A class obsolete in a public release stays obsolete.
    current_deprecated = {str(cls) for cls in _deprecated(graph)}
    assert len(current_deprecated) >= deprecated


def test_flora_phenotype_has_exactly_the_two_approved_upper_children():
    graph = _graph()
    children = {
        child
        for child in graph.subjects(RDFS.subClassOf, FLOPO_ROOT)
        if isinstance(child, URIRef) and str(child).startswith(OBO + "FLOPO_")
    }
    assert children == {
        URIRef(OBO + "FLOPO_0980417"),
        URIRef(OBO + "FLOPO_0980422"),
    }


def test_duplicate_upper_identifiers_are_annotation_only_obsolete_shells():
    graph = _graph()
    replacements = {
        URIRef(OBO + "FLOPO_0980419"): URIRef(OBO + "FLOPO_0018579"),
        URIRef(OBO + "FLOPO_0980420"): URIRef(OBO + "FLOPO_0017857"),
    }
    for duplicate, original in replacements.items():
        assert duplicate in _deprecated(graph)
        assert (duplicate, REPLACED_BY, original) in graph
        assert not set(graph.objects(duplicate, RDFS.subClassOf))
        assert not set(graph.objects(duplicate, OWL.equivalentClass))
        assert (original, OWL.deprecated, None) not in graph


def test_no_obsolete_flopo_class_retains_or_receives_logical_axioms():
    graph = _graph()
    deprecated = _deprecated(graph)
    logical_predicates = {
        RDFS.subClassOf,
        OWL.equivalentClass,
        OWL.disjointWith,
        OWL.disjointUnionOf,
    }
    for cls in deprecated:
        assert not any(
            predicate in logical_predicates
            for predicate, _obj in graph.predicate_objects(cls)
        )
        assert not any(
            predicate in logical_predicates or predicate == RDF.first
            for _subject, predicate in graph.subject_predicates(cls)
        )
