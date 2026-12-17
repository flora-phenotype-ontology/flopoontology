"""Links from the atlas's provenance to the outside: source documents to their treatments, sources to their
publishers, extraction activities to the software that ran them.

    python -m tools.atlas_links RELEASE_DIR [--jobs 16]

Reads the source-document identifiers (``annotation:source_identifier``) and the extractors
(``annotation:extractor`` of each extraction activity) from the release's assertion graphs, and writes
``RELEASE_DIR/rdf/links.nq`` in the named graph ``<BASE>graph/links``:

- ``<source document> foaf:page <url>``: the web page of the treatment that was read, where the identifier
  gives one (:data:`DOCUMENT_URLS`); ``dcterms:bibliographicCitation`` for printed guides with a page;
- ``<source> foaf:homepage <url>``, ``dcterms:publisher``, and ``dcterms:license`` where the licence of the
  source is known (:data:`SOURCES`);
- ``<extraction activity> prov:wasAssociatedWith <agent>`` and, per agent, ``a prov:SoftwareAgent`` with the
  language model and the transcription task it names.

Sources whose identifiers are internal (row numbers, file positions, hashes) get no per-document link;
``summary`` in the output counts documents with and without one per source.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from flopo2.saudi.iris import BASE

GRAPH = BASE + "graph/links"
ANN = BASE + "annotation/"
FOAF = "http://xmlns.com/foaf/0.1/"
DCT = "http://purl.org/dc/terms/"
PROV = "http://www.w3.org/ns/prov#"
RDFS = "http://www.w3.org/2000/01/rdf-schema#"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
SOURCE_IRI = BASE + "saudi-flora/source/"
AGENT = BASE + "agent/"

# identifier pattern -> URL of the treatment
DOCUMENT_URLS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^wfo:(wfo-\d{10})$"), "https://www.worldfloraonline.org/taxon/{0}"),
    (re.compile(r"^powo-[a-z-]+:[A-Za-z]+:(\d+-\d)$"), "https://powo.science.kew.org/taxon/urn:lsid:ipni.org:names:{0}"),
    (re.compile(r"^plazi:zenodo-(\d+)$"), "https://doi.org/10.5281/zenodo.{0}"),
    (re.compile(r"^phytokeys:(phytokeys\.\d+\.\d+)\.sp_\d+$"), "https://doi.org/10.3897/{0}"),
    (re.compile(r"^usda-plants:([A-Z0-9]+)$"), "https://plants.usda.gov/plant-profile/{0}"),
]
# printed guides: identifier pattern -> citation with the page
DOCUMENT_CITATIONS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^ncvc-saudi-native-plants-guide-2024:page-(\d+)$"),
     "National Center for Vegetation Cover Development and Combating Desertification (NCVC). Guide to the native plants of the Kingdom of Saudi Arabia (2024), page {0}."),
    (re.compile(r"^collenette-saudi:page-(\d+):entry-(\d+)$"),
     "Collenette S. An illustrated guide to the flowers of Saudi Arabia. London: Scorpion Publishing (1985), page {0}, entry {1}."),
]

PUBLIC_DOMAIN = "https://creativecommons.org/publicdomain/mark/1.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
POWO = ("https://powo.science.kew.org/", "Royal Botanic Gardens, Kew", None)
EFLORAS = ("http://www.efloras.org/", "eFloras (Missouri Botanical Garden and Harvard University Herbaria)", None)
# source key -> (homepage, publisher, licence or None when not known)
SOURCES: dict[str, tuple[str, str, str | None]] = {
    "wfo": ("https://www.worldfloraonline.org/", "World Flora Online Consortium", None),
    "plazi": ("https://plazi.org/", "Plazi", CC0),
    "phytokeys": ("https://phytokeys.pensoft.net/", "Pensoft Publishers", CC_BY),
    "usda-plants": ("https://plants.usda.gov/", "USDA Natural Resources Conservation Service", PUBLIC_DOMAIN),
    "feis-plants": ("https://www.feis-crs.org/feis/", "USDA Forest Service", PUBLIC_DOMAIN),
    "silvics-na": (None, "USDA Forest Service", PUBLIC_DOMAIN),
    "illinois-wildflowers": ("https://www.illinoiswildflowers.info/", "John Hilty", None),
    "nybg-naf": ("https://www.nybg.org/", "New York Botanical Garden", None),
    "smithsonian-botany": ("https://repository.si.edu/", "Smithsonian Institution", None),
    "fdac": ("https://www.plantentuinmeise.be/", "Meise Botanic Garden", None),
    "fdac-genera": ("https://www.plantentuinmeise.be/", "Meise Botanic Garden", None),
    "ncvc": ("https://www.ncvc.gov.sa/", "National Center for Vegetation Cover Development and Combating Desertification", None),
    **{k: POWO for k in ("powo-fz", "powo-ftea", "powo-fsom", "powo-fwta", "powo-fiq", "powo-cayman", "powo-tong",
                         "powo-neotropical", "powo-kew", "powo-grassbase", "powo-ildis", "powo-cate")},
    **{k: EFLORAS for k in ("eflora-fna", "eflora-foc", "eflora-fop", "eflora-fom", "eflora-mfoc", "eflora-andes", "eflora-other")},
}

_LINE = re.compile(r'^(<[^>]+>) <([^>]+)> "((?:[^"\\]|\\.)*)"')


def _lit(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def document_link(identifier: str) -> tuple[str, str] | None:
    """(predicate, object in N-Triples) for a source-document identifier, or None."""

    for pattern, url in DOCUMENT_URLS:
        m = pattern.match(identifier)
        if m:
            return FOAF + "page", "<" + url.format(*m.groups()) + ">"
    for pattern, text in DOCUMENT_CITATIONS:
        m = pattern.match(identifier)
        if m:
            return DCT + "bibliographicCitation", _lit(text.format(*m.groups()))
    return None


def agent_iri(extractor: str) -> str:
    return AGENT + re.sub(r"[^A-Za-z0-9._-]+", "-", extractor).strip("-")


def _scan(path: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(document, identifier) and (activity, extractor) pairs of one assertion graph file."""

    docs, acts = [], []
    proc = subprocess.Popen(["grep", "-F", "-e", f"<{ANN}source_identifier>", "-e", f"<{ANN}extractor>", path],
                            stdout=subprocess.PIPE, env={"LC_ALL": "C"}, text=True, encoding="utf-8")
    for line in proc.stdout:
        m = _LINE.match(line)
        if not m:
            continue
        subject, predicate, value = m.groups()
        value = json.loads('"' + value + '"')
        if predicate.endswith("source_identifier"):
            docs.append((subject, value))
        elif subject.endswith('/extraction>'):
            acts.append((subject, value))
    proc.wait()
    return docs, acts


def build(release: Path, jobs: int = 16, graphs: list[dict] | None = None) -> dict:
    if graphs is None:
        graphs = json.loads((release / "release.json").read_text())["graphs"]
    files = [str(release / g["file"]) for g in graphs if g["graph"].endswith("/assertions")]
    target = release / "rdf" / "links.nq"
    tmp = target.with_name(target.name + ".partial")
    linked, unlinked, agents = Counter(), Counter(), Counter()
    seen: set[str] = set()
    g = f"<{GRAPH}>"
    with tmp.open("w", encoding="utf-8") as out, ProcessPoolExecutor(jobs) as pool:
        for docs, acts in pool.map(_scan, files):
            for doc, identifier in docs:
                if doc in seen:
                    continue
                seen.add(doc)
                source = identifier.split(":", 1)[0]
                link = document_link(identifier)
                if link:
                    out.write(f"{doc} <{link[0]}> {link[1]} {g} .\n")
                    linked[source] += 1
                else:
                    unlinked[source] += 1
            for activity, extractor in acts:
                out.write(f"{activity} <{PROV}wasAssociatedWith> <{agent_iri(extractor)}> {g} .\n")
                agents[extractor] += 1
        for key, (home, publisher, licence) in sorted(SOURCES.items()):
            s = f"<{SOURCE_IRI}{key}>"
            if home:
                out.write(f"{s} <{FOAF}homepage> <{home}> {g} .\n")
            out.write(f"{s} <{DCT}publisher> {_lit(publisher)} {g} .\n")
            if licence:
                out.write(f"{s} <{DCT}license> <{licence}> {g} .\n")
        for extractor in sorted(agents):
            a = f"<{agent_iri(extractor)}>"
            out.write(f"{a} <{RDF_TYPE}> <{PROV}SoftwareAgent> {g} .\n")
            out.write(f"{a} <{RDFS}label> {_lit(extractor)} {g} .\n")
            model, _, task = extractor.partition("_")
            comment = (f"Transcription of flora text into statements by the language model {model}"
                       + (f" ({task.replace('_', ' ')})" if task else "") + ", followed by rule-based mapping to "
                       "Plant Ontology, PATO and FLOPO terms (FLOPO flora pipeline, "
                       "https://github.com/flora-phenotype-ontology/flopoontology).")
            out.write(f"{a} <{RDFS}comment> {_lit(comment)} {g} .\n")
    tmp.replace(target)
    return {"file": str(target), "documents_linked": dict(linked), "documents_without_link": dict(unlinked),
            "activities": sum(agents.values()), "agents": len(agents)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("release", type=Path)
    parser.add_argument("--jobs", type=int, default=16)
    args = parser.parse_args(argv)
    print(json.dumps(build(args.release, args.jobs), indent=1))


if __name__ == "__main__":
    main()
