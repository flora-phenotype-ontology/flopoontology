# Registry entries for the FLOPO Trait Atlas

Prepared 2026-12-17 for submission by Robert Hoehndorf (submitting needs his login; nothing here has
been submitted). Each section gives the fields the registry's form asks for.

## FAIRsharing (https://fairsharing.org, "Add content" → Database)

| Field | Value |
|---|---|
| Name | FLOPO Trait Atlas |
| Abbreviation | FLOPO Atlas |
| Homepage | https://flopo.phenomebrowser.net/ |
| Description | Plant traits from the descriptions in floras, as ontology annotations. Every statement of a flora about a plant is an annotation with a plant part (Plant Ontology) and a quality (PATO or the Flora Phenotype Ontology), linked to the taxon (IPNI, WCVP) and to the sentence it was read from. Served as linked data with a SPARQL endpoint, bulk downloads (N-Quads, TSV, Darwin Core Archive) and one page per taxon. |
| Record type | Repository / knowledgebase |
| Status | Ready |
| Subjects | Botany; Plant Anatomy; Taxonomy; Biodiversity |
| Domains | Phenotype; Morphology; Ontology and terminology; Annotation |
| Taxonomic range | Viridiplantae |
| Licence | CC BY 4.0 (data); CC0 1.0 (FLOPO) |
| Standards used | Plant Ontology, PATO, FLOPO, Units of Measurement Ontology, RO, OWL, RDF, SPARQL, PROV-O, VoID, DCAT, Darwin Core, Bioschemas Taxon |
| Access | SPARQL https://flopo.phenomebrowser.net/sparql; downloads https://flopo.phenomebrowser.net/downloads/; VoID https://flopo.phenomebrowser.net/void.ttl |
| Identifier schema | HTTP IRIs under https://flopo.phenomebrowser.net/ (records, taxa, sources); DOI per version (Zenodo) once archived |
| Contact | Robert Hoehndorf, ORCID 0000-0001-8149-5890 |
| Organisation | Bio-Ontology Research Group, KAUST (maintainer; funder) |
| Publication | Hoehndorf R et al. (2016) The flora phenotype ontology (FLOPO). J Biomed Semantics 7:65. doi:10.1186/s13326-016-0107-8 |
| Related records | FLOPO (FAIRsharing record of the ontology, if present); Plant Ontology; PATO |

## re3data (https://www.re3data.org/suggest)

The suggestion form asks for name, URL, a short description and the submitter's e-mail; re3data then
curates the record. Use the name, URL and description above, and add:

- Content types: structured text, structured graphics (none), databases, standard office documents (TSV)
- Data access: open; data upload: closed (curated by the group)
- Persistent identifiers: DOI (Zenodo), HTTP IRIs
- APIs: SPARQL, file download, content negotiation (Turtle, N-Triples, JSON-LD on every IRI)
- Metadata standards: DCAT, VoID, DataCite (Zenodo), Darwin Core, schema.org/Bioschemas

## GBIF (optional, through an IPT or the GBIF registry)

The Darwin Core Archive at `downloads/dwca/flopo-trait-atlas-dwca.zip` validates against the Darwin
Core text guide (checked with python-dwca-reader, 2026-12-17). Publishing on GBIF needs an endorsed
publishing organisation (KAUST is not one yet: endorsement by a GBIF node or the GBIF secretariat for
countries without a node, which includes Saudi Arabia) and is a decision for Robert. A checklist dataset
with MeasurementOrFact and Distribution extensions is the matching GBIF dataset type.

## Google Dataset Search

Nothing to submit: it reads the schema.org `Dataset` in the site's start page (dataset.jsonld) and the
sitemap. Check after the next crawl at https://datasetsearch.research.google.com/ (search "FLOPO Trait Atlas").
