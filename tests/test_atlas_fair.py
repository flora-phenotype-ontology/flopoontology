"""The FAIR additions of the atlas: vocabulary, outward links, Darwin Core Archive, static pages.

Each check is also run against a planted error, to show that it can fail.
"""

from __future__ import annotations

import gzip
import json
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from tools import atlas_downloads, atlas_dwca, atlas_links, atlas_pages, atlas_vocabulary

FB = atlas_vocabulary.FB
ANN = atlas_vocabulary.ANN


def test_every_table_property_is_defined():
    defined = {str(t) for t in atlas_vocabulary.terms()}
    for columns in (atlas_downloads.TRAIT_COLUMNS, atlas_downloads.OCCURRENCE_COLUMNS, atlas_downloads.GROWTH_COLUMNS,
                    atlas_downloads.TAXON_COLUMNS, atlas_downloads.NAME_COLUMNS, atlas_downloads.TERM_COLUMNS):
        for _name, prop, _kind, _text in columns:
            if prop and prop.startswith(str(FB)):
                assert prop in defined, prop


def test_every_term_has_label_and_definition():
    from rdflib import RDFS
    from rdflib.namespace import SKOS

    g = atlas_vocabulary.graph()
    for term in atlas_vocabulary.terms():
        assert g.value(term, RDFS.label) is not None, term
        assert len(str(g.value(term, SKOS.definition) or "")) > 10, term


def test_check_finds_an_undefined_term(tmp_path):
    used = tmp_path / "used.txt"
    used.write_text(f"   12 <{FB}taxon>\n    3 <{ANN}source_text>\n")
    assert atlas_vocabulary.check(used) == []
    used.write_text(f"   12 <{FB}taxon>\n    1 <{FB}plantedUndefinedTerm>\n")  # planted
    assert atlas_vocabulary.check(used) == [f"{FB}plantedUndefinedTerm"]


@pytest.mark.parametrize("identifier,url", [
    ("wfo:wfo-0000611279", "<https://www.worldfloraonline.org/taxon/wfo-0000611279>"),
    ("powo-fz:FZ:781676-1", "<https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:781676-1>"),
    ("plazi:zenodo-5548297", "<https://doi.org/10.5281/zenodo.5548297>"),
    ("phytokeys:phytokeys.26.5335.sp_1", "<https://doi.org/10.3897/phytokeys.26.5335>"),
    ("usda-plants:ABBA", "<https://plants.usda.gov/plant-profile/ABBA>"),
])
def test_document_links(identifier, url):
    assert atlas_links.document_link(identifier) == (atlas_links.FOAF + "page", url)


def test_no_link_for_internal_identifiers():
    for identifier in ("eflora-fna:abronia_alpina:72", "flora-gabon:fdgvol10_final.xml:11", "wfo:wfo-123"):
        assert atlas_links.document_link(identifier) is None
    predicate, text = atlas_links.document_link("collenette-saudi:page-127:entry-263")
    assert predicate.endswith("bibliographicCitation") and "page 127, entry 263" in text


def _tables(folder: Path) -> None:
    tsv = folder / "tsv"
    tsv.mkdir(parents=True)

    def write(name, columns, rows):
        with gzip.open(tsv / name, "wt", encoding="utf-8") as out:
            out.write("\t".join(columns) + "\n")
            for row in rows:
                out.write("\t".join(row.get(c, "") for c in columns) + "\n")

    taxon = "https://flopo.phenomebrowser.net/taxon/ipni-60509-2"
    write("taxa.tsv.gz", [c[0] for c in atlas_downloads.TAXON_COLUMNS],
          [{"taxon": taxon, "name": "Cleome fosteriana", "authorship": "Iltis", "family": "Cleomaceae",
            "order": "Brassicales", "ipni_id": "60509-2", "wfo_id": "wfo-0000611279", "trait_records": "2"}])
    trait_cols = atlas_downloads.header(atlas_downloads.TRAIT_COLUMNS)
    base = {"source": "wfo", "taxon": taxon, "status": "accepted", "negated": "false", "entity_id": "PO:0009074",
            "entity_label": "style", "source_text": "3-5 mm long"}
    write("traits-all.tsv.gz", trait_cols, [
        {**base, "record": "https://flopo.phenomebrowser.net/flora-assertion/a", "quality_id": "PATO:0000122",
         "quality_label": "length", "low": "3.0", "high": "5.0", "unit_id": "UO:0000016", "unit_symbol": "mm",
         "annotation": "style length 3–5 mm"},
        {**base, "record": "https://flopo.phenomebrowser.net/flora-assertion/b", "quality_id": "PATO:0000320",
         "quality_label": "green", "attribute_id": "PATO:0000014", "attribute_label": "color", "annotation": "style green"},
        {**base, "record": "https://flopo.phenomebrowser.net/flora-assertion/c", "status": "blocked", "quality_label": "x"},
    ])
    write("occurrences.tsv.gz", [c[0] for c in atlas_downloads.OCCURRENCE_COLUMNS],
          [{"taxon": taxon, "source": "wfo", "locality": "Mexico"}])
    (folder / "downloads.json").write_text(json.dumps({"release": "20261216-1441", "sources": {"wfo": {"title": "WFO"}}}))


def test_darwin_core_archive(tmp_path):
    _tables(tmp_path)
    out = tmp_path / "dwca.zip"
    counts = atlas_dwca.build(tmp_path, out, {"wfo": {"title": "WFO"}}, {"version": "20261216-1441", "date": "2026-12-16", "citation": "c"})
    assert counts == {"taxa": 1, "facts": 2, "places": 1}  # the blocked record is left out
    with zipfile.ZipFile(out) as z:
        meta = ET.fromstring(z.read("meta.xml"))
        ns = {"d": "http://rs.tdwg.org/dwc/text/"}
        for part in meta:
            header = z.read(part.find("d:files/d:location", ns).text).decode().splitlines()[0].split("\t")
            for field in part.findall("d:field", ns):
                assert int(field.get("index")) < len(header)
                assert field.get("term") in atlas_dwca.TERMS
        ET.fromstring(z.read("eml.xml"))
        facts = z.read("measurementorfact.txt").decode().splitlines()
    assert facts[1].split("\t")[2:6] == ["style length", "3.0-5.0", "", "mm"]
    assert facts[2].split("\t")[2:4] == ["style color", "green"]


def test_darwin_core_rejects_unknown_term(tmp_path, monkeypatch):
    _tables(tmp_path)
    planted = (atlas_dwca.TAXON[0], atlas_dwca.TAXON[1] + [("plantedTerm", atlas_dwca.DWC + "plantedTerm")])
    monkeypatch.setitem(atlas_dwca.FILES, "taxon.txt", planted)
    with pytest.raises(SystemExit):
        atlas_dwca.build(tmp_path, tmp_path / "x.zip", {}, {"version": "20261216-1441", "date": "2026-12-16", "citation": ""})


def test_static_pages(tmp_path):
    downloads = tmp_path / "downloads"
    _tables(downloads)
    (tmp_path / "web").mkdir()
    result = atlas_pages.build(tmp_path)
    assert result == {"pages": 1, "sitemaps": 1}  # a taxon/name/... IRI would get no page
    page = (tmp_path / "web" / "page" / "taxon" / "ipni-60509-2.html").read_text()
    data = json.loads(page.split('<script type="application/ld+json">', 1)[1].split("</script>", 1)[0])
    assert data["@type"] == "Taxon" and "https://www.ipni.org/n/60509-2" in data["sameAs"]
    assert "style length 3–5 mm" in page and "style green" in page
    assert "Sitemap: https://flopo.phenomebrowser.net/sitemap.xml" in (tmp_path / "web" / "robots.txt").read_text()
    ET.fromstring((tmp_path / "web" / "sitemaps" / "taxa-1.xml").read_text())
