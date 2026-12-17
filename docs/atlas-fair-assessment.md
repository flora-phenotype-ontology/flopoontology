# FAIR assessment of the FLOPO Trait Atlas (https://flopo.phenomebrowser.net)

Assessed 17 December 2026 against live release 20261216-1441 (545 M triples), by requests to the
live site and its SPARQL endpoint. Every finding below comes from a request whose answer was seen;
what was not checked is listed at the end.

## Summary

| Principle | Verdict | Main gap |
|---|---|---|
| Findable | partly | no DOI or archive, not listed in any registry, no robots.txt or sitemap |
| Accessible | mostly | metadata disappear when the site does (no archived copy) |
| Interoperable | partly | two home-made vocabularies (`browse#`, `annotation/`) with no definitions |
| Reusable | mostly | no trait-community format (Darwin Core, ETS); sources and extractor are strings |

The atlas is already well above the usual research website: its IRIs resolve to RDF, the
metadata are machine-readable (VoID, DCAT, schema.org, CSV on the Web, CITATION.cff), the licence
is explicit, and every annotation carries its source sentence and evidence code.

## Findings, by principle

### Findable

- **F1 identifiers.** Releases, records, taxa and annotation classes have HTTP IRIs under the
  group's own domain (`/release/<stamp>`, `/flora-assertion/<hash>`, `/taxon/ipni-<id>`). They are
  not managed by a persistent-identifier service; the namespace was moved on 16 Dec 2026, and
  resolution depends on one DNS record and one proxy (borg-server). No DOI.
- **F2 rich metadata.** Yes: `void.ttl` (VoID + DCAT 3, one distribution per file with size and
  SHA-256), `dataset.jsonld` (schema.org Dataset, also embedded in the landing page),
  `csv-metadata.json`, `CITATION.cff`, `versions.json`.
- **F3 metadata name the data.** Yes: distributions list their URLs and checksums.
- **F4 indexed.** No. `robots.txt` and `sitemap.xml` return 404. All pages after the landing page
  are `#/` routes, which search engines and Google Dataset Search do not crawl, so per-taxon
  pages are invisible. No entry in DataCite/Zenodo, FAIRsharing, re3data or GBIF.

### Accessible

- **A1 standard protocol.** Yes: https; content negotiation (Turtle for `Accept: text/turtle`,
  303 to the browser page otherwise); public SPARQL with CORS; the old
  `http://phenomebrowser.net/flopo/…` IRIs still resolve.
- **A1.2 authentication.** None needed.
- **A2 metadata outlive the data.** No. Nothing is archived elsewhere; `versions.json` lists
  older releases but their files are no longer served. Minor: `/downloads/` gives 403 (the file
  list is in `downloads.json` and on the Downloads page).

### Interoperable

- **I1 formal language.** Yes: RDF/OWL, N-Quads, TSV described by CSV on the Web.
- **I2 FAIR vocabularies.** Mixed. Good use of PO, PATO, FLOPO, RO, SIO, ECO, UO, PROV, SKOS.
  But:
  - 22 `https://flopo.phenomebrowser.net/browse#…` properties and classes (taxon, quality,
    bearer, organGroup, low/high, status, Taxon, TraitRecord, …) have no labels or definitions,
    and their document `/browse` returns 404.
  - `annotation/…` properties dereference, but only to `rdf:type owl:AnnotationProperty`: no
    label, no definition.
  - Several `browse#` properties repeat `annotation/` ones (`browse#taxon` =
    `annotation/refers_to_taxon`, `browse#phenotypeClass` = `annotation/phenotype_class`,
    `browse#text` = `annotation/source_text`) without a declared mapping.
- **I3 qualified references.** Taxa are linked well (skos:exactMatch to IPNI, WFO and POWO).
  Sources are not: a source document carries only the string `"wfo:wfo-0000611279"`, with no URL
  of the treatment, and source collections have a title but no URL, DOI or licence.

### Reusable

- **R1.1 licence.** Clear: CC BY 4.0 for annotations, CC0 for FLOPO, rights in quoted source
  sentences stay with the sources (in `usageInfo`, LICENSE.txt and `<link rel="license">`). Not
  recorded per source collection.
- **R1.2 provenance.** Rich (PROV derivation and activity, ECO evidence, character offsets in the
  source, mapping steps), but much of it as free strings: the extractor is the literal
  `"qwen3.8-27b_wfo_transcription"`, not a software agent with a version, and 47.5 M
  `mapping_provenance` triples are prose.
- **R1.3 community standards.** No export in the formats trait users load: Darwin Core Archive
  (MeasurementOrFact) or the Ecological Trait-data Standard; not published through GBIF.

## Recommendations, most gain for least work first

1. **Archive each release with a DOI** (Zenodo: the downloads, 9.4 GB, plus `void.ttl`; one
   concept DOI for all versions). Fixes F1, A2 and most of F4. A deposit publishes, so this is
   Robert's step.
2. **Define the home-made vocabulary.** Publish one OWL file for the `browse#` and `annotation/`
   terms with labels, definitions and `owl:equivalentProperty`/`rdfs:subPropertyOf` to SIO, RO,
   DC or Darwin Core, and serve it at `/browse` and the `annotation/` IRIs. Fixes I2.
3. **Make it crawlable and registered.** `robots.txt`, a sitemap of taxon pages, path URLs
   (`/taxon/…` in HTML) instead of `#/` routes, with a Bioschemas `Taxon`/`Dataset` block per
   page; register in FAIRsharing and re3data. Fixes F4.
4. **Link the sources.** Give each source document the URL or DOI of its treatment (WFO, POWO,
   Plazi treatments have them), each collection its URL and licence, and the extractor a
   `prov:SoftwareAgent` with model and version. Fixes I3 and R1.2.
5. **Darwin Core Archive / ETS export, published through GBIF.** Fixes R1.3 and adds the
   biodiversity audience to F4.
6. **Write down the identifier policy** (record IRIs stay, old namespaces keep redirecting) on
   the About page.

## Not checked

- An automated score (F-UJI) was not run.
- Whether record IRIs stay the same from one release to the next.
- Whether Google already indexes any of the site.
