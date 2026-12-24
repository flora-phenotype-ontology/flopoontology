"""The atlas's own vocabulary: a definition for every term of ``browse#`` and ``annotation/``.

    python -m tools.atlas_vocabulary RELEASE_DIR            write the vocabulary into a release
    python -m tools.atlas_vocabulary --check TERMS.txt      list used terms that have no definition

The knowledge graph uses standard vocabularies where they fit (PO, PATO, FLOPO, RO, SIO, ECO, UO,
PROV, SKOS, Dublin Core). Two namespaces of its own remain:

- ``https://flopo.phenomebrowser.net/browse#`` (prefix ``fb:``): the flat record form that the
  website and the TSV tables read;
- ``https://flopo.phenomebrowser.net/annotation/``: the vocabulary of the OWL annotation modules
  (source statements, flora assertions, qualifiers, provenance).

This module gives each of their terms a type, a label, a definition (``skos:definition`` and
``IAO:0000115``) and, where a standard term has the same or a close meaning, a mapping
(``rdfs:subPropertyOf`` or ``skos:closeMatch``). The definitions of the ``fb:`` properties that
are table columns are the column descriptions of ``tools/atlas_downloads.py``, so the two never
disagree.

``build`` writes, into a release:

- ``rdf/vocabulary.nq``: the definitions as the named graph ``<BASE>graph/vocabulary``, so that
  ``DESCRIBE`` of a term (and the term's IRI) answers with its definition;
- ``web/vocabulary.ttl`` and ``web/vocabulary.html``: the vocabulary as one document, served at
  ``/vocabulary`` and at ``/browse`` (the document of the ``fb:`` hash IRIs).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

from rdflib import OWL, RDF, RDFS, XSD, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

from flopo2.saudi.iris import BASE

FB = Namespace(BASE + "browse#")
ANN = Namespace(BASE + "annotation/")
DWC = Namespace("http://rs.tdwg.org/dwc/terms/")
PROV = Namespace("http://www.w3.org/ns/prov#")
WGS84 = Namespace("http://www.w3.org/2003/01/geo/wgs84_pos#")
OBO = Namespace("http://purl.obolibrary.org/obo/")
SIO = Namespace("http://semanticscience.org/resource/")
IAO_DEFINITION = OBO.IAO_0000115
VOCABULARY = URIRef(BASE + "vocabulary")
GRAPH = BASE + "graph/vocabulary"
LICENSE = URIRef("https://creativecommons.org/licenses/by/4.0/")

# kinds
C, OP, DP, AP, I = OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty, OWL.NamedIndividual

# ---------------------------------------------------------------------------------------- fb:
# Terms of browse# that are not (only) table columns: (kind, label, definition, mappings).
# mappings: list of (predicate, object IRI).
FB_TERMS: dict[str, tuple] = {
    # classes
    "TraitRecord": (C, "trait record", "One statement of a source about a taxon, as an annotation: the plant part, "
                    "the quality or value, numbers and unit, qualifiers, the source and its words. The same IRI is "
                    "the flora assertion of the OWL annotation module (annotation:FloraAssertion).",
                    [(SKOS.closeMatch, DWC.MeasurementOrFact)]),
    "PendingStatement": (C, "pending statement", "A statement of a source that was transcribed but is not (yet) an "
                         "annotation, with the reason (fb:reason): no ontology term for the quality, an ambiguous part, ...", []),
    "Taxon": (C, "taxon", "A taxon of the atlas: an accepted name of the World Checklist of Vascular Plants (keyed by "
              "IPNI) or, outside it, of World Flora Online. It merges the names the sources print.",
              [(SKOS.closeMatch, DWC.Taxon)]),
    "Occurrence": (C, "place record", "A place where a source says a taxon grows (a country, region, mountain, ...). "
                   "It locates a named place, not a specimen.", [(SKOS.closeMatch, URIRef("http://rs.gbif.org/terms/1.0/Distribution"))]),
    "GrowthTrait": (C, "growth or cultivation record", "A flowering time, growth or cultivation value tabulated by a source "
                    "(for example drought tolerance or planting time in the Saudi guides).", [(SKOS.closeMatch, DWC.MeasurementOrFact)]),
    "MergedTrait": (C, "merged numeric trait", "One numeric range of a taxon, plant part and attribute that covers the "
                    "values of all sources (fb:member); every source value lies in it.", []),
    "Conflict": (C, "conflict", "Two records of one taxon that cannot both hold: mutually exclusive values, a statement "
                 "and its negation, or a part stated absent yet described.", []),
    "Alternative": (C, "alternative", "One of several values that a record gives as alternatives, with its own frequency "
                    "('dioecious or rarely monoecious').", []),
    "Source": (C, "source", "A flora, guide or database the atlas reads statements from.", [(SKOS.closeMatch, URIRef("http://purl.org/dc/dcmitype/Collection"))]),
    "OrganGroup": (C, "organ group", "A group of plant parts the website files records under (leaf, flower, fruit, ...).", []),
    "TraitGroup": (C, "trait group", "A group of qualities the website files records under (colour, shape, size, ...).", []),
    "Region": (C, "region", "An administrative region of Saudi Arabia (ISO 3166-2), for the Saudi sources.", []),
    # properties not in the tables, or with another domain
    "record": (OP, "has record", "Links a taxon to its trait records (the inverse of fb:taxon on records), so that a "
               "DESCRIBE of the taxon leads to them.", []),
    "inherits": (OP, "inherits record", "A record of the genus or family that a species takes over, because the species' "
                 "own source says nothing about that trait.", []),
    "member": (OP, "member", "A record that a merged trait or a conflict is made of.", [(RDFS.subPropertyOf, PROV.wasDerivedFrom)]),
    "kind": (DP, "kind", "The kind of a conflict: 'exclusive values', 'negation' or 'absent part described'.", []),
    "betweenSources": (DP, "between sources", "true when the two records of a conflict come from different sources.", []),
    "sourceCount": (DP, "source count", "Number of sources whose values a merged trait covers.", []),
    "reason": (DP, "reason", "Why a pending statement is not an annotation.", []),
    "entityText": (DP, "entity text", "The plant part as transcribed, for a pending statement.", []),
    "qualityText": (DP, "quality text", "The quality as transcribed, for a pending statement.", []),
    "printedName": (OP, "printed name", "A name of the taxon as a source prints it.", []),
    "name": (DP, "name", "The name as printed.", [(SKOS.closeMatch, DWC.verbatimIdentification)]),
    "nameStatus": (DP, "name status", "Status of a printed name in the checklist it was matched in (Accepted, Synonym, ...).",
                   [(SKOS.closeMatch, DWC.taxonomicStatus)]),
    "standardName": (DP, "standard name", "The matched checklist name, when it is spelled differently from the printed one.", []),
    "page": (DP, "page", "A page of the printed source on which the name appears.", []),
    "authorship": (DP, "authorship", "Author of the accepted name.", [(SKOS.closeMatch, DWC.scientificNameAuthorship)]),
    "family": (DP, "family", "Family of the taxon.", [(SKOS.closeMatch, DWC.family)]),
    "order": (DP, "order", "Order of a taxon; for an organ or trait group, its place in the website's lists.", []),
    "ipni": (DP, "IPNI identifier", "IPNI identifier of a name (https://www.ipni.org/n/<id>).", [(SKOS.closeMatch, DWC.scientificNameID)]),
    "wfo": (DP, "WFO identifier", "World Flora Online identifier of the taxon.", []),
    "vernacularName": (DP, "vernacular name", "A common name of the taxon (Arabic, from the NCVC guide).", [(SKOS.closeMatch, DWC.vernacularName)]),
    "nativeRange": (DP, "native range", "The native range as a source states it, as text.", []),
    "abundance": (OP, "abundance", "How common a source says the taxon is; the node carries the text and the source.", []),
    "habitat": (OP, "habitat", "Where a source says the taxon grows; the node carries the text and the source.", [(SKOS.closeMatch, DWC.habitat)]),
    "elevationMin": (DP, "lowest elevation", "Lowest elevation the sources give for the taxon, in metres.", [(SKOS.closeMatch, DWC.minimumElevationInMeters)]),
    "elevationMax": (DP, "highest elevation", "Highest elevation the sources give for the taxon, in metres.", [(SKOS.closeMatch, DWC.maximumElevationInMeters)]),
    "locality": (DP, "locality", "Name of a place, standardized where it could be.", [(SKOS.closeMatch, DWC.locality)]),
    "verbatimLocality": (DP, "verbatim locality", "The place as the source writes it.", [(SKOS.closeMatch, DWC.verbatimLocality)]),
    "featureType": (DP, "feature type", "Kind of place: country, state, province, mountain, island, ...", []),
    "region": (OP, "region", "The Saudi region (fb:Region) of a place.", []),
    "basis": (DP, "basis", "'stated' when the source names the place, 'inferred' when it follows from what the source says.", []),
    "lat": (DP, "latitude", "Latitude of the place from a gazetteer (decimal degrees, WGS 84).", [(SKOS.closeMatch, WGS84.lat)]),
    "lon": (DP, "longitude", "Longitude of the place from a gazetteer (decimal degrees, WGS 84).", [(SKOS.closeMatch, WGS84.long)]),
    "trait": (DP, "trait", "The trait as the source tabulates it (flowering, drought tolerance, ...).", [(SKOS.closeMatch, DWC.measurementType)]),
    "value": (DP, "value", "A tabulated value as text.", [(SKOS.closeMatch, DWC.measurementValue)]),
    "month": (DP, "month", "A month (1-12) of a seasonal value.", []),
    "ontologyHint": (DP, "ontology hint", "A suggested ontology term for a tabulated value, not yet checked.", []),
    "curie": (DP, "CURIE", "The compact identifier of an ontology class (PO:0025034).", [(SKOS.closeMatch, SKOS.notation)]),
    "symbol": (DP, "unit symbol", "The symbol of a unit (mm, cm, m).", []),
    "organGroup": (OP, "organ group", "Group of plant parts the website files the record or term under.", []),
    "traitGroup": (OP, "trait group", "Group of traits the website files the record or term under.", []),
    "source": (OP, "source", "The flora or database a record, place or name comes from.", [(RDFS.subPropertyOf, DCTERMS.source)]),
    "taxon": (OP, "taxon", "The taxon a record, place or name is about.", [(SKOS.closeMatch, ANN.refers_to_taxon)]),
    "text": (DP, "source text", "The words of the source that the record was made from.", [(SKOS.closeMatch, ANN.source_text), (SKOS.closeMatch, DWC.verbatimLabel)]),
    "phenotypeClass": (OP, "annotation class", "The OWL class that states the firm content of the record.", [(SKOS.closeMatch, ANN.phenotype_class)]),
    "unit": (OP, "unit", "Unit of the numbers, as a Units Ontology (UO) class (a literal where no UO class fits).", [(SKOS.closeMatch, DWC.measurementUnit)]),
    "unitSymbol": (DP, "unit symbol", "The unit as written: mm, cm, m.", []),
    "frequency": (DP, "frequency", "How often the source says the trait or alternative holds: usually, often, sometimes, rarely.", []),
    "quality": (OP, "quality", "The trait value: a PATO quality, or a FLOPO value class where PATO has none.", []),
    "extentUnit": (OP, "extent unit", "Unit of the extent of a state, as a UO class.", []),
    # the words of the source for a part of the record
    "fromText": (DP, "from text", "The words of the first value of a relation, as in the source.", []),
    "toText": (DP, "to text", "The words of the second value of a relation, as in the source.", []),
    "connector": (DP, "connector", "The words that join the two values of a relation ('to', 'becoming').", []),
    "scopeText": (DP, "scope text", "The words that give the region of the stated organ ('beneath').", []),
    "stageText": (DP, "stage text", "The words that give the developmental stage ('in fruit').", []),
    "wholeText": (DP, "whole text", "The words that give the whole the part belongs to ('of male flowers').", []),
    "conditionText": (DP, "condition text", "The words that give the condition of the specimen ('when dry').", []),
    "countText": (DP, "count text", "The words of a count given as a word ('numerous').", []),
    "countPositionText": (DP, "count position text", "The words that give where a count applies ('on each side of the midrib').", []),
    "unitCountText": (DP, "unit count text", "The words that give a number of whorl members, series, rows, orders or turns ('5(-7)-merous').", []),
    "unitCountMinExtreme": (DP, "unit count lower extreme", "The smaller number in parentheses beside such a number ('(4-)5-merous': 4).", []),
    "unitCountMaxExtreme": (DP, "unit count upper extreme", "The larger number in parentheses beside such a number ('5(-7)-merous': 7).", []),
    "presenceText": (DP, "presence text", "The words that say a part is present in some plants only ('with or without').", []),
    "maxAtLeastExclusive": (DP, "lower bound on maximum excluded", "true when the lower bound on the largest value is itself excluded ('to more than 1.5 m').", []),
    "towardsImplied": (DP, "comparison implied", "true when the other part of a comparison is not named but implied: the same part at the opposite place ('paler beneath').", []),
}

# fb: properties whose table column name differs from a readable label
FB_LABELS = {"low": "lower value", "high": "upper value", "lowExclusive": "lower bound excluded", "highExclusive": "upper bound excluded",
             "bearer": "plant part", "attribute": "attribute", "evidence": "evidence", "context": "context sentence"}

# mappings of table-column properties
FB_MAPPINGS = {
    "evidence": [(SKOS.closeMatch, OBO.RO_0002558)],
    "low": [(SKOS.closeMatch, DWC.measurementValue)],
    "high": [(SKOS.closeMatch, DWC.measurementValue)],
}
OBJECT_COLUMNS = {"term", "iri", "local"}

# ---------------------------------------------------------------------------------- annotation/
ANN_TERMS: dict[str, tuple] = {
    "SourceStatement": (C, "source statement", "A span of the text of a source document that states something about a "
                        "taxon, with its position in the document.", [(RDFS.subClassOf, SIO.SIO_001183), (RDFS.subClassOf, PROV.Entity)]),
    "FloraAssertion": (C, "flora assertion", "What one source statement says about a taxon, as an annotation with ontology "
                       "classes: the phenotype class, qualifiers and provenance.", [(RDFS.subClassOf, SIO.SIO_001183), (RDFS.subClassOf, PROV.Entity)]),
    "ExtractionActivity": (C, "extraction activity", "The automatic step that made a flora assertion from a source statement.",
                           [(RDFS.subClassOf, PROV.Activity), (RDFS.subClassOf, SIO.SIO_000594)]),
    "SeasonContext": (C, "season context", "A season or months during which a trait holds ('flowering in spring').", []),
    "DevelopmentalStageContext": (C, "developmental stage context", "A developmental stage during, before or after which a trait holds.", []),
    "FrequencyQualifier": (C, "frequency qualifier", "How often the source says a trait holds (usually, often, rarely, ...).", []),
    "EpistemicModality": (C, "epistemic modality", "Whether the source asserts the statement or only suggests or doubts it.", []),
    "ValueQualifier": (C, "value qualifier", "How exact a stated value is (exact, approximately).", []),
    "DegreeQualifier": (C, "degree qualifier", "A degree word that modifies a value (slightly, very, broadly).", []),
    "QualitativeValueRelation": (C, "qualitative value relation", "A relation between two values that the source joins "
                                 "('ovate to oblong', 'white turning pink').", []),
    "QualitativeRelationInterpretation": (C, "qualitative relation interpretation", "How a qualitative value relation is "
                                          "read: a continuum, a temporal transition, or alternatives at the level of the taxon.", []),
    "ValueOperand": (C, "value operand", "One of several values a statement gives, with its own text and qualifiers.", []),
    # object properties
    "has_source_statement": (OP, "has source statement", "Links a flora assertion to the source statement it was made from.",
                             [(RDFS.subPropertyOf, PROV.wasDerivedFrom)]),
    "refers_to_taxon": (OP, "refers to taxon", "Links a flora assertion to the taxon it is about.", []),
    "refers_to_class_description": (OP, "refers to class description", "Links a flora assertion to a class description it refers to.", []),
    "has_frequency_qualifier": (OP, "has frequency qualifier", "The frequency qualifier of a flora assertion.", []),
    "has_epistemic_modality": (OP, "has epistemic modality", "The epistemic modality of a flora assertion.", []),
    "has_value_qualifier": (OP, "has value qualifier", "The value qualifier of a flora assertion.", []),
    "has_degree_qualifier": (OP, "has degree qualifier", "The degree qualifier of a flora assertion.", []),
    "has_qualitative_value_relation": (OP, "has qualitative value relation", "Links a flora assertion to the relation between two values it states.", []),
    "qualitative_relation_interpretation": (OP, "qualitative relation interpretation", "How a qualitative value relation is read.", []),
    "has_value_operand": (OP, "has value operand", "Links a flora assertion to one of the values it gives.", []),
    "qualitative_from_operand": (OP, "from operand", "The first operand of a qualitative value relation.", []),
    "qualitative_to_operand": (OP, "to operand", "The second operand of a qualitative value relation.", []),
    "present_during": (OP, "present during", "A quality holds during a season or period.", []),
    "present_during_developmental_stage": (OP, "present during developmental stage", "A quality holds during a developmental stage.", []),
    "present_before_developmental_stage": (OP, "present before developmental stage", "A quality holds before a developmental stage ('before flowering').", []),
    "present_after_developmental_stage": (OP, "present after developmental stage", "A quality holds after a developmental stage ('after anthesis').", []),
    "has_value_unit": (OP, "has value unit", "The unit (a UO class) of a quality's magnitude.", []),
    "in_geographic_context": (OP, "in geographic context", "A quality holds in a geographic region.", []),
    "phenotype_class": (AP, "phenotype class", "Links a flora assertion to its annotation class, the OWL class that states its firm content.", []),
    "qualitative_from_value": (AP, "from value", "The first value (a PATO or FLOPO class) of a qualitative value relation.", []),
    "qualitative_to_value": (AP, "to value", "The second value of a qualitative value relation.", []),
    "operand_value": (AP, "operand value", "The value (an ontology class) of a value operand.", []),
    "bearer_scope_outer_bearer": (AP, "stated organ", "The organ the source names, when the trait is located in a region of it.", []),
    "bearer_scope_class": (AP, "scope class", "That region of the stated organ.", []),
    # datatype properties
    "has_magnitude": (DP, "has magnitude", "The numeric value or range of a quality, as a data range of xsd:decimal.", []),
    "start_month": (DP, "start month", "First month (1-12) of a season context.", []),
    "end_month": (DP, "end month", "Last month (1-12) of a season context.", []),
    # annotation properties with literal values
    "source_text": (AP, "source text", "The words of the source a statement or assertion was made from.", [(SKOS.closeMatch, SIO.SIO_000300)]),
    "source_start": (AP, "source start", "Character offset at which the words start in the transcribed text of the source.", []),
    "source_end": (AP, "source end", "Character offset at which the words end in the transcribed text of the source.", []),
    "document_start": (AP, "document start", "Character offset at which the statement starts in the source document.", []),
    "document_end": (AP, "document end", "Character offset at which the statement ends in the source document.", []),
    "source_document": (AP, "source document", "The source document a statement comes from.", []),
    "source_segment_index": (AP, "segment index", "Zero-based occurrence of the statement's text within one source document.", []),
    "source_collection": (AP, "source collection", "Key of the flora or database a source document belongs to.", []),
    "source_identifier": (AP, "source identifier", "Identifier of the source document within its collection (for example "
                          "wfo:wfo-0000611279, the World Flora Online taxon whose description was read).", [(RDFS.subPropertyOf, DCTERMS.identifier)]),
    "language": (AP, "language", "Language of the source text (ISO 639-1).", [(RDFS.subPropertyOf, DCTERMS.language)]),
    "sentence_index": (AP, "sentence index", "Index of the sentence in the source document.", []),
    "source_statement": (AP, "source statement", "Identifier of a source statement.", []),
    "formal_assertion": (AP, "formal assertion", "Identifier of a flora assertion.", []),
    "extractor": (AP, "extractor", "The program or language model that transcribed the statement (for example "
                  "qwen3.8-27b_wfo_transcription). See prov:wasAssociatedWith of the extraction activity for the agent.", []),
    "mapping_provenance": (AP, "mapping provenance", "How a part of the annotation was matched to an ontology term "
                           "(for example \"bearer: exact PO label/EXACT synonym 'style' -> PO_0009074\").", []),
    "logical_status": (AP, "logical status", "How the assertion enters the taxon's OWL axioms: 'strict_taxon_axiom' "
                       "(the taxon is a subclass of 'has phenotype some' its class) or why it does not.", []),
    "modality_cue": (AP, "modality cue", "The words that set the epistemic modality ('probably', 'said to be').", []),
    "season_text": (AP, "season text", "The words that give a season.", []),
    "hemisphere": (AP, "hemisphere", "Hemisphere a season context refers to.", []),
    "developmental_stage_text": (AP, "developmental stage text", "The words that give a developmental stage.", []),
    "curation_status": (AP, "curation status", "Status of the assertion in curation.", []),
    "confidence": (AP, "confidence", "Confidence of the extraction, where the extractor gives one.", []),
    "part_text": (AP, "part text", "The words that name a part restriction ('with white hairs').", []),
    "bearer_scope_mode": (AP, "scope mode", "How the scope restricts the stated organ.", []),
    "bearer_scope_text": (AP, "scope text", "The words that give the scope ('beneath').", []),
    "bearer_scope_start": (AP, "scope start", "Character offset of the scope words.", []),
    "bearer_scope_end": (AP, "scope end", "Character offset after the scope words.", []),
    "qualitative_from_text": (AP, "from text", "The words of the first value of a relation.", []),
    "qualitative_from_start": (AP, "from start", "Character offset of the first value.", []),
    "qualitative_from_end": (AP, "from end", "Character offset after the first value.", []),
    "qualitative_to_text": (AP, "to text", "The words of the second value of a relation.", []),
    "qualitative_to_start": (AP, "to start", "Character offset of the second value.", []),
    "qualitative_to_end": (AP, "to end", "Character offset after the second value.", []),
    "qualitative_connector_text": (AP, "connector text", "The words that join the two values ('to', 'becoming').", []),
    "qualitative_connector_start": (AP, "connector start", "Character offset of the connector.", []),
    "qualitative_connector_end": (AP, "connector end", "Character offset after the connector.", []),
    "operand_index": (AP, "operand index", "Position of a value operand among the values of its statement.", []),
    "operand_text": (AP, "operand text", "The words of a value operand.", []),
    "operand_start": (AP, "operand start", "Character offset of a value operand.", []),
    "operand_end": (AP, "operand end", "Character offset after a value operand.", []),
    "operand_degree_qualifier": (AP, "operand degree qualifier", "Degree qualifier of a value operand.", []),
    "operand_value_qualifier": (AP, "operand value qualifier", "Value qualifier of a value operand.", []),
    "operand_frequency_qualifier": (AP, "operand frequency qualifier", "Frequency qualifier of a value operand.", []),
    "operand_qualifier_text": (AP, "operand qualifier text", "The words of an operand's qualifier.", []),
    "operand_qualifier_start": (AP, "operand qualifier start", "Character offset of an operand's qualifier.", []),
    "operand_qualifier_end": (AP, "operand qualifier end", "Character offset after an operand's qualifier.", []),
}

# Individuals of annotation/: values of the qualifier classes and seasons. (local name -> class, label, definition)
ANN_INDIVIDUALS: dict[str, tuple] = {
    "unspecified": ("FrequencyQualifier", "unspecified", "The source gives no frequency: the trait is stated to hold."),
    "usually": ("FrequencyQualifier", "usually", "The source says the trait usually holds."),
    "often": ("FrequencyQualifier", "often", "The source says the trait often holds."),
    "sometimes": ("FrequencyQualifier", "sometimes", "The source says the trait sometimes holds."),
    "occasionally": ("FrequencyQualifier", "occasionally", "The source says the trait occasionally holds."),
    "rarely": ("FrequencyQualifier", "rarely", "The source says the trait rarely holds."),
    "asserted": ("EpistemicModality", "asserted", "The source states it as a fact."),
    "exact": ("ValueQualifier", "exact", "The value is given without a word of approximation."),
    "approximately": ("ValueQualifier", "approximately", "The value is given as approximate ('about', 'c.', '±')."),
    "unmodified": ("DegreeQualifier", "unmodified", "No degree word modifies the value."),
    "broadly": ("DegreeQualifier", "broadly", "The source modifies the value with the degree word 'broadly'."),
    "completely": ("DegreeQualifier", "completely", "The source modifies the value with the degree word 'completely'."),
    "deeply": ("DegreeQualifier", "deeply", "The source modifies the value with the degree word 'deeply'."),
    "densely": ("DegreeQualifier", "densely", "The source modifies the value with the degree word 'densely'."),
    "finely": ("DegreeQualifier", "finely", "The source modifies the value with the degree word 'finely'."),
    "moderately": ("DegreeQualifier", "moderately", "The source modifies the value with the degree word 'moderately'."),
    "narrowly": ("DegreeQualifier", "narrowly", "The source modifies the value with the degree word 'narrowly'."),
    "shallowly": ("DegreeQualifier", "shallowly", "The source modifies the value with the degree word 'shallowly'."),
    "shortly": ("DegreeQualifier", "shortly", "The source modifies the value with the degree word 'shortly'."),
    "slightly": ("DegreeQualifier", "slightly", "The source modifies the value with the degree word 'slightly'."),
    "sparsely": ("DegreeQualifier", "sparsely", "The source modifies the value with the degree word 'sparsely'."),
    "very": ("DegreeQualifier", "very", "The source modifies the value with the degree word 'very'."),
    "continuum": ("QualitativeRelationInterpretation", "continuum", "The values are two ends of a range of forms ('ovate to oblong')."),
    "temporal_transition": ("QualitativeRelationInterpretation", "temporal transition", "The value changes over time ('white turning pink')."),
    "taxon_level_alternatives": ("QualitativeRelationInterpretation", "taxon-level alternatives", "Different plants of the taxon have one or the other value."),
    "spring_season": ("SeasonContext", "spring", "The spring season."),
    "summer_season": ("SeasonContext", "summer", "The summer season."),
    "autumn_season": ("SeasonContext", "autumn", "The autumn season."),
    "winter_season": ("SeasonContext", "winter", "The winter season."),
    "wet_season": ("SeasonContext", "wet season", "The wet (rainy) season."),
    "dry_season": ("SeasonContext", "dry season", "The dry season."),
}


def _column_terms() -> dict[str, tuple]:
    """fb: properties that are table columns, defined by their column description."""

    from tools import atlas_downloads as d

    out: dict[str, tuple] = {}
    for columns in (d.TRAIT_COLUMNS, d.OCCURRENCE_COLUMNS, d.GROWTH_COLUMNS, d.TAXON_COLUMNS, d.NAME_COLUMNS, d.TERM_COLUMNS):
        for name, prop, kind, text in columns:
            if not prop or not prop.startswith(str(FB)):
                continue
            local = prop[len(str(FB)):]
            if local in out or local in FB_TERMS:
                continue
            label = FB_LABELS.get(local, re.sub(r"(?<!^)(?=[A-Z])", " ", local).lower())
            out[local] = (OP if kind in OBJECT_COLUMNS else DP, label, text, FB_MAPPINGS.get(local, []))
    return out


def terms() -> dict[URIRef, tuple]:
    """Every defined term: IRI -> (kind, label, definition, mappings, extra)."""

    out: dict[URIRef, tuple] = {}
    for local, (kind, label, text, maps) in {**_column_terms(), **FB_TERMS}.items():
        out[FB[local]] = (kind, label, text, maps, None)
    for local, (kind, label, text, maps) in ANN_TERMS.items():
        out[ANN[local]] = (kind, label, text, maps, None)
    for local, (cls, label, text) in ANN_INDIVIDUALS.items():
        out[ANN[local]] = (I, label, text, [], ANN[cls])
    return out


def graph() -> Graph:
    g = Graph()
    for prefix, ns in (("fb", FB), ("annotation", ANN), ("dwc", DWC), ("prov", PROV), ("skos", SKOS),
                       ("dcterms", DCTERMS), ("obo", OBO), ("sio", SIO), ("wgs84", WGS84)):
        g.bind(prefix, ns)
    g.add((VOCABULARY, RDF.type, OWL.Ontology))
    g.add((VOCABULARY, DCTERMS.title, Literal("FLOPO Trait Atlas vocabulary", lang="en")))
    g.add((VOCABULARY, DCTERMS.description, Literal(
        "The terms of the FLOPO Trait Atlas knowledge graph that are not taken from a standard vocabulary: the flat "
        "record form (prefix fb:, " + str(FB) + ") and the annotation vocabulary (" + str(ANN) + ").", lang="en")))
    g.add((VOCABULARY, DCTERMS.license, LICENSE))
    g.add((VOCABULARY, DCTERMS.creator, URIRef("https://orcid.org/0000-0001-8149-5890")))
    g.add((VOCABULARY, URIRef("http://purl.org/vocab/vann/preferredNamespaceUri"), Literal(str(FB))))
    g.add((VOCABULARY, URIRef("http://purl.org/vocab/vann/preferredNamespacePrefix"), Literal("fb")))
    for term, (kind, label, text, maps, cls) in terms().items():
        g.add((term, RDF.type, kind))
        if cls is not None:
            g.add((term, RDF.type, cls))
        g.add((term, RDFS.label, Literal(label, lang="en")))
        g.add((term, SKOS.definition, Literal(text, lang="en")))
        g.add((term, IAO_DEFINITION, Literal(text, lang="en")))
        g.add((term, RDFS.isDefinedBy, VOCABULARY))
        for predicate, obj in maps:
            g.add((term, predicate, obj))
    return g


def _anchor(term: str) -> str:
    return ("fb-" + term[len(str(FB)):]) if term.startswith(str(FB)) else ("annotation-" + term[len(str(ANN)):])


def html_page(g: Graph) -> str:
    rows = {"fb": [], "annotation": []}
    names = {C: "class", OP: "object property", DP: "datatype property", AP: "annotation property", I: "individual"}
    for term, (kind, label, text, maps, cls) in sorted(terms().items(), key=lambda kv: str(kv[0]).lower()):
        group = "fb" if str(term).startswith(str(FB)) else "annotation"
        short = ("fb:" + str(term)[len(str(FB)):]) if group == "fb" else ("annotation:" + str(term)[len(str(ANN)):])
        mapped = "; ".join(f"{g.namespace_manager.normalizeUri(p)} <a href=\"{html.escape(str(o))}\">{html.escape(g.namespace_manager.normalizeUri(o))}</a>"
                           for p, o in maps)
        what = names[kind] + (f" ({html.escape(g.namespace_manager.normalizeUri(cls))})" if cls is not None else "")
        rows[group].append(
            f'<tr id="{_anchor(str(term))}"><td><code>{html.escape(short)}</code><br><small>{html.escape(str(term))}</small></td>'
            f"<td>{html.escape(label)}</td><td>{what}</td><td>{html.escape(text)}{'<br><small>' + mapped + '</small>' if mapped else ''}</td></tr>")
    table = lambda r: ("<table><thead><tr><th>Term</th><th>Label</th><th>Kind</th><th>Definition</th></tr></thead><tbody>"
                       + "\n".join(r) + "</tbody></table>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>FLOPO Trait Atlas vocabulary</title>
<link rel="alternate" type="text/turtle" href="vocabulary.ttl">
<link rel="license" href="{LICENSE}">
<style>body{{font:15px/1.45 system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 1em;color:#222}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:.4em;vertical-align:top;text-align:left}}
code{{font-size:13px}}small{{color:#666}}tr:target{{background:#fff7d6}}</style></head><body>
<p><a href="./">FLOPO Trait Atlas</a></p>
<h1>FLOPO Trait Atlas vocabulary</h1>
<p>The atlas uses standard vocabularies where they fit: the Plant Ontology, PATO and FLOPO for plant parts and
qualities, RO, SIO, ECO, UO, PROV-O, SKOS and Dublin Core. This page defines the terms of its own two namespaces.
The same definitions are in <a href="vocabulary.ttl">vocabulary.ttl</a> (Turtle), in the SPARQL endpoint (graph
<code>{GRAPH}</code>), and at each term's IRI. Mappings to standard terms are given as <code>rdfs:subPropertyOf</code>
(same meaning, narrower) or <code>skos:closeMatch</code> (similar meaning). Licence: CC BY 4.0.</p>
<h2 id="fb">The record form: <code>{FB}</code> (prefix <code>fb:</code>)</h2>
<p>The flat form of the records that the website and the TSV tables read.</p>
{table(rows['fb'])}
<h2 id="annotation">The annotation vocabulary: <code>{ANN}</code></h2>
<p>The vocabulary of the OWL annotation modules: source statements, flora assertions, their qualifiers and provenance.</p>
{table(rows['annotation'])}
</body></html>
"""


def check(used_file: Path) -> list[str]:
    """Terms of the two namespaces named in ``used_file`` (one IRI per line, or ``<iri>`` with counts)
    that have no definition."""

    defined = {str(t) for t in terms()}
    missing = []
    for line in used_file.read_text().splitlines():
        match = re.search(r"<?(https://flopo\.phenomebrowser\.net/(?:browse#|annotation/)[^>\s/]+)>?", line)
        if match and match[1] not in defined and not match[1].endswith(("browse#", "annotation/")):
            local = match[1].rsplit("#", 1)[-1] if "#" in match[1] else match[1].rsplit("/", 1)[-1]
            if match[1].startswith(str(FB)) and re.match(r"(organ|trait)-", local):
                continue  # organ and trait groups: individuals of fb:OrganGroup / fb:TraitGroup, labelled in the vocab graph
            missing.append(match[1])
    return sorted(set(missing))


def build(release: Path) -> dict:
    g = graph()
    (release / "rdf").mkdir(exist_ok=True)
    target = release / "rdf" / "vocabulary.nq"
    with target.open("w", encoding="utf-8") as out:
        for s, p, o in g:
            out.write(f"{s.n3()} {p.n3()} {o.n3()} <{GRAPH}> .\n")
    (release / "web").mkdir(exist_ok=True)
    (release / "web" / "vocabulary.ttl").write_text(g.serialize(format="turtle"), encoding="utf-8")
    (release / "web" / "vocabulary.html").write_text(html_page(g), encoding="utf-8")
    return {"terms": len(terms()), "triples": len(g), "file": str(target)}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("release", nargs="?", type=Path)
    parser.add_argument("--check", type=Path, help="file of used term IRIs; prints those without a definition")
    args = parser.parse_args(argv)
    if args.check:
        missing = check(args.check)
        print("\n".join(missing))
        print(f"{len(missing)} used terms without a definition", file=sys.stderr)
        raise SystemExit(1 if missing else 0)
    print(json.dumps(build(args.release)))


if __name__ == "__main__":
    main()
