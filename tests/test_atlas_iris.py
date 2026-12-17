import re
from pathlib import Path

from flopo2.saudi.iris import BASE, OLD_BASE, ONTOLOGY_TERMS, public_iri, public_nquads_line


def test_data_iris_move_and_ontology_terms_stay():
    assert public_iri(OLD_BASE + "taxon/ipni-1") == BASE + "taxon/ipni-1"
    assert public_iri(OLD_BASE + "browse#record") == BASE + "browse#record"
    assert public_iri(OLD_BASE + "annotation/FloraAssertion") == BASE + "annotation/FloraAssertion"
    assert public_iri(OLD_BASE + "annotation/traitOrPhenotype") == OLD_BASE + "annotation/traitOrPhenotype"
    assert public_iri("http://purl.obolibrary.org/obo/FLOPO_1") == "http://purl.obolibrary.org/obo/FLOPO_1"


def test_every_annotation_property_of_the_published_ontology_is_kept():
    for name in ("flopo.owl", "flopo-inferred.owl"):
        text = Path("ontology", name).read_text(encoding="utf-8")
        used = set(re.findall(r"http://phenomebrowser\.net/flopo/annotation/[A-Za-z_]+", text))
        assert used <= ONTOLOGY_TERMS, used - ONTOLOGY_TERMS


def test_nquads_lines_change_only_iri_references():
    line = (f'<{OLD_BASE}flora-assertion/a> <{OLD_BASE}browse#note> '
            f'"see <{OLD_BASE}taxon/x> \\"quoted\\"" <{OLD_BASE}saudi-flora/graph/ncvc> .\n')
    assert public_nquads_line(line) == (
        f'<{BASE}flora-assertion/a> <{BASE}browse#note> '
        f'"see <{OLD_BASE}taxon/x> \\"quoted\\"" <{BASE}saudi-flora/graph/ncvc> .\n')
    kept = f"<{OLD_BASE}flora-assertion/a> <{OLD_BASE}annotation/supported_by_assertion> <{OLD_BASE}x> .\n"
    assert public_nquads_line(kept) == (
        f"<{BASE}flora-assertion/a> <{OLD_BASE}annotation/supported_by_assertion> <{BASE}x> .\n")
