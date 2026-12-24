from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    Union
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.11.0"
version = "None"


class ConfiguredBaseModel(BaseModel):
    model_config = ConfigDict(
        serialize_by_alias = True,
        validate_by_name = True,
        validate_assignment = True,
        validate_default = True,
        extra = "forbid",
        arbitrary_types_allowed = True,
        use_enum_values = True,
        strict = False,
    )





class LinkMLMeta(RootModel):
    root: dict[str, Any] = {}
    model_config = ConfigDict(frozen=True)

    def __getattr__(self, key:str):
        return getattr(self.root, key)

    def __getitem__(self, key:str):
        return self.root[key]

    def __setitem__(self, key:str, value):
        self.root[key] = value

    def __contains__(self, key:str) -> bool:
        return key in self.root


linkml_meta = LinkMLMeta({'default_prefix': 'flopo_trait',
     'default_range': 'string',
     'description': 'LinkML schema for ontology-grounded extraction of plant '
                    'phenotype assertions from flora descriptions. It is the '
                    'single contract for both extraction engines (Graph-RAG and '
                    'SPIRES+OAK), drives structured/validated LLM output, and '
                    'generates the curated-database DDL. Each TraitAssertion is '
                    'one entity-quality flora assertion for a taxon, grounded to '
                    'PO (entity) and PATO (quality) — optionally a TO trait and a '
                    'UO unit — with the source span for provenance. The '
                    '``annotators`` annotations make this directly usable as an '
                    'OntoGPT/SPIRES template (OAK grounds the named slots against '
                    'the listed ontologies).',
     'id': 'http://phenomebrowser.net/flopo/flopo-trait',
     'imports': ['linkml:types'],
     'license': 'https://creativecommons.org/publicdomain/zero/1.0/',
     'name': 'flopo-trait',
     'prefixes': {'BFO': {'prefix_prefix': 'BFO',
                          'prefix_reference': 'http://purl.obolibrary.org/obo/BFO_'},
                  'BSPO': {'prefix_prefix': 'BSPO',
                           'prefix_reference': 'http://purl.obolibrary.org/obo/BSPO_'},
                  'BTERM': {'prefix_prefix': 'BTERM',
                            'prefix_reference': 'http://phenomebrowser.net/flopo/botanical-term/'},
                  'ENVO': {'prefix_prefix': 'ENVO',
                           'prefix_reference': 'http://purl.obolibrary.org/obo/ENVO_'},
                  'FLOPO': {'prefix_prefix': 'FLOPO',
                            'prefix_reference': 'http://purl.obolibrary.org/obo/FLOPO_'},
                  'FLOPOAC': {'prefix_prefix': 'FLOPOAC',
                              'prefix_reference': 'http://phenomebrowser.net/flopo/annotation-class/'},
                  'FLOPOANN': {'prefix_prefix': 'FLOPOANN',
                               'prefix_reference': 'http://phenomebrowser.net/flopo/annotation/'},
                  'PATO': {'prefix_prefix': 'PATO',
                           'prefix_reference': 'http://purl.obolibrary.org/obo/PATO_'},
                  'PO': {'prefix_prefix': 'PO',
                         'prefix_reference': 'http://purl.obolibrary.org/obo/PO_'},
                  'PROV': {'prefix_prefix': 'PROV',
                           'prefix_reference': 'http://www.w3.org/ns/prov#'},
                  'RO': {'prefix_prefix': 'RO',
                         'prefix_reference': 'http://purl.obolibrary.org/obo/RO_'},
                  'SIO': {'prefix_prefix': 'SIO',
                          'prefix_reference': 'http://semanticscience.org/resource/SIO_'},
                  'TO': {'prefix_prefix': 'TO',
                         'prefix_reference': 'http://purl.obolibrary.org/obo/TO_'},
                  'UO': {'prefix_prefix': 'UO',
                         'prefix_reference': 'http://purl.obolibrary.org/obo/UO_'},
                  'flopo_trait': {'prefix_prefix': 'flopo_trait',
                                  'prefix_reference': 'http://phenomebrowser.net/flopo/flopo-trait/'},
                  'linkml': {'prefix_prefix': 'linkml',
                             'prefix_reference': 'https://w3id.org/linkml/'}},
     'source_file': 'flopo2/schema/flopo_trait.yaml',
     'title': 'FLOPO 2.0 Trait Extraction Schema'} )

class PartRestrictionProperty(str, Enum):
    """
    Object properties allowed in the initial nested relational phenotype grammar.
    """
    BFO_0000051 = "BFO_0000051"


class ValueOperator(str, Enum):
    """
    Logical structure of categorical values in the source text.
    """
    atomic = "atomic"
    all_of = "all_of"
    one_of = "one_of"


class QualitativeRelationInterpretation(str, Enum):
    """
    Annotation-level semantics for a grounded pair of qualitative values. These values are not OWL logical operators and must never be compiled as one_of or multiple is_a axioms.
    """
    continuum = "continuum"
    taxon_level_alternatives = "taxon_level_alternatives"
    temporal_transition = "temporal_transition"


class ValueUnionScope(str, Enum):
    """
    Whether the alternatives of a one_of value share one attribute.
    """
    same_attribute = "same_attribute"
    across_attributes = "across_attributes"


class IndefiniteAmount(str, Enum):
    """
    How many, as far as a word without a number says.
    """
    few = "few"
    """
    A small number ("few", "a few", "pauci-", "peu nombreux").
    """
    several = "several"
    """
    More than two or three, not many ("several", "plusieurs").
    """
    many = "many"
    """
    A large or uncounted number ("many", "numerous", "multi-", "nombreux").
    """


class CountPositionKind(str, Enum):
    """
    The kind of place at which a count is taken.
    """
    each_side = "each_side"
    """
    On each of the two sides of an axis or organ ("on each side of the midrib", "per side").
    """
    per_node = "per_node"
    """
    At each node of an axis ("per node", "at each node").
    """
    per_axil = "per_axil"
    """
    In each axil ("per leaf axil").
    """
    at_region = "at_region"
    """
    At a named region of the organ ("at the base", "at the apex", "on the margin").
    """
    per_length = "per_length"
    """
    On a stated length of the organ ("5-7 teeth per cm", "3-5 dents pour 2 cm").
    """
    per_area = "per_area"
    """
    On a stated area of the organ ("glands 10-65 per sq. cm", "1-5 per mm2").
    """


class UnitCountKind(str, Enum):
    """
    What a unit count counts.
    """
    member_per_whorl = "member_per_whorl"
    """
    The members of each whorl of a flower ("5-merous").
    """
    series = "series"
    """
    The series in which the members of a structure stand ("3-seriate").
    """
    row = "row"
    """
    The rows in which the members of a structure stand ("in 2 rows").
    """
    order = "order"
    """
    The orders of division or branching ("2-pinnate", "branched 3 times").
    """
    turn = "turn"
    """
    The turns of a twisted or coiled part ("twisted 1.5-2 times").
    """


class SpecimenConditionKind(str, Enum):
    """
    Condition of the specimen a statement is restricted to.
    """
    dried = "dried"
    """
    Dried or pressed herbarium material ("when dry", "in sicco", "drying black").
    """
    fresh = "fresh"
    """
    Fresh or living material, said in contrast to dried material ("when fresh").
    """
    moistened = "moistened"
    """
    Wetted or soaked material ("on wetting", "when moist").
    """
    preserved = "preserved"
    """
    Material in spirit or another preservative.
    """


class NegationScope(str, Enum):
    """
    Logical target of an explicit negative phenotype assertion.
    """
    quality = "quality"
    absence = "absence"


class DevelopmentalStageRelation(str, Enum):
    """
    Temporal relation used for PO developmental-stage class restrictions.
    """
    present_during = "present_during"
    present_before = "present_before"
    """
    The state holds before the stage ("before flowering").
    """
    present_after = "present_after"
    """
    The state holds after the stage ("after anthesis").
    """


class NormalizationStatus(str, Enum):
    """
    Provenance and confidence class of an assertion's ontology normalization.
    """
    reviewed = "reviewed"
    auto = "auto"
    proposed = "proposed"
    retrieved = "retrieved"
    context_override = "context_override"
    compositional = "compositional"
    nil = "nil"


class FrequencyModifier(str, Enum):
    """
    Deprecated combined frequency, degree, and approximation vocabulary.
    """
    always = "always"
    usually = "usually"
    often = "often"
    sometimes = "sometimes"
    occasionally = "occasionally"
    rarely = "rarely"
    never = "never"
    approximately = "approximately"
    nearly = "nearly"
    almost = "almost"
    slightly = "slightly"
    very = "very"


class FrequencyQualifier(str, Enum):
    """
    Controlled frequency force; the exact source cue remains in modality_text.
    """
    universal = "universal"
    usually = "usually"
    often = "often"
    sometimes = "sometimes"
    occasionally = "occasionally"
    rarely = "rarely"
    never = "never"
    unspecified = "unspecified"


class EpistemicModality(str, Enum):
    """
    Controlled epistemic force of a flora assertion.
    """
    asserted = "asserted"
    probable = "probable"
    possible = "possible"
    uncertain = "uncertain"
    reported = "reported"


class ValueQualifier(str, Enum):
    """
    Controlled exactness or approximation of the asserted value. Approximation values are non-entailing: "nearly orbicular" and "suborbicular" are not orbicular, so an approximated operand never contributes its head value to a FAC union.
    """
    exact = "exact"
    approximately = "approximately"
    nearly = "nearly"
    almost = "almost"
    sub = "sub"
    """
    Latin sub-/semi- prefix on a value ("subglabrous", "subcordate", "suborbiculaire"). Used only when no reviewed PATO/FLOPO term exists for the prefixed form; the head value is recorded as the operand value.
    """


class DegreeQualifier(str, Enum):
    """
    Controlled degree qualifier, orthogonal to statement frequency. Every value except completely is entailing for categorical values: X qualified by it is still an instance of X, so the head value may be used in a FAC expression and the cue is kept as provenance. The axis annotation groups values that describe the same dimension; the intensity values and the width, density, extent, texture and depth values can be combined.
    """
    unmodified = "unmodified"
    slightly = "slightly"
    moderately = "moderately"
    very = "very"
    extremely = "extremely"
    completely = "completely"
    narrowly = "narrowly"
    """
    Outline relatively long for its width ("narrowly elliptic", "étroitement").
    """
    broadly = "broadly"
    """
    Outline relatively wide for its length ("broadly ovate", "largement").
    """
    densely = "densely"
    """
    High density of the covering or structures ("densely pubescent", "densément").
    """
    sparsely = "sparsely"
    """
    Low density ("sparsely hairy", "éparsement", "peu ramifié").
    """
    shortly = "shortly"
    """
    Short extent of the qualified feature ("shortly acuminate", "brièvement").
    """
    finely = "finely"
    """
    Fine texture or thin elements ("finely pubescent", "finement").
    """
    deeply = "deeply"
    """
    Great depth of incision or curvature ("deeply cordate", "profondément").
    """
    shallowly = "shallowly"
    """
    Small depth of incision ("shallowly lobed", "peu profondément").
    """


class BearerScopeMode(str, Enum):
    """
    Compilation of a positional or sub-part cue.
    """
    substituted_bearer = "substituted_bearer"
    """
    anatomical_entity is the more specific PO part (e.g. leaf lamina abaxial epidermis).
    """
    part_restriction = "part_restriction"
    """
    The outer organ stays the bearer; the part is a part_restrictions filler.
    """


class SeasonRelation(str, Enum):
    """
    Temporal relation used in the OWL phenotype class expression.
    """
    present_during = "present_during"
    happens_during = "happens_during"


class Hemisphere(str, Enum):
    """
    Explicit spatial context for interpreting named seasons.
    """
    northern = "northern"
    southern = "southern"
    tropical = "tropical"
    equatorial = "equatorial"
    unspecified = "unspecified"



class TraitExtraction(ConfiguredBaseModel):
    """
    The set of trait assertions extracted from a single text segment (one organ block of one taxon). Carries the provenance needed to trace every assertion back to its source.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait',
         'tree_root': True})

    annotation_extension_iri: Optional[str] = Field(default=None, description="""IRI of the annotation-extension ontology that defines the phenotype_class_iri targets used in this materialized record.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    source_segment_index: Optional[int] = Field(default=None, description="""Zero-based document-order occurrence within one source file. This distinguishes repeated taxon/organ/text blocks whose local character offsets are otherwise identical.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    taxon_name: Optional[str] = Field(default=None, description="""Verbatim taxon name string from the source treatment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    organ_hint: Optional[str] = Field(default=None, description="""The FlorML char-class / subheading the segment came from (anatomical prior).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    source_statements: Optional[list[SourceStatement]] = Field(default=None, description="""Lossless, first-class source statements in this segment. Every assertion must identify the statement that supports it before database or OWL serialization.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    term_mentions: Optional[list[TermMention]] = Field(default=None, description="""Botanical terminology spans detected before contextual EQ extraction.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    unresolved_spans: Optional[list[UnresolvedTraitSpan]] = Field(default=None, description="""Source spans that contain a possible trait but cannot yet be represented as a safe atomic assertion. These remain first-class audit evidence rather than being discarded.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })
    assertions: Optional[list[TraitAssertion]] = Field(default=None, description="""The trait assertions found in this segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitExtraction']} })


class SourceStatement(ConfiguredBaseModel):
    """
    A verbatim flora statement retained as evidence. Its identifier includes document and segment identity as well as offsets and text, so identical wording in different treatments remains distinct evidence.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'FLOPOANN:SourceStatement',
         'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    statement_id: str = Field(default=..., description="""Stable source-scoped identifier assigned by the provenance normalizer.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement']} })
    verbatim_text: str = Field(default=..., description="""Exact source text selected by start and end.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement']} })
    start: int = Field(default=..., description="""Zero-based inclusive offset in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: int = Field(default=..., description="""Zero-based exclusive offset in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    document_start: Optional[int] = Field(default=None, description="""Zero-based inclusive offset in the source document, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement']} })
    document_end: Optional[int] = Field(default=None, description="""Zero-based exclusive offset in the source document, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement']} })
    language: Optional[str] = Field(default=None, description="""BCP 47 language code for the retained statement.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement', 'TermMention']} })
    sentence_index: Optional[int] = Field(default=None, description="""Zero-based sentence or statement occurrence within the source segment, if known.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement']} })


class UnresolvedTraitSpan(ConfiguredBaseModel):
    """
    A verbatim candidate trait span withheld from assertion promotion because its negation, composition, bearer, modifier, or ontology interpretation is unresolved.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    start: int = Field(default=..., description="""Zero-based inclusive character offset in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: int = Field(default=..., description="""Zero-based exclusive character offset in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    surface_form: str = Field(default=..., description="""Exact source text selected by start and end.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan', 'TermMention']} })
    reason: str = Field(default=..., description="""Stable machine-readable reason the candidate was withheld.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    candidate_pato_id: Optional[str] = Field(default=None, description="""PATO identifier suggested by the lexical cue, if any.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    original_reason: Optional[str] = Field(default=None, description="""Stable unresolved reason retained before a context-specific recovery pass.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    negation_residual_reason: Optional[str] = Field(default=None, description="""Machine-readable reason a negated candidate remains unresolved.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    negation_residual_detail: Optional[str] = Field(default=None, description="""Human-readable audit detail explaining the negation residual disposition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    partial_promotion: Optional[bool] = Field(default=None, description="""True when part of this source span was promoted to one or more assertions while the retained residual still needs normalization or ontology curation.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    pending_bearer: Optional[str] = Field(default=None, description="""Bearer phrase still awaiting PO or reviewed FLOPO-local anatomy grounding.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    transcribed_entity: Optional[str] = Field(default=None, description="""Plant part as transcribed for this span, before grounding.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    transcribed_quality: Optional[str] = Field(default=None, description="""Quality as transcribed for this span, before grounding.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    promoted_po_ids: Optional[list[str]] = Field(default=None, description="""PO identifiers already promoted from a partially resolved source span.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan']} })
    extractor: str = Field(default=..., description="""Extraction implementation that produced this unresolved record.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan', 'TraitAssertion']} })


class TraitAssertion(ConfiguredBaseModel):
    """
    One grounded entity-quality statement: an anatomical entity (PO) bears a quality (PATO), optionally with a quantitative phenotype value, bearer context quality, modality, season, negation, or structured qualitative value relation, justified by a retained source statement. FAC-representable flora data is normally a source-scoped universal or qualified TBox claim, not an observation or measurement event; qualitative relations remain at the assertion level and never become taxon TBox axioms.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    phenotype_class_iri: Optional[str] = Field(default=None, description="""Authoritative semantic annotation target: the stable IRI of the equivalent OWL class expression in the FLOPO annotation extension. It is outside the FLOPO term namespace, is generated deterministically after extraction, and is required for FAC-representable materialized assertions. It is absent when qualitative_value_relation is present.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'slot_uri': 'FLOPOANN:phenotype_class'} })
    anatomical_entity: str = Field(default=..., description="""The plant anatomical structure the quality inheres in: normally a Plant Ontology class, or a reviewed FLOPO-local extension of the PO hierarchy when PO lacks the bearer.""", json_schema_extra = { "linkml_meta": {'annotations': {'annotators': {'tag': 'annotators', 'value': 'sqlite:obo:po'},
                         'prompt': {'tag': 'prompt',
                                    'value': 'The plant part or anatomical structure '
                                             'described (e.g. leaf, petal, stem, '
                                             'ovary). Prefer PO; use a FLOPO-local '
                                             'anatomy class only when it has an '
                                             'approved definition, asserted '
                                             'superclass, and any applicable parthood '
                                             'axiom.'}},
         'domain_of': ['TraitAssertion']} })
    quality: str = Field(default=..., description="""The phenotypic quality or attribute (PATO).""", json_schema_extra = { "linkml_meta": {'annotations': {'annotators': {'tag': 'annotators',
                                        'value': 'sqlite:obo:pato'},
                         'prompt': {'tag': 'prompt',
                                    'value': 'The quality, attribute, or state '
                                             'asserted of the anatomical structure '
                                             '(e.g. red, ovate, glabrous, length, '
                                             'pubescent).'}},
         'domain_of': ['TraitAssertion', 'Extent']} })
    trait: Optional[str] = Field(default=None, description="""Optional pre-composed plant trait this corresponds to (Trait Ontology).""", json_schema_extra = { "linkml_meta": {'annotations': {'annotators': {'tag': 'annotators', 'value': 'sqlite:obo:to'}},
         'domain_of': ['TraitAssertion']} })
    raw_entity_text: Optional[str] = Field(default=None, description="""Verbatim or minimally normalized entity expression emitted by the extractor.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    raw_quality_text: Optional[str] = Field(default=None, description="""Verbatim or minimally normalized quality/value expression emitted by the extractor.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_start: Optional[int] = Field(default=None, description="""Zero-based inclusive offset of the verbatim bearer mention raw_entity_text in the source segment. Provenance only: it locates the exact bearer occurrence supporting this assertion and is null when the bearer is only the record organ heading with no local mention. It is not part of any FAC / logical signature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_end: Optional[int] = Field(default=None, description="""Zero-based exclusive offset of the verbatim bearer mention raw_entity_text in the source segment. Paired with bearer_start and never part of a FAC / logical signature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    entity_mention_id: Optional[str] = Field(default=None, description="""Identifier of the terminology mention supporting anatomical_entity.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    quality_mention_ids: Optional[list[str]] = Field(default=None, description="""Identifiers of terminology mentions supporting the quality or its values.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    value_text: Optional[str] = Field(default=None, description="""Categorical/free-text value of the trait when not numeric (e.g. \"ovate\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    value_operator: Optional[ValueOperator] = Field(default=ValueOperator.atomic, description="""Derived extraction/indexing field used to construct and verify phenotype_class_iri. one_of preserves textual alternatives and must never be converted to conjunctive is_a axioms; this field is not the authoritative semantic annotation target.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'ifabsent': 'ValueOperator(atomic)'} })
    value_terms: Optional[list[str]] = Field(default=None, description="""Grounded PATO or FLOPO identifiers for atomic, conjunctive, or alternative values.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    value_operands: Optional[list[ValueOperand]] = Field(default=None, description="""Source-ordered operands of the categorical value expression, each with its own verbatim evidence and optional degree, approximation, or frequency qualifier (\"glabrous or sparsely pubescent\"). Every operand names one atomic grounded value. Operands never enter the FAC signature: when every operand carries at most an entailing degree or a frequency qualifier, the set of operand values equals value_terms (or the atomic quality) and the FAC class is unchanged. An operand with a non-entailing approximation (approximately, nearly, almost, sub) makes the assertion non-FAC-representable, so it then carries no phenotype_class_iri. When absent, value_terms alone keeps its meaning.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_container: Optional[str] = Field(default=None, description="""The bearer is part of a structure of this PO or FLOPO class: the phenotype is about the bearer parts of that structure (\"3 seeds per fruit\": seed and part_of some fruit). Part of the FAC signature when present.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_collection: Optional[bool] = Field(default=None, description="""The bearer is a collection of anatomical_entity parts (object aggregate and has_member some E): \"flowers in groups of 4-6\" is the amount 4-6 of such a collection of flowers. Part of the FAC signature when present.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_collection_size: Optional[int] = Field(default=None, description="""The bearer is a collection with exactly this many members of the anatomical_entity class (2 for \"pairs of leaflets\"): object aggregate and has_member exactly n E. Part of the FAC signature when present.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    towards: Optional[RelationalTarget] = Field(default=None, description="""The second term of a relational quality: \"style shorter than the corolla tube\" is the quality decreased length of the style towards (RO:0002503) the corolla tube. Compiled as has_quality some (Q and towards some E2); part of the FAC signature when present.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    carrier: Optional[Carrier] = Field(default=None, description="""The structure that has the quality with respect to the stated part: \"leaves alternate\" is a quality of the shoot axis towards (RO:0002503) its leaves, \"sepals connate\" a quality of the calyx towards its sepals. Derived from the part and the value (flopo2.owl.carrier), not read from the source. Compiled as has_part some (carrier and has_quality some (Q and towards some E)); part of the FAC signature when present.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_whole: Optional[QualifiedWhole] = Field(default=None, description="""The bearer is part of a structure that itself has stated qualities: \"calyx of male flowers\" is calyx and part_of some (flower and has_quality some male). Part of the FAC signature. Not used together with bearer_container.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    specimen_condition: Optional[SpecimenCondition] = Field(default=None, description="""The statement holds of the specimen in a stated condition of preservation or treatment (\"black when dry\", \"when fresh\", \"on wetting\"), not of the living plant as such. An assertion with a specimen condition carries no phenotype_class_iri, is not compiled into a taxon axiom and is not compared for conflicts.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    count_word: Optional[IndefiniteCount] = Field(default=None, description="""A count stated without a number (\"seeds numerous\", \"few-flowered\"): the counted part is present (quality present) and the word for how many is kept with its cue. The phenotype class is that of the presence; the word is not part of it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    count_position: Optional[CountPosition] = Field(default=None, description="""The count holds at each place of a kind, not for the organ as a whole (\"lateral veins 4-6 on each side of the midrib\", \"flowers 1-3 per node\"). An assertion with a count position carries no phenotype_class_iri: the number says nothing about the total.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    maximum_at_least: Optional[MaximumAtLeast] = Field(default=None, description="""\"to more than 1.5 m\", \"to at least 6 cm\": the largest plants are at least this large, and how large is not said. The assertion has no value range and no phenotype_class_iri (docs/odp/19-lower-bound-on-the-maximum.md).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    extent: Optional[Extent] = Field(default=None, description="""The measured extent of a state or relation (\"exserted 5-6 mm\", \"connate for 2 mm\", \"decurrent 3-20 mm\"). The quality of the assertion is the state; the number is not part of the phenotype class (docs/odp/20-measured-extent-of-a-state.md).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    presence_variable: Optional[PresenceVariable] = Field(default=None, description="""\"with or without stipules\", \"pedicels absent or to 0.5 mm\": the part is present in some plants of the taxon and absent in others. The quality is present; the assertion has no phenotype_class_iri (docs/odp/23-optional-part.md).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    unit_count: Optional[UnitCount] = Field(default=None, description="""A number of units that are not parts of the bearer: the members of each whorl (\"5-merous\"), series or rows (\"3-seriate\", \"in 2 rows\"), orders of division (\"2-pinnate\", \"branched 3 times\") or turns (\"twisted twice\"). The quality of the assertion is the value the number chooses (pentamerous, multiseriate, bipinnate) or the state itself; the number is not part of the phenotype class (docs/odp/26-merosity.md, 27-number-of-series-or-rows.md, 28-order-of-division.md).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    value_union_scope: Optional[ValueUnionScope] = Field(default=ValueUnionScope.same_attribute, description="""For value_operator one_of: whether the alternatives are values of one attribute (same_attribute, the default and the primary pattern: \"white or pink\") or qualities under different attributes (across_attributes, the secondary pattern: \"woody or fleshy\"). The secondary pattern is allowed only when the primary cannot apply, and requires value_operands with the verbatim \"or\" between them.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'ifabsent': 'ValueUnionScope(same_attribute)'} })
    bearer_scope: Optional[BearerScope] = Field(default=None, description="""Provenance of a positional or sub-part restriction of the named organ, such as \"beneath\", \"à la face supérieure\", \"at the apex\" or \"stellate-\". The logical content lives in anatomical_entity (bearer substituted by a more specific PO part such as leaf lamina abaxial epidermis) or in part_restrictions; this record keeps the outer organ and the exact cue so the source statement can be verified. It never participates in the FAC signature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    qualitative_value_relation: Optional[QualitativeValueRelation] = Field(default=None, description="""A source-ordered relation between two grounded categorical values. This captures a qualitative continuum, explicit taxon-level variation, or a temporal transition without pretending that the endpoints form a finite OWL union. It is a structured annotation and is deliberately excluded from FAC and reusable FLOPO class materialization.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    bearer_context_qualities: Optional[list[str]] = Field(default=None, description="""Additional PATO qualities that inhere in the same anatomical bearer and form part of the OWL phenotype class description, for example young or mature. These are conjunctive bearer qualities, not developmental-stage process classes or assertion modalities.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    part_restrictions: Optional[list[PartRestriction]] = Field(default=None, description="""Qualities borne by a specifically typed anatomical part of this assertion's bearer. These compile as nested has-part restrictions and must never be flattened into qualities of the outer bearer. The list is canonicalized and sorted for stable FAC identity.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'PartRestriction']} })
    developmental_stage_contexts: Optional[list[DevelopmentalStageContext]] = Field(default=None, description="""PO developmental or life-cycle stages during which this phenotype is present. These contextualize the phenotype class as a whole; age or maturity qualities inhering in the anatomical bearer belong in bearer_context_qualities instead.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    developmental_stage_operator: Optional[ValueOperator] = Field(default=ValueOperator.atomic, description="""Logical relationship among multiple developmental-stage contexts. one_of is compiled as an anonymous OWL union in the FAC definition and never minted in FLOPO proper.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'ifabsent': 'ValueOperator(atomic)'} })
    value_low: Optional[float] = Field(default=None, description="""Lower bound of a quantitative phenotype range (e.g. 3 in \"3-7 cm\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'Extent']} })
    value_high: Optional[float] = Field(default=None, description="""Upper bound of a quantitative phenotype range (e.g. 7 in \"3-7 cm\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'Extent']} })
    value_low_inclusive: Optional[bool] = Field(default=True, description="""Whether value_low is an inclusive bound. True (default) renders xsd:minInclusive; False renders xsd:minExclusive for a strict lower bound. Only meaningful when value_low is set.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'Extent'], 'ifabsent': 'True'} })
    value_high_inclusive: Optional[bool] = Field(default=True, description="""Whether value_high is an inclusive bound. True (default) renders xsd:maxInclusive; False renders xsd:maxExclusive for a strict upper bound such as the French participial \"n'atteignant pas 0,5 mm\" (reaching less than 0.5 mm). Only meaningful when value_high is set. Distinct FAC identity from an otherwise identical inclusive bound.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'Extent'], 'ifabsent': 'True'} })
    value_min_extreme: Optional[float] = Field(default=None, description="""Rarely reached lower extreme printed in parentheses before the usual range (\"(2-)3-8 cm\": 2). The usual range stays in value_low/value_high; the extreme is an annotation of the assertion, never part of the FAC signature or of a class restriction. Must be smaller than value_low.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount']} })
    value_max_extreme: Optional[float] = Field(default=None, description="""Rarely reached upper extreme printed in parentheses after the usual range (\"3-8(-11) cm\": 11). Same rules as value_min_extreme; must be larger than value_high.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount']} })
    source_unit: Optional[str] = Field(default=None, description="""Unit of the source when it is not an SI unit of the model (\"ft\", \"in\", \"dm\"). The values of the assertion are then converted: value in unit = value in source_unit x unit_conversion_factor. Checks against the source text divide by the factor.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    unit_conversion_factor: Optional[float] = Field(default=None, description="""Factor by which the numbers of the source were multiplied (0.3048 for feet to metres).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    ratio_numerator: Optional[str] = Field(default=None, description="""For a measurement of PATO ratio (PATO:0001470) between two dimensions of the same bearer (\"2-3 times as long as wide\"): the PATO attribute in the numerator (length). Annotation of the assertion; the value is in value_low/value_high with unit \"ratio\".""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    ratio_denominator: Optional[str] = Field(default=None, description="""The PATO attribute in the denominator of the ratio (width).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    unit: Optional[str] = Field(default=None, description="""Unit for the quantitative phenotype value (Units of Measurement Ontology).""", json_schema_extra = { "linkml_meta": {'annotations': {'annotators': {'tag': 'annotators', 'value': 'sqlite:obo:uo'}},
         'domain_of': ['TraitAssertion', 'UnitCount', 'MaximumAtLeast', 'Extent']} })
    modifier: Optional[FrequencyModifier] = Field(default=None, description="""Deprecated combined hedge field retained for wire compatibility. New data must populate the orthogonal frequency, epistemic, value, and degree qualifier fields.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    frequency_qualifier: Optional[FrequencyQualifier] = Field(default=FrequencyQualifier.unspecified, description="""Frequency force of the flora statement; unspecified preserves an absent cue.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'ValueOperand'],
         'ifabsent': 'FrequencyQualifier(unspecified)'} })
    epistemic_modality: Optional[EpistemicModality] = Field(default=EpistemicModality.asserted, description="""Epistemic force with which the source presents the statement.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'ifabsent': 'EpistemicModality(asserted)'} })
    value_qualifier: Optional[ValueQualifier] = Field(default=ValueQualifier.exact, description="""Exactness or approximation of a categorical or numerical value.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'ValueOperand'],
         'ifabsent': 'ValueQualifier(exact)'} })
    degree_qualifier: Optional[DegreeQualifier] = Field(default=DegreeQualifier.unmodified, description="""Degree cue kept separate from frequency and epistemic modality.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'ValueOperand'],
         'ifabsent': 'DegreeQualifier(unmodified)'} })
    modality_text: Optional[str] = Field(default=None, description="""Exact lexical cue or phrase (for example \"usually\" or \"possibly\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    modality_start: Optional[int] = Field(default=None, description="""Zero-based inclusive offset of the verbatim modality cue modality_text in the source segment, when a cue is present. Provenance only and never part of a FAC / logical signature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    modality_end: Optional[int] = Field(default=None, description="""Zero-based exclusive offset of the verbatim modality cue modality_text in the source segment. Paired with modality_start and never part of a FAC / logical signature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    season_contexts: Optional[list[SeasonContext]] = Field(default=None, description="""Seasonal contexts that are part of this phenotype class description.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    season_operator: Optional[ValueOperator] = Field(default=ValueOperator.atomic, description="""Logical relationship among multiple seasonal contexts. one_of is represented as an anonymous union in the annotation-extension class definition and never minted as a FLOPO vocabulary class.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'ifabsent': 'ValueOperator(atomic)'} })
    negated: Optional[bool] = Field(default=False, description="""True if the source makes an explicitly scoped negative phenotype assertion.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion'], 'ifabsent': 'boolean(false)'} })
    negation_scope: Optional[NegationScope] = Field(default=None, description="""OWL scope of an explicit negation. quality asserts an existing bearer that does not satisfy the quality expression; absence asserts that no part satisfying the complete bearer-plus-quality expression exists. Required whenever negated is true and omitted otherwise.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    cardinality: Optional[str] = Field(default=None, description="""Count when the trait is a number of parts (e.g. \"stamens 6\"). Free text to allow ranges.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    source_text: str = Field(default=..., description="""The exact span of the source segment that justifies this assertion (provenance / anti-hallucination anchor). MUST be copied verbatim from the input.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    source_statement_id: Optional[str] = Field(default=None, description="""Identifier of the retained SourceStatement supporting this formal assertion. It is assigned deterministically before persistence when an older extractor omits it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    source_start: Optional[int] = Field(default=None, description="""Zero-based inclusive offset of source_text in its source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    source_end: Optional[int] = Field(default=None, description="""Zero-based exclusive offset of source_text in its source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    extractor: Optional[str] = Field(default=None, description="""Extraction implementation that produced the assertion (e.g. openrouter or deterministic_baseline).""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan', 'TraitAssertion']} })
    confidence: Optional[float] = Field(default=None, description="""Model self-reported confidence in [0,1]; refined later by self-consistency voting.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    normalization_status: Optional[NormalizationStatus] = Field(default=None, description="""How the entity/quality normalization was obtained or why it remains unresolved.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })
    mapping_provenance: Optional[list[str]] = Field(default=None, description="""Stable registry term identifiers or retrieval methods supporting normalization.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion']} })


class PartRestriction(ConfiguredBaseModel):
    """
    A reviewed relational phenotype component in which the assertion bearer has a typed part that bears one or more qualities.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    property: PartRestrictionProperty = Field(default=..., description="""Relation from the assertion bearer to the typed part. The initial relational grammar permits only BFO:0000051 has part.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction']} })
    filler_class: str = Field(default=..., description="""PO class, or reviewed FLOPO-local anatomical support class, identifying the part. A pinned BSPO positional class (for example BSPO:0000073 apical region, BSPO:0000074 basal region, BSPO:0000006 anatomical margin) is allowed when PO has no part class for that organ; the has-part nesting makes it a region of the enclosing bearer.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction']} })
    qualities: Optional[list[str]] = Field(default=None, description="""PATO or FLOPO quality classes borne by the typed part. May be empty only when nested part_restrictions are present (\"stellate-pubescent beneath\": abaxial epidermis has part trichome that is star shaped); the validator requires qualities or nested parts.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction', 'QualifiedWhole']} })
    part_restrictions: Optional[list[PartRestriction]] = Field(default=None, description="""Nested typed parts of this part, maximum total depth two (bearer > part > part). Canonicalized and sorted like the top-level list; emitted in the FAC signature only when present, so every depth-one FAC identity is unchanged.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'PartRestriction']} })
    part_text: Optional[str] = Field(default=None, description="""Exact source cue naming the part, e.g. \"hairs\", \"beneath\", \"stellate-\", \"au sommet\". Provenance only; never part of the FAC signature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction']} })
    part_start: Optional[int] = Field(default=None, description="""Zero-based inclusive offset of part_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction']} })
    part_end: Optional[int] = Field(default=None, description="""Zero-based exclusive offset of part_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction']} })


class BearerScope(ConfiguredBaseModel):
    """
    Evidence that the asserted bearer is a positional part or surface of the organ named in the source. Annotation-level provenance; the logical bearer is anatomical_entity or a part_restrictions filler.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    outer_bearer: str = Field(default=..., description="""PO or FLOPO class of the organ as named, e.g. PO:0020039 leaf lamina.""", json_schema_extra = { "linkml_meta": {'domain_of': ['BearerScope']} })
    scope_class: str = Field(default=..., description="""PO, pinned BSPO, or reviewed FLOPO class denoting the positional part used, e.g. PO:0000049 leaf lamina abaxial epidermis or BSPO:0000073 apical region.""", json_schema_extra = { "linkml_meta": {'domain_of': ['BearerScope']} })
    mode: BearerScopeMode = Field(default=..., description="""How the scope was compiled into the class expression.""", json_schema_extra = { "linkml_meta": {'domain_of': ['BearerScope']} })
    scope_text: str = Field(default=..., description="""Exact positional cue, e.g. \"beneath\", \"à la face inférieure\".""", json_schema_extra = { "linkml_meta": {'domain_of': ['BearerScope']} })
    scope_start: int = Field(default=..., description="""Zero-based inclusive offset of scope_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['BearerScope']} })
    scope_end: int = Field(default=..., description="""Zero-based exclusive offset of scope_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['BearerScope']} })


class ValueOperand(ConfiguredBaseModel):
    """
    One source-ordered operand of a categorical value expression or one endpoint of a qualitative value relation, with its own verbatim evidence and qualifiers.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    operand_index: int = Field(default=..., description="""Zero-based source order of the operand within its expression.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand']} })
    value: str = Field(default=..., description="""Grounded PATO or reviewed FLOPO value named by the operand head, e.g. PATO elliptic for \"narrowly elliptic\".""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand', 'MaximumAtLeast']} })
    text: str = Field(default=..., description="""Exact source text of the whole operand including qualifier cues.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand']} })
    start: int = Field(default=..., description="""Zero-based inclusive offset of text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: int = Field(default=..., description="""Zero-based exclusive offset of text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    degree_qualifier: Optional[DegreeQualifier] = Field(default=DegreeQualifier.unmodified, description="""Degree cue applying to this operand only.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'ValueOperand'],
         'ifabsent': 'DegreeQualifier(unmodified)'} })
    value_qualifier: Optional[ValueQualifier] = Field(default=ValueQualifier.exact, description="""Approximation cue applying to this operand only (±, nearly, sub-).""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'ValueOperand'],
         'ifabsent': 'ValueQualifier(exact)'} })
    frequency_qualifier: Optional[FrequencyQualifier] = Field(default=FrequencyQualifier.unspecified, description="""Frequency cue applying to this operand only (\"or rarely hairy\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'ValueOperand'],
         'ifabsent': 'FrequencyQualifier(unspecified)'} })
    qualifier_text: Optional[str] = Field(default=None, description="""Exact qualifier cue(s) for this operand, e.g. \"narrowly\", \"± densely\". Provenance only; it lies inside the operand text.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand']} })
    qualifier_start: Optional[int] = Field(default=None, description="""Zero-based inclusive offset of qualifier_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand']} })
    qualifier_end: Optional[int] = Field(default=None, description="""Zero-based exclusive offset of qualifier_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand']} })


class QualitativeValueRelation(ConfiguredBaseModel):
    """
    A fully grounded, source-anchored relation between two categorical phenotype values. The relation is kept at the flora-assertion level because a continuum includes unstated intermediate states, taxon-level alternatives describe variation across members, and a temporal transition places its endpoints at different times. None is equivalent to a conjunction or finite disjunction of the endpoint classes.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    interpretation: QualitativeRelationInterpretation = Field(default=..., description="""Semantic reading of the source connector and its two endpoint values.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    from_value: str = Field(default=..., description="""Grounded PATO or reviewed FLOPO value at the left/source-first endpoint. For a temporal transition this is the initial state; for other readings source order is retained without asserting temporal direction.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    to_value: str = Field(default=..., description="""Grounded PATO or reviewed FLOPO value at the right/source-second endpoint. For a temporal transition this is the later state.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    from_operand: Optional[ValueOperand] = Field(default=None, description="""Optional structured left endpoint carrying per-endpoint qualifiers (\"narrowly linear\"). Its value must equal from_value and its text/offsets must equal from_text/from_start/from_end.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    to_operand: Optional[ValueOperand] = Field(default=None, description="""Optional structured right endpoint; same rules as from_operand.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    from_text: str = Field(default=..., description="""Exact source text denoting from_value.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    from_start: int = Field(default=..., description="""Zero-based inclusive offset of from_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    from_end: int = Field(default=..., description="""Zero-based exclusive offset of from_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    connector_text: str = Field(default=..., description="""Exact connector text supporting the interpretation, for example \"to\" or \"becoming\".""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    connector_start: int = Field(default=..., description="""Zero-based inclusive offset of connector_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    connector_end: int = Field(default=..., description="""Zero-based exclusive offset of connector_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    to_text: str = Field(default=..., description="""Exact source text denoting to_value.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    to_start: int = Field(default=..., description="""Zero-based inclusive offset of to_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })
    to_end: int = Field(default=..., description="""Zero-based exclusive offset of to_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualitativeValueRelation']} })


class SeasonContext(ConfiguredBaseModel):
    """
    A source-retained seasonal qualification that is compiled into the OWL phenotype class description. Named seasons may use ENVO or FLOPO annotation vocabulary terms; calendar intervals use month bounds and remain geographically scoped.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    season_term: Optional[str] = Field(default=None, description="""CURIE of a named season, for example ENVO:03000129 or FLOPOANN:wet_season.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext']} })
    season_text: str = Field(default=..., description="""Exact seasonal phrase copied from the source statement.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of season_text in the source segment, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of season_text in the source segment, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    start_month: Optional[int] = Field(default=None, description="""Calendar start month in the inclusive range 1 through 12.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext']} })
    end_month: Optional[int] = Field(default=None, description="""Calendar end month in the inclusive range 1 through 12.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext']} })
    hemisphere: Optional[Hemisphere] = Field(default=None, description="""Hemisphere context if explicitly established; never inferred from a season word alone.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext']} })
    geographic_context: Optional[str] = Field(default=None, description="""Geographic entity CURIE or source-retained region label qualifying the season.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext']} })
    temporal_relation: Optional[SeasonRelation] = Field(default=SeasonRelation.present_during, description="""Relation used when compiling the seasonal class restriction.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext', 'DevelopmentalStageContext'],
         'ifabsent': 'SeasonRelation(present_during)'} })


class RelationalTarget(ConfiguredBaseModel):
    """
    The entity a relational quality is directed at, with the phrase that names it in the source (\"shorter than the corolla tube\": corolla tube).
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    target_term: str = Field(default=..., description="""PO or FLOPO-local class of the second entity.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })
    target_text: str = Field(default=..., description="""Exact phrase naming the second entity, copied from the source statement.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of target_text in the source segment, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of target_text in the source segment, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    comparison_text: Optional[str] = Field(default=None, description="""The comparison words of the source (\"slightly shorter than\"), for display.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })
    ratio_low: Optional[float] = Field(default=None, description="""Lower bound of the stated ratio of the bearer's dimension to that of the target (\"2-3 times as long as the calyx\": 2; \"as long as\", \"equalling\": 1; \"half as long as\": 0.5).""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })
    ratio_high: Optional[float] = Field(default=None, description="""Upper bound of the stated ratio (3 in \"2-3 times as long as\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })
    implied: Optional[bool] = Field(default=None, description="""The source does not name the second entity: it is the same part at the opposite place (\"paler beneath\", \"the inner smaller\"), and target_text is the place word (docs/odp/25-comparison-with-an-implied-counterpart.md).""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })
    counterpart_position: Optional[str] = Field(default=None, description="""For an implied second entity without a class of its own: its position (a value of config/bearer_positions.tsv); target_term is then the class of the bearer.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RelationalTarget']} })


class Carrier(ConfiguredBaseModel):
    """
    The whole that has a quality with respect to its parts: the axis on which the parts are arranged, or the whorl whose members are related to one another.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    carrier_term: str = Field(default=..., description="""PO or FLOPO-local class of the axis or whorl.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Carrier']} })
    kind: str = Field(default=..., description="""arrangement (the parts on the axis that bears them) or set (the like members of a whorl among themselves).""", json_schema_extra = { "linkml_meta": {'domain_of': ['Carrier', 'CountPosition']} })


class QualifiedWhole(ConfiguredBaseModel):
    """
    The structure a bearer is part of, with the qualities stated of that structure (\"in male flowers\", \"of the sterile fronds\").
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    whole_term: str = Field(default=..., description="""PO or FLOPO-local class of the whole.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualifiedWhole']} })
    qualities: list[str] = Field(default=..., description="""PATO or FLOPO value classes that inhere in the whole.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PartRestriction', 'QualifiedWhole']} })
    whole_text: str = Field(default=..., description="""Exact phrase naming the qualified whole, copied from the source statement.""", json_schema_extra = { "linkml_meta": {'domain_of': ['QualifiedWhole']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of whole_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of whole_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })


class IndefiniteCount(ConfiguredBaseModel):
    """
    The word that states a count without a number.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    amount: IndefiniteAmount = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['IndefiniteCount']} })
    count_text: str = Field(default=..., description="""Exact word copied from the source statement (\"numerous\", \"few-flowered\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['IndefiniteCount']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of count_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of count_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })


class CountPosition(ConfiguredBaseModel):
    """
    The kind of place at which a count is taken, with the structure that marks the place.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    kind: CountPositionKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Carrier', 'CountPosition']} })
    landmark_term: Optional[str] = Field(default=None, description="""PO or FLOPO class of the structure the place is defined by (leaf midvein for \"on each side of the midrib\", stem node for \"per node\"), when the source names it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CountPosition']} })
    position_text: str = Field(default=..., description="""Exact cue copied from the source statement (\"on each side of the midrib\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['CountPosition']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of position_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of position_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    per_value: Optional[float] = Field(default=None, description="""For per_length and per_area: the length or area the count is taken on, in per_unit (2 for \"5-9 teeth per 2 cm\"; 1 when the source gives the unit alone).""", json_schema_extra = { "linkml_meta": {'domain_of': ['CountPosition']} })
    per_unit: Optional[str] = Field(default=None, description="""For per_length and per_area: the unit of length as the source gives it (mm, cm, dm, m, in); for per_area the square of that unit.""", json_schema_extra = { "linkml_meta": {'domain_of': ['CountPosition']} })


class UnitCount(ConfiguredBaseModel):
    """
    A number of units that are not parts of the bearer, with the words that state it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    unit: UnitCountKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'MaximumAtLeast', 'Extent']} })
    value_low: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'Extent']} })
    value_high: float = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'Extent']} })
    value_min_extreme: Optional[float] = Field(default=None, description="""The smaller number in parentheses (\"(4-)5-merous\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount']} })
    value_max_extreme: Optional[float] = Field(default=None, description="""The larger number in parentheses (\"5(-7)-merous\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount']} })
    cue_text: str = Field(default=..., description="""Exact cue copied from the source statement (\"5(-7)-merous\", \"in 2 rows\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnitCount', 'MaximumAtLeast', 'PresenceVariable']} })
    start: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })


class MaximumAtLeast(ConfiguredBaseModel):
    """
    A bound from below on the largest value of a dimension.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    value: float = Field(default=..., description="""The number, in the unit of the record (SI for lengths).""", json_schema_extra = { "linkml_meta": {'domain_of': ['ValueOperand', 'MaximumAtLeast']} })
    unit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'MaximumAtLeast', 'Extent']} })
    inclusive: Optional[bool] = Field(default=None, description="""True for \"at least\", \"or more\"; false for \"more than\", \"over\".""", json_schema_extra = { "linkml_meta": {'domain_of': ['MaximumAtLeast']} })
    cue_text: str = Field(default=..., description="""Exact cue copied from the source statement (\"to more than\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnitCount', 'MaximumAtLeast', 'PresenceVariable']} })
    start: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })


class Extent(ConfiguredBaseModel):
    """
    How far a state or relation reaches, as a length.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    quality: str = Field(default=..., description="""The state or relation measured, a class of config/extent_qualities.tsv.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'Extent']} })
    value_low: Optional[float] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'Extent']} })
    value_high: Optional[float] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'Extent']} })
    value_low_inclusive: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'Extent']} })
    value_high_inclusive: Optional[bool] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'Extent']} })
    unit: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['TraitAssertion', 'UnitCount', 'MaximumAtLeast', 'Extent']} })


class PresenceVariable(ConfiguredBaseModel):
    """
    The words by which a flora says that a part may be present or absent.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    cue_text: str = Field(default=..., description="""Exact cue copied from the source statement (\"with or without\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnitCount', 'MaximumAtLeast', 'PresenceVariable']} })
    start: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })


class SpecimenCondition(ConfiguredBaseModel):
    """
    A condition of preservation or treatment of the specimen under which the statement holds.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    condition: SpecimenConditionKind = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SpecimenCondition']} })
    condition_text: str = Field(default=..., description="""Exact cue copied from the source statement (\"when dry\", \"in sicco\").""", json_schema_extra = { "linkml_meta": {'domain_of': ['SpecimenCondition']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of condition_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of condition_text in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })


class DevelopmentalStageContext(ConfiguredBaseModel):
    """
    A source-retained PO developmental or life-cycle stage that temporally scopes a phenotype class. It is distinct from a PATO age/maturity quality of the anatomical bearer and from a specimen-preparation state such as \"when dry\".
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    stage_term: str = Field(default=..., description="""PO (or reviewed FLOPO-local PO extension) class for the developmental stage.""", json_schema_extra = { "linkml_meta": {'domain_of': ['DevelopmentalStageContext']} })
    stage_text: str = Field(default=..., description="""Exact developmental-stage phrase copied from the source statement.""", json_schema_extra = { "linkml_meta": {'domain_of': ['DevelopmentalStageContext']} })
    start: Optional[int] = Field(default=None, description="""Inclusive offset of stage_text in the source segment, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: Optional[int] = Field(default=None, description="""Exclusive offset of stage_text in the source segment, when available.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    temporal_relation: Optional[DevelopmentalStageRelation] = Field(default=DevelopmentalStageRelation.present_during, description="""Relation used when compiling the stage restriction on the phenotype.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SeasonContext', 'DevelopmentalStageContext'],
         'ifabsent': 'DevelopmentalStageRelation(present_during)'} })


class TermMention(ConfiguredBaseModel):
    """
    A source-text span matched to prior botanical terminology before extraction.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    mention_id: str = Field(default=..., description="""Segment-local stable identifier used to link an assertion to this mention.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    start: int = Field(default=..., description="""Zero-based inclusive character offset of the mention in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    end: int = Field(default=..., description="""Zero-based exclusive character offset of the mention in the source segment.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement',
                       'UnresolvedTraitSpan',
                       'ValueOperand',
                       'SeasonContext',
                       'RelationalTarget',
                       'QualifiedWhole',
                       'IndefiniteCount',
                       'CountPosition',
                       'UnitCount',
                       'MaximumAtLeast',
                       'PresenceVariable',
                       'SpecimenCondition',
                       'DevelopmentalStageContext',
                       'TermMention']} })
    surface_form: str = Field(default=..., description="""Verbatim text covered by the mention span.""", json_schema_extra = { "linkml_meta": {'domain_of': ['UnresolvedTraitSpan', 'TermMention']} })
    normalized_form: str = Field(default=..., description="""Case-, accent-, and punctuation-normalized form used for lookup.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    language: Optional[str] = Field(default=None, description="""BCP 47 language code inherited from the source segment or glossary.""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatement', 'TermMention']} })
    semantic_roles: Optional[list[str]] = Field(default=None, description="""Candidate botanical roles such as entity, attribute, or value.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    registry_term_ids: Optional[list[str]] = Field(default=None, description="""Stable BTERM records whose forms match this span.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention', 'TermCandidate']} })
    candidates: Optional[list[TermCandidate]] = Field(default=None, description="""Ranked PO, PATO, or FLOPO normalization candidates for the span.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    longest_match: Optional[bool] = Field(default=None, description="""True when no longer overlapping terminology match contains this span.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    overlap_group: Optional[int] = Field(default=None, description="""Segment-local number shared by overlapping mention alternatives.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    match_type: Optional[str] = Field(default=None, description="""Lookup method, for example exact, inflection, or retrieved.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    organ_context: Optional[str] = Field(default=None, description="""Organ heading used as a soft ranking prior for this mention.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    logical_operator: Optional[ValueOperator] = Field(default=None, description="""Logical relationship among component_ids when this is a compound expression.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    component_ids: Optional[list[str]] = Field(default=None, description="""PATO or FLOPO values forming a reviewed conjunction or disjunction.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })
    attribute_id: Optional[str] = Field(default=None, description="""PATO attribute used when the mention denotes a categorical value expression.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention']} })


class TermCandidate(ConfiguredBaseModel):
    """
    A constrained ontology normalization candidate for a botanical source span.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'http://phenomebrowser.net/flopo/flopo-trait'})

    target_id: str = Field(default=..., description="""CURIE of the proposed PO, PATO, or FLOPO normalization target.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })
    label: str = Field(default=..., description="""Preferred label of the target at registry build time.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })
    namespace: str = Field(default=..., description="""Target ontology namespace, restricted operationally to PO, PATO, or FLOPO.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })
    score: float = Field(default=..., description="""Reproducible hybrid retrieval score in the closed interval [0,1].""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })
    mapping_relation: Optional[str] = Field(default=None, description="""SKOS or FLOPO relation asserted or proposed between source term and target.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })
    review_status: Optional[str] = Field(default=None, description="""Curation state; only a human workflow may assign reviewed status.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })
    registry_term_ids: Optional[list[str]] = Field(default=None, description="""Stable BTERM records supporting this candidate.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermMention', 'TermCandidate']} })
    evidence: Optional[list[str]] = Field(default=None, description="""Retrieval, synonym-scope, or curation evidence supporting the candidate.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TermCandidate']} })


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
TraitExtraction.model_rebuild()
SourceStatement.model_rebuild()
UnresolvedTraitSpan.model_rebuild()
TraitAssertion.model_rebuild()
PartRestriction.model_rebuild()
BearerScope.model_rebuild()
ValueOperand.model_rebuild()
QualitativeValueRelation.model_rebuild()
SeasonContext.model_rebuild()
RelationalTarget.model_rebuild()
Carrier.model_rebuild()
QualifiedWhole.model_rebuild()
IndefiniteCount.model_rebuild()
CountPosition.model_rebuild()
UnitCount.model_rebuild()
MaximumAtLeast.model_rebuild()
Extent.model_rebuild()
PresenceVariable.model_rebuild()
SpecimenCondition.model_rebuild()
DevelopmentalStageContext.model_rebuild()
TermMention.model_rebuild()
TermCandidate.model_rebuild()
