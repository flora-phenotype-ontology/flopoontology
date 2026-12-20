"""Write the atlas as a Darwin Core Archive (the format GBIF and most biodiversity tools read).

    python -m tools.atlas_dwca DOWNLOADS_DIR [--out FILE.zip] [--sources downloads.json]

Reads the release's tables (``tsv/taxa.tsv.gz``, ``tsv/traits-all.tsv.gz``,
``tsv/occurrences.tsv.gz``) and writes one zip with

- ``taxon.txt`` (core ``dwc:Taxon``): one row per taxon; ``taxonID`` is the taxon's atlas IRI,
  ``scientificNameID`` the IPNI LSID of the accepted name where there is one;
- ``measurementorfact.txt`` (extension ``dwc:MeasurementOrFact``): one row per trait record that
  passed the automatic checks (status ``accepted`` or ``review``; ``blocked`` records are left
  out). ``measurementID`` is the record's IRI, which resolves to the full annotation in RDF (plant
  part, quality and unit as ontology classes, the OWL class, provenance);
- ``distribution.txt`` (extension ``gbif:Distribution``): the places each flora gives for a taxon;
- ``meta.xml`` (the archive descriptor) and ``eml.xml`` (dataset metadata, GBIF EML profile).

Every term used is checked against the Darwin Core and GBIF term lists in :data:`TERMS`.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

DWC = "http://rs.tdwg.org/dwc/terms/"
DCT = "http://purl.org/dc/terms/"
GBIF = "http://rs.gbif.org/terms/1.0/"

# Each file: row type, then its columns as (name, term IRI). The first column is the id/coreid.
TAXON = (DWC + "Taxon", [
    ("taxonID", DWC + "taxonID"),
    ("scientificName", DWC + "scientificName"),
    ("scientificNameAuthorship", DWC + "scientificNameAuthorship"),
    ("scientificNameID", DWC + "scientificNameID"),
    ("taxonRank", DWC + "taxonRank"),
    ("kingdom", DWC + "kingdom"),
    ("order", DWC + "order"),
    ("family", DWC + "family"),
    ("genus", DWC + "genus"),
    ("taxonomicStatus", DWC + "taxonomicStatus"),
    ("nameAccordingTo", DWC + "nameAccordingTo"),
    ("references", DCT + "references"),
])
MOF = (DWC + "MeasurementOrFact", [
    ("taxonID", None),
    ("measurementID", DWC + "measurementID"),
    ("measurementType", DWC + "measurementType"),
    ("measurementValue", DWC + "measurementValue"),
    ("measurementAccuracy", DWC + "measurementAccuracy"),
    ("measurementUnit", DWC + "measurementUnit"),
    ("measurementDeterminedBy", DWC + "measurementDeterminedBy"),
    ("measurementMethod", DWC + "measurementMethod"),
    ("measurementRemarks", DWC + "measurementRemarks"),
])
DISTRIBUTION = (GBIF + "Distribution", [
    ("taxonID", None),
    ("locationID", DWC + "locationID"),
    ("locality", DWC + "locality"),
    ("countryCode", DWC + "countryCode"),
    ("occurrenceStatus", DWC + "occurrenceStatus"),
    ("source", DCT + "source"),
])
FILES = {"taxon.txt": TAXON, "measurementorfact.txt": MOF, "distribution.txt": DISTRIBUTION}

# The terms of the Darwin Core standard (dwc.tdwg.org, "recommended") and of the two GBIF
# extensions (rs.gbif.org/extension/dwc/measurements_or_facts_2022-02-02.xml,
# rs.gbif.org/extension/gbif/1.0/distribution_2022-02-02.xml) that this archive uses.
TERMS = {
    DWC + t for t in (
        "taxonID", "scientificName", "scientificNameAuthorship", "scientificNameID", "taxonRank", "kingdom",
        "order", "family", "genus", "taxonomicStatus", "nameAccordingTo", "measurementID", "measurementType",
        "measurementValue", "measurementAccuracy", "measurementUnit", "measurementDeterminedBy",
        "measurementMethod", "measurementRemarks", "locationID", "locality", "countryCode", "occurrenceStatus",
    )
} | {DCT + "references", DCT + "source"}

METHOD = ("Read automatically from the text of the flora and annotated with the Plant Ontology, PATO and the "
          "Flora Phenotype Ontology (FLOPO); evidence ECO:0007319 (author statement used in automatic "
          "assertion). Not reviewed by a person. The record IRI (measurementID) gives the full annotation.")
DETERMINED_BY = "FLOPO Trait Atlas (automatic annotation)"


def _rank(name: str) -> str:
    """The rank, from the form of an accepted name."""

    for marker, rank in ((" subsp. ", "subspecies"), (" var. ", "variety"), (" f. ", "form"), (" nothosubsp. ", "nothosubspecies")):
        if marker in name:
            return rank
    words = name.split()
    if len(words) == 1:
        return "genus" if not name.endswith("aceae") else "family"
    if len(words) == 2 or (len(words) == 3 and words[1] == "×"):
        return "species"
    return ""


def _value(row: dict) -> tuple[str, str, str]:
    """(measurementType, measurementValue, measurementUnit) of one trait record."""

    entity = row["entity_label"].split("|")[0]
    attribute = row["attribute_label"]
    qualities = [q for q in row["quality_label"].split("|") if q]
    low, high = row["low"], row["high"]
    if low or high or row["max_at_least"]:
        kind = qualities[0] if qualities else attribute
        if low and high and low != high:
            value = f"{low}-{high}"
        elif low and high:
            value = low
        elif high:
            value = f"up to {high}"
        elif low:
            value = f"at least {low}"
        else:
            value = f"more than {row['max_at_least']}"
        return f"{entity} {kind}".strip(), value, row["unit_symbol"]
    if row["relation"] and row["from_value_label"] and row["to_value_label"]:
        value = f"{row['from_value_label']} to {row['to_value_label']}"
    elif row["value_operator"] == "one_of" and len(qualities) > 1:
        value = " or ".join(q for q in qualities if q != attribute) or " or ".join(qualities)
    else:
        value = qualities[0] if qualities else ""
    kind = f"{entity} {attribute}".strip() if attribute and attribute != value else entity
    if row["negated"] == "true":
        value = "not " + value
    return kind, value, ""


def _remarks(row: dict, sources: dict) -> str:
    title = sources.get(row["source"], {}).get("title") or row["source"]
    parts = [f"source: {title}"]
    if row["source_text"]:  # empty for a source whose licence does not allow its words to be passed on
        parts.append(f'text: "{row["source_text"]}"')
    parts.append(f"plant part {row['entity_id']}")
    if row["quality_id"]:
        parts.append(f"quality {row['quality_id']}")
    if row["unit_id"]:
        parts.append(f"unit {row['unit_id']}")
    if row["frequency"]:
        parts.append(f"frequency: {row['frequency']}")
    if row["stage_label"]:
        parts.append(f"stage: {row['stage_label']}")
    if row["status"] != "accepted":
        parts.append(f"automatic checks: {row['status']}")
    return "; ".join(parts)


def _read(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        yield from csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE)


def _clean(text: str) -> str:
    return re.sub(r"[\t\r\n]+", " ", text or "").strip()


def meta_xml() -> str:
    def fields(cols, core: bool) -> str:
        out = []
        for i, (_name, term) in enumerate(cols):
            if term:
                out.append(f'    <field index="{i}" term="{term}"/>')
        return "\n".join(out)

    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<archive xmlns="http://rs.tdwg.org/dwc/text/" metadata="eml.xml">']
    for i, (name, (row_type, cols)) in enumerate(FILES.items()):
        tag = "core" if i == 0 else "extension"
        parts.append(f'  <{tag} encoding="UTF-8" fieldsTerminatedBy="\\t" linesTerminatedBy="\\n" '
                     f'fieldsEnclosedBy="" ignoreHeaderLines="1" rowType="{row_type}">')
        parts.append(f"    <files><location>{name}</location></files>")
        parts.append('    <id index="0"/>' if i == 0 else '    <coreid index="0"/>')
        parts.append(fields(cols, i == 0))
        parts.append(f"  </{tag}>")
    parts.append("</archive>")
    return "\n".join(parts) + "\n"


def eml_xml(meta: dict, counts: dict) -> str:
    """Dataset metadata in the GBIF profile of EML 2.1.1."""

    from tools.atlas_metadata import CREATOR, DESCRIPTION, KEYWORDS, LICENSE, LICENSE_NAME, PUBLISHER, TITLE, release_iri

    version = meta["version"]
    orcid, name, given, family = CREATOR
    keywords = "\n".join(f"        <keyword>{escape(k)}</keyword>" for k in KEYWORDS)
    abstract = (f"{DESCRIPTION} This archive has {counts['taxa']:,} taxa, {counts['facts']:,} trait records "
                f"(MeasurementOrFact) and {counts['places']:,} places (Distribution) of release {version}.")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<eml:eml xmlns:eml="eml://ecoinformatics.org/eml-2.1.1" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="eml://ecoinformatics.org/eml-2.1.1 http://rs.gbif.org/schema/eml-gbif-profile/1.2/eml.xsd"
         packageId="{escape(release_iri(version))}" system="https://flopo.phenomebrowser.net" xml:lang="eng">
  <dataset>
    <alternateIdentifier>{escape(release_iri(version))}</alternateIdentifier>
    <title xml:lang="eng">{escape(TITLE)}, version {escape(version)}</title>
    <creator>
      <individualName><givenName>{escape(given)}</givenName><surName>{escape(family)}</surName></individualName>
      <organizationName>{escape(PUBLISHER)}</organizationName>
      <userId directory="https://orcid.org/">{escape(orcid.rsplit('/', 1)[-1])}</userId>
    </creator>
    <metadataProvider>
      <individualName><givenName>{escape(given)}</givenName><surName>{escape(family)}</surName></individualName>
      <organizationName>{escape(PUBLISHER)}</organizationName>
    </metadataProvider>
    <pubDate>{escape(meta.get('date') or date.today().isoformat())}</pubDate>
    <language>eng</language>
    <abstract><para>{escape(abstract)}</para></abstract>
    <keywordSet>
{keywords}
      <keywordThesaurus>N/A</keywordThesaurus>
    </keywordSet>
    <intellectualRights>
      <para>This work is licensed under a <ulink url="{escape(LICENSE)}"><citetitle>{escape(LICENSE_NAME)}</citetitle></ulink>. The sentences quoted from the sources are included so that annotations can be checked; rights in them remain with the sources.</para>
    </intellectualRights>
    <distribution scope="document">
      <online><url function="information">https://flopo.phenomebrowser.net/</url></online>
    </distribution>
    <coverage>
      <taxonomicCoverage>
        <generalTaxonomicCoverage>Plants described in the floras of the atlas.</generalTaxonomicCoverage>
        <taxonomicClassification><taxonRankName>kingdom</taxonRankName><taxonRankValue>Plantae</taxonRankValue></taxonomicClassification>
      </taxonomicCoverage>
    </coverage>
    <contact>
      <individualName><givenName>{escape(given)}</givenName><surName>{escape(family)}</surName></individualName>
      <organizationName>{escape(PUBLISHER)}</organizationName>
      <onlineUrl>https://flopo.phenomebrowser.net/</onlineUrl>
    </contact>
    <methods>
      <methodStep><description><para>{escape(METHOD)}</para></description></methodStep>
    </methods>
  </dataset>
  <additionalMetadata><metadata><gbif>
    <dateStamp>{escape(meta.get('date') or date.today().isoformat())}</dateStamp>
    <hierarchyLevel>dataset</hierarchyLevel>
    <citation identifier="{escape(release_iri(version))}">{escape(meta.get('citation', ''))}</citation>
  </gbif></metadata></additionalMetadata>
</eml:eml>
"""


class _Table:
    def __init__(self, cols) -> None:
        self.buffer = io.StringIO()
        self.writer = csv.writer(self.buffer, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE,
                                 escapechar=None, quotechar=None)
        self.writer.writerow([name for name, _ in cols])
        self.rows = 0

    def write(self, cells) -> None:
        self.writer.writerow([_clean(c) for c in cells])
        self.rows += 1


def build(downloads: Path, out: Path, sources: dict, meta: dict) -> dict:
    """Write the archive; returns the row counts."""

    for _row_type, cols in FILES.values():
        unknown = [t for _, t in cols if t and t not in TERMS]
        if unknown:
            raise SystemExit(f"terms not in Darwin Core / GBIF: {unknown}")
    tsv = downloads / "tsv"
    tmp = out.with_name(out.name + ".partial")
    taxa: set[str] = set()
    counts = {"taxa": 0, "facts": 0, "places": 0}
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        with archive.open("taxon.txt", "w", force_zip64=True) as raw:
            handle = io.TextIOWrapper(raw, encoding="utf-8", newline="")
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
            writer.writerow([n for n, _ in TAXON[1]])
            for row in _read(tsv / "taxa.tsv.gz"):
                name, author, ipni = row["name"], row["authorship"], row["ipni_id"]
                taxa.add(row["taxon"])
                writer.writerow([_clean(c) for c in (
                    row["taxon"], f"{name} {author}".strip(), author,
                    f"urn:lsid:ipni.org:names:{ipni}" if ipni else "", _rank(name),
                    "Plantae" if ipni else "", row["order"], row["family"],
                    name.split()[0] if _rank(name) not in ("", "genus", "family") else "",
                    "accepted", "World Checklist of Vascular Plants" if ipni else "World Flora Online",
                    row["taxon"],
                )])
                counts["taxa"] += 1
            handle.flush()
            handle.detach()
        with archive.open("measurementorfact.txt", "w", force_zip64=True) as raw:
            handle = io.TextIOWrapper(raw, encoding="utf-8", newline="")
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
            writer.writerow([n for n, _ in MOF[1]])
            for row in _read(tsv / "traits-all.tsv.gz"):
                if row["status"] == "blocked" or row["taxon"] not in taxa:
                    continue
                kind, value, unit = _value(row)
                if not value:
                    continue
                writer.writerow([_clean(c) for c in (
                    row["taxon"], row["record"], kind, value,
                    "approximately" if row["qualifier"] == "approximately" else "", unit,
                    DETERMINED_BY, METHOD, _remarks(row, sources),
                )])
                counts["facts"] += 1
            handle.flush()
            handle.detach()
        with archive.open("distribution.txt", "w", force_zip64=True) as raw:
            handle = io.TextIOWrapper(raw, encoding="utf-8", newline="")
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
            writer.writerow([n for n, _ in DISTRIBUTION[1]])
            for row in _read(tsv / "occurrences.tsv.gz"):
                if row["taxon"] not in taxa or not (row["locality"] or row["region"]):
                    continue
                region = row["region"]
                writer.writerow([_clean(c) for c in (
                    row["taxon"], f"ISO3166-2:{region}" if region else "", row["locality"] or row["verbatim_locality"],
                    region.split("-")[0] if region else "", "present",
                    sources.get(row["source"], {}).get("title") or row["source"],
                )])
                counts["places"] += 1
            handle.flush()
            handle.detach()
        archive.writestr("meta.xml", meta_xml())
        archive.writestr("eml.xml", eml_xml(meta, counts))
    tmp.replace(out)
    return counts


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("downloads", type=Path, help="the downloads directory of a release (with tsv/)")
    parser.add_argument("--out", type=Path, help="default: DOWNLOADS/dwca/flopo-trait-atlas-dwca.zip")
    parser.add_argument("--version", default="", help="release stamp (default: from downloads.json)")
    args = parser.parse_args(argv)
    listing = json.loads((args.downloads / "downloads.json").read_text()) if (args.downloads / "downloads.json").exists() else {}
    version = args.version or listing.get("release", "")
    out = args.out or args.downloads / "dwca" / "flopo-trait-atlas-dwca.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    from tools.atlas_metadata import citation_text, data_version, version_date

    version = data_version(version)
    meta = {"version": version, "date": version_date(version), "citation": citation_text(version)}
    counts = build(args.downloads, out, listing.get("sources", {}), meta)
    print(json.dumps({"archive": str(out), **counts}), file=sys.stderr)


if __name__ == "__main__":
    main()
