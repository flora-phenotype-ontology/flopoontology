"""Turn the NCVC Saudi native-plants guide transcription into FLOPO annotation-corpus records.

:mod:`flopo2.ingest.ncvc_guide` reads the page-by-page transcription (verbatim Arabic plus a
literal English translation, see ``local-corpora/saudi-ncvc-guide/EXTRACTION_BRIEF.md``). This
module is the deterministic, re-runnable second stage. It

* grounds every transcribed entity-quality row through exact PO labels/EXACT synonyms, exact PATO
  lexicon labels/synonyms, and the reviewed rules in ``ncvc_normalization.tsv`` (growth forms,
  life span, fruit and inflorescence types, leaf persistence, sexual system); it never mints IDs;
* applies the reviewed data-quality holds in ``ncvc_data_quality_holds.tsv`` (descriptions copied
  from another species, contradictions, unit misprints, ambiguous bearers);
* anchors each row to exact offsets in the English description (``source_en``, then quality or
  entity words) and records the Arabic source span as a source statement on the Arabic segment;
* emits gated corpus records (``source_statements``/``assertions``/``unresolved_spans``) in the
  same wire format as the machine-reviewed FLOPO materialization stages, plus side tables for
  taxon distribution, growth/cultivation traits, whole-plant FLOPO classes without an EQ
  signature, novel PO+PATO pairs, and a per-row disposition audit.

Rows that cannot be represented as a safe atomic EQ assertion (alternatives, developmental-stage
qualifiers, counts, whole-plant FLOPO classes without an EQ signature, terms with no ontology
counterpart) become ``unresolved_spans``. Data-quality holds remain assertions but are never
accepted: composition ``review``, gate ``review`` with an ``ncvc_hold:<code>`` reason, and a
``held:`` mapping-provenance entry. The schema's ``NormalizationStatus`` has no ``held`` value,
so held assertions carry ``normalization_status: proposed``.

Example::

    .venv/bin/python -m flopo2.ingest.ncvc_annotate local-corpora/saudi-ncvc-guide
"""

from __future__ import annotations

import argparse
import copy
import csv
from functools import lru_cache
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from flopo2.annotation.provenance import FREQUENCY_ALIASES, stable_statement_id
from flopo2.ingest import ncvc_guide
from flopo2.ingest.colour_words import COLOUR_ATTRIBUTE, colour_value
from flopo2.owl import carrier as carrier_rules
from flopo2.annotation import ovary_position
from flopo2.owl import position as flopo_position
from flopo2.owl.annotation_class import ensure_annotation_class_iri
from flopo2.verify import gates
from flopo2.verify.data_model import load_union_pairs, nearest_shared_attribute, validate_jsonl

EXTRACTOR = "claude_opus_transcription"
ANNOTATION_EXTENSION_IRI = "http://phenomebrowser.net/flopo/annotation-extension"
PATO_PRESENT = "PATO_0000467"
PATO_ABSENT = "PATO_0000462"
WHOLE_PLANT = "PO_0000003"
# µm since 2026-11-14 (11,000 statements, mostly spores and cells of the moss floras)
LENGTH_UNITS = {"m", "cm", "mm", "µm", "μm", "um"}
# Lengths in other units are converted to SI (decision of the curator, 2026-11-15: "convert to SI
# units, we do not want feet"): unit of the source -> (SI unit, factor). The number of the source
# stays in the provenance of the assertion.
SI_CONVERSION = {
    **dict.fromkeys(("ft", "ft.", "foot", "feet", "'"), ("m", 0.3048)),
    **dict.fromkeys(("yd", "yd.", "yard", "yards"), ("m", 0.9144)),
    **dict.fromkeys(("in", "in.", "inch", "inches", '"'), ("cm", 2.54)),
    **dict.fromkeys(("dm", "decimeter", "decimeters", "decimetre", "decimetres"), ("cm", 10.0)),
}


def to_si(value: float | None, factor: float) -> float | None:
    """The converted number, to six significant digits (exact enough to give back the source's)."""

    if value is None:
        return None
    return float(f"{float(value) * factor:.6g}")
HERE = Path(__file__).resolve().parent
DEFAULT_NORMALIZATION = HERE / "ncvc_normalization.tsv"
DEFAULT_HOLDS = HERE / "ncvc_data_quality_holds.tsv"

_PAREN_RE = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_SUFFIX_RE = re.compile(r"\s+(?:habit|growth form)$")
_OR_RE = re.compile(r"\bor\b", re.IGNORECASE)
_LOWER_CUE_RE = re.compile(r"\b(?:more than|over|at least|exceeding|above)\b|>", re.IGNORECASE)
_UNSUPPORTED_UPPER_RE = re.compile(
    r"\b(?:less than|under|below|reach(?:es|ing)?|exceed(?:s|ing)?|to)\b|<", re.IGNORECASE
)
_FREQUENCY_WORDS = {"usually", "often", "sometimes", "rarely", "mostly", "occasionally"}
# "less than 1 mm", "<1 mm": the bound itself is excluded (value_high_inclusive false)
_STRICT_UPPER_RE = re.compile(r"\b(?:less than|fewer than|under|below)\b|<", re.IGNORECASE)
_NEGATED_UPPER_RE = re.compile(
    r"\b(?:rarely|seldom|never|not|scarcely|hardly)\s+(?:less than|fewer than|under|below)\b", re.IGNORECASE
)
_STRICT_LOWER_RE = re.compile(r"\b(?:more than|over|above|exceeding)\b|>", re.IGNORECASE)


from flopo2.extract.measurement import is_supported_count  # noqa: E402
from flopo2.ingest import review_patterns  # noqa: E402


def normalize_key(text: str | None) -> str:
    """Lower-case a transcribed quality/entity phrase, dropping parentheticals and habit suffixes."""

    key = _PAREN_RE.sub("", str(text or "")).strip().lower()
    key = ncvc_guide._normalize(key)
    return _SUFFIX_RE.sub("", key).strip(" ,;.")


# ---------------------------------------------------------------------------------------------
# Reviewed rule tables
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class NormalizationRule:
    rule_id: str
    match_field: str
    match_key: str
    bearer_constraint: str
    kind: str
    po_id: str
    pato_id: str
    value_term: str
    flopo_class: str
    target_label: str
    evidence: str
    # For a bearer rule: the structure the part belongs to ("stipular colleter" is a colleter,
    # part of a stipule). It becomes the assertion's bearer_container. Only the tables of the
    # second-model review have the column.
    container_id: str = ""

    def bearer_ok(self, bearer_texts: Iterable[str]) -> bool:
        if not self.bearer_constraint:
            return True
        pattern = re.compile(self.bearer_constraint, re.IGNORECASE)
        return any(pattern.search(text or "") for text in bearer_texts)


RULE_KINDS = {
    "bearer", "pato", "flopo_value", "entity_presence", "entity_absence", "negated_value",
    "flopo_phenotype_class", "hold",
}


def load_normalization_rules(path: Path = DEFAULT_NORMALIZATION) -> list[NormalizationRule]:
    rules: list[NormalizationRule] = []
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            rule = NormalizationRule(
                **{
                    name: (row.get(name) or "").strip()
                    for name in NormalizationRule.__annotations__
                }
            )
            if rule.kind not in RULE_KINDS:
                raise ValueError(f"{rule.rule_id}: unknown kind {rule.kind!r}")
            rules.append(rule)
    return rules


# Words whose PATO lexicon match is wrong in botany: PATO:0001891 "ovate" is the solid egg shape
# (pato-ontology/pato#627), "oval" is broadly elliptic, "ellipsoid" is a synonym of the plane
# elliptic, and "pubescent" is the puberty quality PATO:0000455.
PATO_PUBERTY, PATO_BOTANICAL_PUBESCENCE = "PATO_0000455", "PATO_0001320"
PATO_LABEL_TRAPS = {
    "ovate", "broadly ovate", "narrowly ovate", "ovoid", "broadly ovoid", "oval", "broadly oval",
    "ellipsoid", "ellipsoidal", "pubescent", "downy", "finely downy", "softly downy",
    # PATO 'acute' is a quality of processes (a short course); the shape of an apex has its own
    # FLOPO value. Found by the ELK check of annotation classes, 2026-11-13.
    "acute", "subacute",
}


def enable_atlas_options(res: "Resources") -> None:
    from flopo2.ingest.colour_words import load_colour_words
    from flopo2.saudi.vocab import parse_obo

    from flopo2.ingest.llm_relations import load as load_llm_relations

    res.colour_words = load_colour_words()
    res.relations = True
    res.llm_relations = load_llm_relations()
    from flopo2.ingest.llm_relations import CHAIN_CACHE

    res.llm_relation_chains = load_llm_relations(CHAIN_CACHE)
    res.pato_terms = parse_obo(Path("ont/quality.obo"))
    res.absence_as_negation = True
    res.compound_habits = True
    res.rules_over_pato_label = True
    from flopo2.ingest.llm_reread import load as load_rereads

    res.rereads = load_rereads()
    res.context_words = load_context_words()


# Comparisons with another part (docs/annotation-context-patterns.md). PATO's relative qualities
# take the part compared with through RO:0002503 towards.
COMPARISON_QUALITIES = {
    "shorter": "PATO_0000574", "longer": "PATO_0000573", "exceeding": "PATO_0000573",
    "exceeds": "PATO_0000573", "exceed": "PATO_0000573", "overtopping": "PATO_0000573",
    "overtops": "PATO_0000573", "surpassing": "PATO_0000573",
    "broader": "PATO_0000600", "wider": "PATO_0000600", "narrower": "PATO_0000599",
    "larger": "PATO_0000586", "bigger": "PATO_0000586", "smaller": "PATO_0000587",
    "thicker": "PATO_0000591", "thinner": "PATO_0000592", "taller": "PATO_0000570",
}
_LEAD = (r"(?P<lead>(?:(?:slightly|somewhat|a\s+little|rather|much|far|distinctly|considerably|scarcely|"
         r"hardly|barely|usually|often|mostly|generally|always|c\.|ca\.?|about|nearly|almost|approximately|"
         r"more\s+or\s+less|±)\s+)*)")
_ARTICLE = r"(?P<art>the\s+|its\s+|their\s+|that\s+of\s+(?:the\s+)?|those\s+of\s+(?:the\s+)?)?"
_TARGET = r"(?P<target>[a-z][a-z' -]*)"
_COMPARISON = re.compile(
    _LEAD + r"(?P<word>" + "|".join(COMPARISON_QUALITIES) + r")\s+(?P<than>than\s+)?" + _ARTICLE + _TARGET,
    re.IGNORECASE,
)
_COMPARATIVE_VERBS = {"exceeding", "exceeds", "exceed", "overtopping", "overtops", "surpassing"}

# Attachment and position relative to another part: PATO's relational qualities, with the other
# part through RO:0002503 towards (docs/odp/relation-to-another-part.md).
RELATIONAL_QUALITIES = [
    (r"adnate\s+to|fused\s+(?:to|with)|connate\s+(?:to|with)|united\s+(?:to|with)|joined\s+(?:to|with)|"
     r"adherent\s+to|coherent\s+with", "PATO_0000642"),                                     # fused with
    (r"inserted\s+(?:at|on|in|into|near|below|above)(?:\s+the\s+(?:base|apex|middle|mouth|throat|top|summit|margin)\s+of)?",
     "PATO_0000624"),                                                                      # inserted into
    (r"opposite(?:\s+to)?", "PATO_0001933"),                                               # opposite
    (r"alternating\s+with|alternate\s+with", "PATO_0001932"),                              # alternate placement
    (r"enclosed\s+(?:by|in|within)|included\s+in|surrounded\s+by|enveloped\s+(?:by|in)|"
     r"hidden\s+(?:in|within)|concealed\s+(?:by|in|within)", "PATO_0005016"),              # surrounded by
    (r"enclosing|surrounding|enveloping", "PATO_0001772"),                                 # surrounding
    (r"attached\s+to", "PATO_0001667"),                                                    # attached to
    (r"overlapping", "PATO_0001590"),                                                      # overlap with
    (r"parallel\s+to", "PATO_0002272"),
    (r"perpendicular\s+to", "PATO_0002434"),
]
_RELATIONAL = re.compile(
    _LEAD + r"(?P<word>" + "|".join(f"(?:{p})" for p, _ in RELATIONAL_QUALITIES) + r")\s+" + _ARTICLE + _TARGET,
    re.IGNORECASE,
)
# values that are relational when the source names the other part ("stamens opposite the petals")
RELATIONAL_VALUES = {"PATO_0000642", "PATO_0000624", "PATO_0001933", "PATO_0001932", "PATO_0005016",
                     "PATO_0001772", "PATO_0001667", "PATO_0001590", "PATO_0002272", "PATO_0002434",
                     "FLOPO_0991129"}

# Ratios (docs/odp/ratio-to-another-part.md, docs/odp/ratio-of-two-dimensions.md)
_FRACTIONS = {"half": 0.5, "one-half": 0.5, "one half": 0.5, "a half": 0.5, "1/2": 0.5,
              "one-third": 1 / 3, "one third": 1 / 3, "a third": 1 / 3, "1/3": 1 / 3,
              "two-thirds": 2 / 3, "two thirds": 2 / 3, "two-third": 2 / 3, "two third": 2 / 3, "2/3": 2 / 3,
              "one-quarter": 0.25, "one quarter": 0.25, "a quarter": 0.25, "one-fourth": 0.25, "1/4": 0.25,
              "three-quarters": 0.75, "three quarters": 0.75, "three-fourths": 0.75, "3/4": 0.75,
              "twice": 2.0, "double": 2.0, "thrice": 3.0}
_DIMENSION = {"long": "PATO_0000122", "length": "PATO_0000122", "longer": "PATO_0000122", "shorter": "PATO_0000122",
              "wide": "PATO_0000921", "broad": "PATO_0000921", "width": "PATO_0000921", "wider": "PATO_0000921",
              "broader": "PATO_0000921", "narrower": "PATO_0000921",
              "thick": "PATO_0000915", "thickness": "PATO_0000915", "tall": "PATO_0000119", "high": "PATO_0000119",
              "height": "PATO_0000119"}
_INCREASED = {"PATO_0000122": "PATO_0000573", "PATO_0000921": "PATO_0000600", "PATO_0000915": "PATO_0000591",
              "PATO_0000119": "PATO_0000570"}
_DECREASED = {"PATO_0000122": "PATO_0000574", "PATO_0000921": "PATO_0000599", "PATO_0000915": "PATO_0000592",
              "PATO_0000119": "PATO_0000569"}
RATIO_QUALITY = "PATO_0001470"
_MULTIPLE = (r"(?:(?P<n>\d+(?:\.\d+)?)(?:\s*(?:-|–|to)\s*(?P<m>\d+(?:\.\d+)?))?\s*(?:times|x|×)\s+|"
             r"(?P<f>" + "|".join(re.escape(k) for k in sorted(_FRACTIONS, key=len, reverse=True)) + r")\s+)")
_RATIO = re.compile(
    _LEAD + r"(?:" + _MULTIPLE + r"?(?:as\s+(?P<dim>long|wide|broad|thick|tall|high)\s+as|"
    r"the\s+(?P<dimn>length|width|height|thickness)\s+of)|"
    + _MULTIPLE.replace("<n>", "<n2>").replace("<m>", "<m2>").replace("<f>", "<f2>")
    + r"(?P<cmp>longer|wider|broader)\s+than|(?P<eq>equall?ing|equals?\s+to|equal\s+in\s+length\s+to))\s+"
    + _ARTICLE + _TARGET,
    re.IGNORECASE,
)
_SELF_RATIO = re.compile(
    _LEAD + _MULTIPLE + r"?(?:as\s+(?P<dim>long|wide|broad)\s+as|(?P<cmp>longer|wider|broader|shorter|narrower)\s+than)\s+"
    r"(?P<other>long|wide|broad)\b",
    re.IGNORECASE,
)


def _multiple(match: re.Match, n: str = "n", m: str = "m", f: str = "f") -> tuple[float, float] | None:
    groups = match.groupdict()
    if groups.get(n):
        low = float(groups[n])
        return low, float(groups[m]) if groups.get(m) else low
    if groups.get(f):
        value = _FRACTIONS[groups[f].lower()]
        return value, value
    return None


def self_ratio(phenotype: dict, span_text: str) -> dict | None:
    """"2-3 times as long as wide", "longer than broad": the ratio of two dimensions of the bearer.

    Returns ``{numerator, denominator, low, high, low_inclusive, high_inclusive, text}``; a bare
    comparative ("longer than wide") is a ratio above 1, the bound excluded.
    """

    for candidate in (ncvc_guide._normalize(phenotype.get("quality_en")), span_text):
        match = _SELF_RATIO.search(candidate or "")
        if not match or gates._has_real_disjunction(candidate):
            continue
        if re.search(r"[\d/]\s*$", candidate[:match.start()]):
            continue  # "1 1/3-2 times as long as wide": a mixed number the pattern does not read
        first = _DIMENSION[(match.group("dim") or match.group("cmp")).lower()]
        other = _DIMENSION[match.group("other").lower()]
        if first == other:
            continue
        multiple = _multiple(match)
        out = {"numerator": first, "denominator": other, "low_inclusive": True, "high_inclusive": True,
               "text": match.group(0).strip()}
        if multiple and multiple[0] > multiple[1]:
            continue
        if multiple:
            out.update({"low": multiple[0], "high": multiple[1]})
        elif match.group("dim"):
            out.update({"low": 1.0, "high": 1.0})  # as long as wide
        elif match.group("cmp").lower() in {"shorter", "narrower"}:
            out.update({"low": None, "high": 1.0, "high_inclusive": False})
        else:
            out.update({"low": 1.0, "high": None, "low_inclusive": False})
        return out
    return None


def comparison(res: "Resources", phenotype: dict, text: str, start: int, end: int, bearer: str,
               only: set[str] | None = None) -> dict | None:
    """Read a relation of the bearer to another part: a relational quality and its target.

    * comparison of a dimension: "slightly shorter than the corolla tube", "exceeding the bracts";
    * attachment or position: "adnate to the corolla", "inserted at the base of the tube",
      "opposite the petals" (:data:`RELATIONAL_QUALITIES`);
    * equality and ratio: "as long as the sepals", "equalling the calyx", "2-3 times as long as
      the calyx", "half as long as the tube" (``ratio_low``/``ratio_high``; the quality is the
      dimension, increased or decreased when the ratio is above or below 1).

    Returns ``{pato_id, target_term, target_text, start, end, comparison_text, provenance[,
    ratio_low, ratio_high]}`` when the other part grounds to a PO or FLOPO class other than the
    bearer and its name stands once in the clause of the annotated span. The relation is read
    from the transcribed quality, else from the source span. ``only`` restricts the reading to
    relations whose quality is in the set (a value that is already grounded).
    """

    for candidate, anchored in ((ncvc_guide._normalize(phenotype.get("quality_en")), True), (text[start:end], False)):
        if not candidate or gates._has_real_disjunction(candidate):
            continue
        for pattern in (_RATIO, _RELATIONAL, _COMPARISON):
            match = pattern.match(candidate) if anchored else pattern.search(candidate)
            before = candidate[:match.start()] if match else ""
            if not match or re.search(r"\b(?:not|no|never|nor)\s*$", before, re.IGNORECASE):
                continue  # "not longer than the calyx" is another statement
            if pattern is _RATIO and re.search(
                r"(?:\b(?:times|half|quarters?|[a-z]+ths?|thirds?|one|two|three|four|five|six|seven|eight|nine|ten)|[\d/])\s*$",
                before, re.IGNORECASE,
            ):
                continue  # a multiple the pattern did not read ("five sevenths as long as")
            read = _relation_reading(pattern, match)
            if read is None or (only is not None and read["pato_id"] not in only):
                continue
            found = _relation_target(res, match.group("target"), text, start, end, bearer)
            if found is None:
                continue
            target, mention = found
            lead = " ".join((match.group("lead") or "").split())
            words = " ".join(candidate[match.start():match.start("target")].split())
            words = re.sub(r"\s+(?:the|its|their)$", "", words)
            out = {
                "pato_id": read["pato_id"], "target_term": target, "target_text": text[mention[0]:mention[1]],
                "start": mention[0], "end": mention[1], "comparison_text": words,
                "provenance": f"relation: {words!r} -> {read['pato_id']} towards {target} ({text[mention[0]:mention[1]]!r})",
            }
            if read.get("ratio"):
                out["ratio_low"], out["ratio_high"] = read["ratio"]
            if re.search(r"\b(?:c\.|ca\.?|about|nearly|almost|approximately|more\s+or\s+less)|±", lead):
                out["approximate"] = lead
            return out
    return None


def _relation_reading(pattern: re.Pattern, match: re.Match) -> dict | None:
    if pattern is _COMPARISON:
        word = match.group("word").lower()
        if not match.group("than") and word not in _COMPARATIVE_VERBS:
            return None
        return {"pato_id": COMPARISON_QUALITIES[word]}
    if pattern is _RELATIONAL:
        word = match.group("word")
        if re.fullmatch(r"opposite|overlapping|enclosing|surrounding|enveloping", word, re.IGNORECASE) and not match.group("art"):
            return None  # "opposite cauline leaves": the word describes those leaves
        return next(({"pato_id": quality} for expr, quality in RELATIONAL_QUALITIES
                     if re.fullmatch(expr, word, re.IGNORECASE)), None)
    groups = match.groupdict()
    if groups.get("eq"):
        return {"pato_id": "PATO_0000122", "ratio": (1.0, 1.0)}
    if groups.get("cmp"):
        multiple = _multiple(match, "n2", "m2", "f2")
        dimension = _DIMENSION[groups["cmp"].lower()]
    else:
        multiple = _multiple(match) or (1.0, 1.0)
        dimension = _DIMENSION[(groups.get("dim") or groups.get("dimn")).lower()]
    if multiple is None or multiple[0] <= 0 or multiple[0] > multiple[1]:
        return None
    quality = _INCREASED[dimension] if multiple[0] > 1 else _DECREASED[dimension] if multiple[1] < 1 else dimension
    return {"pato_id": quality, "ratio": multiple}


def _relation_target(res: "Resources", phrase: str, text: str, start: int, end: int, bearer: str):
    """``(class, (start, end))`` of the other part: the longest leading words of ``phrase`` that
    ground to a PO or FLOPO class other than the bearer and stand once in the clause."""

    phrase = (phrase or "").strip(" -'")
    if not phrase or re.match(r"(?:long|wide|broad|high|thick|times|mm|cm|m)\b", phrase):
        return None
    words = phrase.replace("-", " ").split()
    left = max(text.rfind(c, 0, start) for c in ".;") + 1
    right = min([i for i in (text.find(c, end) for c in ".;") if i >= 0] or [len(text)])
    for size in range(min(len(words), 4), 0, -1):
        head = words[:size]
        target = ""
        for candidate in dict.fromkeys([" ".join(head), " ".join([*head[:-1], _singular(head[-1])])]):
            target = ground_bearer(res, {"entity_en": candidate, "po_label": candidate})[0]
            if target:
                break
        if not target:
            continue
        if target == bearer:
            return None
        named = re.compile(r"(?<![\w-])" + r"[\s-]+".join(map(re.escape, head)) + r"(?![\w-])", re.IGNORECASE)
        found = [m for m in named.finditer(text, left, right) if m.start() >= start - 2]
        if len(found) != 1 or gates._has_real_disjunction(text[min(start, found[0].start()):max(end, found[0].end())]):
            return None
        return target, (found[0].start(), found[0].end())
    return None


CONTEXT_WORDS = Path("config/flora_context_words.tsv")


def load_context_words(path: Path = CONTEXT_WORDS) -> dict[str, list[dict[str, str]]]:
    """Reviewed readings of the transcriber's ``stage`` qualifier (docs/annotation-context-patterns.md).

    The qualifier mixes several kinds of context. Two have a place in the annotation model:
    ``stage`` words name a PO development stage during which the quality is present
    (``developmental_stage_contexts``: "in fruit", "at anthesis"), and ``bearer_quality`` words
    name a PATO quality of the same bearer (``bearer_context_qualities``: "when young", "male").
    ``surface`` and ``region`` words name the part of the bearer in which the quality inheres
    ("beneath", "inside"; "at the base", "above" on a stem): they are compiled by
    :func:`plan_bearer_scope` with the approved positional design
    (:mod:`flopo2.annotation.positional`). A word may have several readings, told apart by the
    bearer; the first whose ``bearer_constraint`` holds is used.
    """

    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        readings: dict[str, list[dict[str, str]]] = {}
        for row in csv.DictReader(handle, delimiter="\t"):
            readings.setdefault(normalize_key(row["word"]), []).append(row)
        return readings


def plan_bearer_scope(
    res: "Resources", po_id: str, pato_id: str, value_terms: list[str], numeric: bool,
    kind: str, key: str, cue_text: str, cue_start: int, cue_end: int,
) -> tuple[dict | None, str]:
    """Compile "glabrous beneath" / "hairy at the base": ``(assertion updates, "")`` or
    ``(None, why not)``.

    The rules are those approved on 2026-09-18 for the positional scope (PO first, then pinned
    BSPO, never free text; ``flopo2.verify.recover_claude_missing_bearer._apply_scope``):

    * a surface of a dorsiventral organ is PO's epidermis class of that side, which replaces the
      bearer (``bearer_scope.mode = substituted_bearer``); only colours, hairs and smooth/rough;
    * a region is PO's apex, base or margin class of the organ when PO has one (same mode);
    * otherwise the organ stays the bearer and the value is stated of a pinned BSPO region of it
      (``part_restrictions``); the top-level quality is then the value itself only when the part
      entails it for the organ (hairs at the base: the organ is hairy), else its attribute.
    """

    from flopo2.annotation.positional import (
        BSPO_DISTAL_REGION, BSPO_PROXIMAL_REGION, po_scope_within, surface_scope,
    )
    from flopo2.verify import recover_claude_missing_bearer as scope_rules

    if numeric:
        return None, "scoped_measurement"
    if len(value_terms) > 1:
        return None, "scoped_union"
    value = (value_terms or [pato_id])[0]
    family = scope_rules._value_family(value)
    if not family:
        # a FLOPO value has its attribute in pato_id ("acute (sensu botany)" under sharpness, a shape)
        attributes = set(_attribute_ancestors(res, value)) | {pato_id} | set(_attribute_ancestors(res, pato_id))
        family = next((f for f, a in scope_rules.FAMILY_ATTRIBUTE.items() if a in attributes), "")
    scope = {"outer_bearer": po_id, "scope_text": cue_text, "scope_start": cue_start, "scope_end": cue_end}
    if kind == "surface":
        if family not in scope_rules.SURFACE_VALUE_FAMILIES | {"texture"}:
            return None, f"surface_scope_value_family:{family or 'other'}"
        mapped = surface_scope(po_id, key, cue_start, cue_end)
        if mapped is None or mapped.scope_class not in res.po_catalog:
            return None, f"surface_scope_unmapped_bearer:{po_id}"
        return {"po_id": mapped.scope_class,
                "bearer_scope": {**scope, "scope_class": mapped.scope_class, "mode": mapped.mode},
                "provenance": f"scope: {cue_text!r} -> the {mapped.side} side of {po_id}: {mapped.scope_class}"}, ""
    if family not in {"colour", "pilosity", "texture", "shape"}:
        return None, f"region_scope_value_family:{family or 'other'}"
    region_class = scope_rules.REGION_PARTS.get(po_id, {}).get(key)
    if region_class is not None:
        # the pair comes from the reviewed table; PO need not state the part_of itself
        from flopo2.annotation.positional import reviewed_scope_pairs

        if region_class not in res.po_catalog | res.flopo_catalog or not (
            po_scope_within(region_class, po_id) or (po_id, region_class) in reviewed_scope_pairs()
        ):
            return None, "region_scope_unknown_class"
        return {"po_id": region_class,
                "bearer_scope": {**scope, "scope_class": region_class, "mode": "substituted_bearer"},
                "provenance": f"scope: {cue_text!r} -> the {key} of {po_id}: {region_class}"}, ""
    regions = {**scope_rules.BSPO_REGIONS, "distal": BSPO_DISTAL_REGION, "proximal": BSPO_PROXIMAL_REGION}
    if family == "shape" or po_id in scope_rules._NO_BSPO_REGION or not po_id.startswith("PO_"):
        return None, f"region_scope_no_reviewed_part:{po_id}:{key}"
    filler = regions[key]
    top = pato_id if not value_terms and value in scope_rules.HAIR_PRESENCE_VALUES else scope_rules.FAMILY_ATTRIBUTE[family]
    return {"pato_id": top, "value_terms": [],
            "part_restrictions": [{"property": "BFO_0000051", "filler_class": filler, "qualities": [value],
                                   "part_text": cue_text, "part_start": cue_start, "part_end": cue_end}],
            "bearer_scope": {**scope, "scope_class": filler, "mode": "part_restriction"},
            "provenance": f"scope: {cue_text!r} -> {po_id} has_part ({filler} with {value}); top-level {top}"}, ""


_WHOLE_PHRASE = re.compile(
    r"^(?:(?:in|of|on|from)\s+)?(?:the\s+)?(?P<quality>[a-z-]+)\s+"
    r"(?P<whole>flowers?|florets?|spikelets?|plants?|inflorescences?|fronds?|leaves|leaf|branches|branch|"
    r"shoots?|stems?|catkins?|cones?|heads?|capitula|capitulum|individuals?)$",
    re.IGNORECASE,
)


def whole_context(res: "Resources", word: str, text: str, start: int, end: int, bearer: str) -> dict | None:
    """"in male flowers", "of the sterile fronds": the bearer is part of a whole with a stated
    quality (docs/odp/part-of-qualified-whole.md). Returns the ``bearer_whole`` record when the
    quality has a reviewed reading for that whole, the whole grounds to a class other than the
    bearer, and the phrase stands once in the clause; else ``None``."""

    match = _WHOLE_PHRASE.match(" ".join(word.split()))
    if not match:
        return None
    noun = match.group("whole").lower()
    noun = {"individuals": "plant", "individual": "plant", "capitula": "capitulum"}.get(noun, noun)
    whole = ground_bearer(res, {"entity_en": _singular(noun), "po_label": _singular(noun)})[0]
    if not whole or whole == bearer:
        return None
    quality = ""
    for candidate in (getattr(res, "context_words", None) or {}).get(normalize_key(match.group("quality")), []):
        constraint = candidate.get("bearer_constraint") or ""
        if candidate["kind"] == "bearer_quality" and (not constraint or re.search(constraint, noun, re.IGNORECASE)):
            quality = candidate["target"]
            break
    if not quality:
        return None
    left = max(text.rfind(c, 0, start) for c in ".;") + 1
    right = min([i for i in (text.find(c, end) for c in ".;") if i >= 0] or [len(text)])
    found = [m for m in re.finditer(r"(?<![\w-])" + re.escape(word.strip()) + r"(?![\w-])", text[left:right], re.IGNORECASE)]
    if len(found) != 1:
        return None
    cue_start, cue_end = left + found[0].start(), left + found[0].end()
    return {"whole_term": whole, "qualities": [quality], "whole_text": text[cue_start:cue_end],
            "start": cue_start, "end": cue_end}


# What an absence is said of (second-model review of the contradictions within a taxon,
# 2026-11-15: 2,641 of 3,840 were an absence read too widely).
_NOT_OBSERVED = re.compile(
    r"\bnot\s+(?:seen|known|observed|available|described|recorded)\b|\bunknown\b|\binconnu\w*|\bnon\s+vu\w*|\bpas\s+vu\w*",
    re.IGNORECASE,
)
_ABSENCE_BEFORE = r"(?:without|no|sans|lacks?|lacking|devoid\s+of|d[ée]pourvu\w*\s+de|free\s+of|destitute\s+of)"
_ABSENCE_AFTER = r"(?:absent\w*|lacking|wanting|missing|none|nul\w*|0|manquant\w*|not\s+present)"
_ABSENCE_FILLER = r"(?:(?:the|any|a|an|all|its|their|is|are|being|usually|often|always|entirely|completely|totally|des|de|les|la|le)\s+)"
_GENERIC_SUBJECTS = {"plant", "herb", "shrub", "tree", "leaf", "flower", "stem", "fruit", "seed", "species"}
_ABSENCE_ONLY = re.compile(
    r"^\W*(?:" + _ABSENCE_BEFORE + "|" + _ABSENCE_AFTER + r"|not|pr[ée]sent\w*|usually|always|entirely|completely)(?:\W+|$)+$", re.IGNORECASE
)


def absence_scope_problem(span_text: str, names: list) -> str:
    """Why "X absent" / "without X" is not the absence of the row's part, or "".

    The transcription gives the organ being described as the part of every row; "stems without
    simple hairs" then arrives as (stem, present, negated). The absence is taken only when the
    part itself, unqualified, is what the words call absent: "petals absent", "without petals",
    a bare "Absent" in a field of a trait table. "Allomorphic flowers absent" (a kind of flower),
    "without simple hairs" (another part) and "fruits not seen" (not observed) are not."""

    if _NOT_OBSERVED.search(span_text):
        return "part_not_observed"
    if _ABSENCE_ONLY.match(span_text):
        return ""
    heads = set()
    for name in names:
        words = re.findall(r"[^\W\d_]+", str(name or "").lower())
        if words:
            heads.add(_singular(words[-1]))
    for token in re.finditer(r"[^\W\d_]+", span_text):
        if _singular(token.group(0).lower()) not in heads:
            continue
        before, after = span_text[:token.start()], span_text[token.end():]
        cue = re.search(r"(?P<subject>.*?)" + _ABSENCE_BEFORE + r"\s+" + _ABSENCE_FILLER + r"*$", before, re.IGNORECASE | re.DOTALL)
        if cue:
            # "without petals", "plants without stipules"; not "ray florets without pappus"
            subject = re.findall(r"[^\W\d_]+", cue.group("subject").lower())
            if not subject or (len(subject) == 1 and _singular(subject[0]) in _GENERIC_SUBJECTS):
                return ""
            return "absence_in_some_members"
        # "petals and disk absent", "auricles and oral setae absent"
        listed = r"(?:\s*(?:,|and|or|et|ou|&)\s*(?:the\s+)?(?:[^\W\d_]+\s+){0,2}?[^\W\d_]+){0,3}?"
        tail = re.match(listed + r"\s*,?\s+" + _ABSENCE_FILLER + r"*" + _ABSENCE_AFTER + r"\b(?P<rest>.*)", after, re.IGNORECASE | re.DOTALL)
        if tail and not re.search(r"[^\W\d_]+\s+$", re.sub(_ABSENCE_FILLER + r"$", "", before, flags=re.IGNORECASE)):
            # "petals absent", "the stipules are wanting"; not "allomorphic flowers absent"
            if re.match(r"\s+(?:in|on|of|at|from|below|above|dans|chez|sur|when|except)\b", tail.group("rest"), re.IGNORECASE):
                return "absence_in_some_members"  # "corolla absent in female flowers"
            return ""
        return "absence_of_a_kind_of_the_part"
    return "absence_of_another_part"


def stage_context(res: "Resources", word: str, text: str, start: int, end: int, bearer_texts: list[str]):
    """``(reading, cue_start, cue_end)`` for a stage qualifier that has a reviewed reading and
    stands, verbatim, in the clause of the annotated span; else ``None``."""

    reading = None
    for candidate in (getattr(res, "context_words", None) or {}).get(normalize_key(word), []):
        constraint = candidate.get("bearer_constraint") or ""
        if not constraint or any(re.search(constraint, t or "", re.IGNORECASE) for t in bearer_texts):
            reading = candidate
            break
    if reading is None:
        return None
    left = max(text.rfind(c, 0, start) for c in ".;") + 1
    right = min([i for i in (text.find(c, end) for c in ".;") if i >= 0] or [len(text)])
    found = [m for m in re.finditer(r"(?<![\w-])" + re.escape(word.strip()) + r"(?![\w-])", text[left:right], re.IGNORECASE)]
    if not found:
        # The transcription names the reading in its own words ("when young" for "young
        # branches", "in fruit" for "fruiting"): another reviewed wording of the same reading
        # is the cue, when the clause has exactly one.
        same = sorted(
            (w for w, readings in (res.context_words or {}).items()
             if any(r["kind"] == reading["kind"] and r["target"] == reading["target"] for r in readings)),
            key=len, reverse=True,
        )
        for other in same:
            for m in re.finditer(r"(?<![\w-])" + re.escape(other) + r"(?![\w-])", text[left:right], re.IGNORECASE):
                if not any(m.start() < f.end() and f.start() < m.end() for f in found):
                    found.append(m)
    if len(found) != 1:
        return None  # absent, or ambiguous between two statements of the clause
    return reading, left + found[0].start(), left + found[0].end()


# Compound habit words name one habit.  The transcriptions split "herbaceous shrub" into a herb row
# and a shrub row, two readings that exclude each other (flopo2/saudi/exclusive_values.tsv).
_SUBSHRUB = re.compile(
    r"\b(?:woody(?:[- ]based)?|shrubby)\s+(?:[\w-]+\s+){0,2}?herb(?![a-z])"
    r"|\bherbaceous\s+(?:[\w-]+\s+){0,2}?(?:sub)?shrub(?:let)?\b",
    re.IGNORECASE,
)
_SHRUBBY_TREE = re.compile(r"\bshrubby\s+(?:[\w-]+\s+){0,2}?tree\b", re.IGNORECASE)
_HABIT_WORDS = {"herb", "herbaceous", "shrub", "shrubby", "woody", "tree", "subshrub", "shrublet",
                "bush", "frutescent", "arborescent", "ligneous", "woody-based", "woody herb"}
_WHOLE_PLANT_WORDS = {"whole plant", "plant", "herb", "shrub", "tree", ""}


def merge_compound_habits(rec: dict) -> None:
    """Read "herbaceous shrub", "shrubby herb", "woody herb" as one habit, a subshrub
    (suffrutescent, rule C119), and "shrubby tree" as a tree.

    The whole-plant habit rows whose evidence lies in such a phrase are replaced: the first
    becomes the phrase, the others are marked merged (row indices are kept: LLM caches use them).
    A part-specific row ("stem base woody" from "woody-based") stays: it is true and more specific.
    """

    text = rec.get("description_en", "")
    for pattern, target in ((_SUBSHRUB, "woody herb"), (_SHRUBBY_TREE, "tree")):
        for match in pattern.finditer(text):
            phrase = match.group(0).lower()
            first = True
            for phenotype in rec.get("phenotypes") or []:
                entity = str(phenotype.get("entity_en") or "").strip().lower()
                quality = str(phenotype.get("quality_en") or "").strip().lower()
                evidence = ncvc_guide._normalize(phenotype.get("source_en", "")).lower()
                words = set(re.findall(r"[a-z-]+", quality))
                if (entity not in _WHOLE_PLANT_WORDS or not words & _HABIT_WORDS or phenotype.get("merged_into")
                        or phenotype.get("value_low") is not None or not evidence
                        or not (evidence in phrase or phrase in evidence or quality == phrase)):
                    continue
                if first:
                    phenotype.update({"quality_en": target, "pato_label": "", "source_en": match.group(0),
                                      "compound_habit": phrase})
                    first = False
                else:
                    phenotype["merged_into"] = target


def apply_rereads(rec: dict, answers: dict) -> None:
    """Replace unmatched rows by the model's corrected rows (flopo2.ingest.llm_reread).

    A corrected row is kept only if it differs from every other row of the record; its evidence
    must be verbatim in the description, else the original evidence is used.  The original row is
    marked merged (row indices are kept: LLM caches use them) and the new rows are appended with
    ``reread_from``.  An answer of only counts, relations, processes or non-traits keeps the
    original row and records the precise reason in ``reread_reason``.
    """

    from flopo2.ingest.llm_reread import KIND_REASONS, matches

    source_id = ncvc_guide._source_id(rec)
    text = ncvc_guide._normalize(rec.get("description_en", "")).lower()
    phenotypes = rec.get("phenotypes") or []
    keys = [(normalize_key(p.get("entity_en")), normalize_key(p.get("quality_en"))) for p in phenotypes]
    for index in range(len(phenotypes)):
        phenotype = phenotypes[index]
        answer = answers.get((source_id, index))
        if not answer or phenotype.get("merged_into") or not matches(answer, phenotype):
            continue
        rows = answer.get("rows") or []
        counts = [count_from_text(r["evidence"] or r["quality"]) for r in rows if r["kind"] == "count"]
        counts = [c for c in counts if c is not None]
        if counts and all(r["kind"] == "count" for r in rows):
            phenotype["merged_into"] = "llm re-read"
            for low, high, part in counts:
                evidence = next((r["evidence"] for r in rows if r["evidence"] and ncvc_guide._normalize(r["evidence"]).lower() in text), "")
                phenotypes.append({
                    "entity_en": part, "quality_en": "amount", "value_low": low, "value_high": high, "unit": "count",
                    "source_en": evidence or phenotype.get("source_en", ""), "qualifiers": dict(phenotype.get("qualifiers") or {}),
                    "po_label": part, "pato_label": "amount", "reread_from": index, "count_of": part,
                    "count_container": count_container(part, phenotype.get("entity_en", ""), evidence),
                })
            continue
        if rows and all(r["kind"] in KIND_REASONS for r in rows):
            phenotype["reread_reason"] = KIND_REASONS[rows[0]["kind"]]
            continue
        new, covered = [], False
        for r in rows:
            if r["kind"] in KIND_REASONS:
                continue
            entity, quality = r["part"], r["quality"]
            if r["kind"] == "structure":
                entity, quality = (quality if quality.lower() != "present" else entity), "present"
            key = (normalize_key(entity), normalize_key(quality))
            if not all(key):
                continue
            if key == keys[index]:
                continue  # the model kept the row as it is
            if key in keys:
                covered = True
                continue
            evidence = r["evidence"] if ncvc_guide._normalize(r["evidence"]).lower() in text else ""
            qualifiers = dict(phenotype.get("qualifiers") or {})
            qualifiers["alternatives"] = r["alternatives"] if r["kind"] == "alternatives" else []
            keys.append(key)
            new.append({
                "entity_en": entity, "quality_en": quality, "value_low": None, "value_high": None,
                "unit": "", "source_en": evidence or phenotype.get("source_en", ""),
                "qualifiers": qualifiers, "po_label": entity, "pato_label": quality,
                "reread_from": index,
            })
        if new or covered:
            phenotype["merged_into"] = "llm re-read"
            phenotypes.extend(new)


_INLINE_ALTERNATIVES = re.compile(
    r"\s*,\s*(?:or\s+)?|\s+or\s+"
    r"|\s+(?:tending|grading|passing|changing|fading)\s+(?:in)?to\s+|\s+to\s+",
    re.IGNORECASE,
)
_DISJUNCTIVE = re.compile(r"\s(?:or|to)\s", re.IGNORECASE)


def split_inline_alternatives(rec: dict) -> None:
    """Read a transcribed quality "shrub or small tree" / "ovate to subglobose" as the quality
    "shrub" with the alternative "small tree", the shape the relation and union patterns take.
    Only short values (up to three words each) are split; measurements are left alone."""

    for phenotype in rec.get("phenotypes") or []:
        qualifiers = phenotype.get("qualifiers") or {}
        if (phenotype.get("merged_into") or phenotype.get("value_low") is not None
                or phenotype.get("value_high") is not None or qualifiers.get("alternatives")):
            continue
        quality = _PAREN_RE.sub("", str(phenotype.get("quality_en") or "")).strip()
        if any(p.match(quality) for p in (_RELATIONAL, _RATIO, _SELF_RATIO)):
            continue  # "adnate to the petals", "2 to 3 times as long as the calyx": "to" is no continuum
        parts = [p.strip(" ,;") for p in _INLINE_ALTERNATIVES.split(quality)]
        if len(parts) < 2 or not all(parts) or any(len(p.split()) > 3 for p in parts):
            continue
        if not _DISJUNCTIVE.search(quality):
            # "thin, leathery": a comma list without "or"/"to" states every value.
            phenotype.update({"quality_en": parts[0], "pato_label": parts[0], "inline_conjunction": quality})
            rec["phenotypes"].extend(
                {**copy.deepcopy(phenotype), "quality_en": part, "pato_label": part} for part in parts[1:]
            )
            continue
        phenotype.update({"quality_en": parts[0], "pato_label": parts[0], "inline_alternatives": quality,
                          "qualifiers": {**qualifiers, "alternatives": parts[1:]}})


_COUNT_QUALITY = re.compile(r"\b(?:count|number|amount|single|solitary|per)\b", re.IGNORECASE)
_COUNTED_IN_QUALITY = re.compile(
    r"^(?:has\s+)?(?:number|count|amount)\s+of\s+([a-z][a-z -]*?)(?:\s+(?:per|in|on)\b.*)?$"
    r"|^([a-z][a-z -]*?)\s+(?:number|count)$"
    r"|^([a-z][a-z-]*?)\s+(?:per|in each)\s+[a-z].*$",
    re.IGNORECASE,
)
_NOT_PARTS = {
    "count", "number", "amount", "", "pair", "pairs", "count unit",
    "mm", "cm", "m", "dm", "in", "ft", "time", "times", "series", "sery", "row", "rows",
}
_NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "single": 1, "a single": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                 "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "twelve": 12}
_COUNT_PHRASE = re.compile(
    r"\b(\d+|a single|single|one|two|three|four|five|six|seven|eight|nine|ten|twelve)"
    r"(?:\s*(?:-|–|to)\s*(\d+|two|three|four|five|six|seven|eight|nine|ten|twelve))?"
    r"\s+([a-z][a-z-]*?)s?\b",
    re.IGNORECASE,
)


_CONTAINER = re.compile(
    r"\b(?:per|in each|each|on each)\s+(?!with\b|of\b|and\b|or\b)([a-z][a-z-]*(?:\s+(?!and\b|or\b|with\b|of\b|containing\b)[a-z][a-z-]*)?)",
    re.IGNORECASE,
)
# "flowers in groups of 4-6", "clusters of 2 to 16", "whorls of 1-4": the count is the size of a
# collection of the parts, not a count per structure.
_GROUP_WORDS = re.compile(r"\b(?:groups?|clusters?|whorls?|fascicles?|bundles?|heads? of)\b", re.IGNORECASE)
_PAIRED_PART = re.compile(r"\bpairs?\s+of\s+([a-z][a-z-]*)|\b([a-z][a-z-]*)\s+pairs?\b", re.IGNORECASE)
_POSITIONS = re.compile(r"\b(?:axil|node|apex|base|tip|side|margin)$", re.IGNORECASE)
_IRREGULAR_SINGULAR = {"pinnae": "pinna", "leaves": "leaf", "calyces": "calyx", "ovules": "ovule"}


def _singular(noun: str) -> str:
    noun = noun.strip().lower()
    if noun in _IRREGULAR_SINGULAR:
        return _IRREGULAR_SINGULAR[noun]
    if noun.endswith("ies"):
        return noun[:-3] + "y"
    if noun.endswith(("ches", "shes", "xes")):
        return noun[:-2]
    return noun[:-1] if noun.endswith("s") and not noun.endswith("ss") else noun


def count_container(counted: str, entity: str, *texts: str) -> str:
    """The structure the counted parts belong to: "per fruit" / "in each locule" in the quality or
    source, else the row's entity when it is not the counted part ("inflorescence" for flowers)."""

    for text in texts:
        match = _CONTAINER.search(_PAREN_RE.sub("", text or ""))
        if match:
            words = match.group(1).split()
            container = " ".join([*words[:-1], _singular(words[-1])])
            if container not in {counted, "count", "number"}:
                return container
    entity = _PAREN_RE.sub("", entity or "").strip()
    return entity if entity and _singular(entity) != counted and not entity.lower().endswith(counted) else ""


_QUALITY_MEASUREMENT = re.compile(
    r"^(?:about\s+|up\s+to\s+|c\.\s*)?(\d+(?:\.\d+)?)\s*(?:(?:-|–|to)\s*(\d+(?:\.\d+)?)\s*)?(mm|cm|dm|m)\s+"
    r"(long|tall|high|wide|broad|across|in diameter|thick)$",
    re.IGNORECASE,
)
_MEASURED_ATTRIBUTE = {"long": "length", "tall": "height", "high": "height", "wide": "width", "broad": "width",
                       "across": "diameter", "in diameter": "diameter", "thick": "thickness"}


def measurements_from_quality(rec: dict) -> None:
    """A measurement transcribed as the quality ("2-5 cm long") becomes the attribute with its value."""

    for phenotype in rec.get("phenotypes") or []:
        if phenotype.get("merged_into") or phenotype.get("value_low") is not None or phenotype.get("value_high") is not None:
            continue
        match = _QUALITY_MEASUREMENT.match(str(phenotype.get("quality_en") or "").strip())
        if match is None:
            continue
        low, high, unit, word = match.groups()
        attribute = _MEASURED_ATTRIBUTE[word.lower()]
        phenotype.update({"quality_en": attribute, "pato_label": attribute, "value_low": float(low),
                          "value_high": float(high or low), "unit": unit.lower(),
                          "measurement_in_quality": match.group(0)})


def normalize_counts(rec: dict) -> None:
    """Read numbered parts as count measurements of PATO amount in the UO count unit.

    The bearer is the counted part, named in the quality ("number of petals"), else the unit
    ("seeds"), else the row's entity; the structure it belongs to is ``count_container`` ("3 seeds
    per fruit": seed and part_of some fruit).  Pairs are counted as collections of two
    (``count_collection_size``: "11-15 pairs of leaflets per pinna" is the amount of
    (object aggregate and has_member exactly 2 leaflet and part_of some pinna))."""

    for phenotype in rec.get("phenotypes") or []:
        if phenotype.get("merged_into") or (phenotype.get("value_low") is None and phenotype.get("value_high") is None):
            continue
        unit = ncvc_guide._normalize(phenotype.get("unit")).lower()
        quality = _PAREN_RE.sub("", ncvc_guide._normalize(phenotype.get("quality_en"))).lower()
        source = ncvc_guide._normalize(phenotype.get("source_en"))
        entity = ncvc_guide._normalize(phenotype.get("entity_en"))
        if unit in LENGTH_UNITS:
            continue
        pairs = "pair" in str(phenotype.get("quality_en") or "").lower() or "pair" in unit
        if not pairs and not (unit in _NOT_PARTS and _COUNT_QUALITY.search(quality)) and not (unit and unit not in _NOT_PARTS):
            continue
        if pairs:
            counted = ""
            for text in (quality, source):
                match = _PAIRED_PART.search(text)
                word = (match.group(1) or match.group(2)) if match else ""
                if word and _singular(word) not in {"number", "count", "amount", "of", "in", "two", "the", "leaflet-"}:
                    counted = word
                    break
        else:
            match = _COUNTED_IN_QUALITY.match(quality)
            counted = (match.group(1) or match.group(2) or match.group(3)) if match else ""
            if not counted or counted in _NOT_PARTS:
                counted = unit if unit not in _NOT_PARTS else ""
        counted = _singular(counted) if counted else entity
        if entity.lower().endswith(counted):
            counted = entity  # "fruit locule" counts locules: keep the more specific part
        group = not pairs and bool(_GROUP_WORDS.search(f"{quality} {source}"))
        if group and counted in {"flowers per group", "flower group", "flower cluster", "cluster", "group"}:
            counted = "flower"
        container = count_container(counted, entity, quality, source)
        if group and (not container or _GROUP_WORDS.search(container)):
            container = ""  # the group is the bearer, not a structure the parts belong to
        phenotype.update({
            "count_of": counted, "count_container": container, "count_entity": entity,
            "count_collection_size": 2 if pairs else None, "count_collection": group,
            "count_quality": phenotype.get("quality_en"), "entity_en": counted, "po_label": counted,
            "quality_en": "amount", "pato_label": "amount", "unit": "count",
        })


COUNTED_PARTS = Path("config/flora_counted_parts.tsv")
_COMPOUND_COUNT = re.compile(
    r"^(?:(\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s*(?:-|–|to)\s*)?"
    r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve)\s*-+\s*([a-z]+)$",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def load_counted_parts(path: Path = COUNTED_PARTS) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["suffix"]: row for row in csv.DictReader(handle, delimiter="\t")}


def counts_from_compounds(rec: dict, res: "Resources") -> None:
    """"5-nerved", "3-5-foliolate", "three-flowered": a count of the part named in the word.

    The word is split only when it has no term of its own ("3-lobed" is the quality trilobed when
    a rule says so) and its ending is in the reviewed table ``config/flora_counted_parts.tsv``.
    The counted part belongs to the row's entity (``count_container``); "3-jugate" counts pairs
    of leaflets. The row then follows the count pattern of :func:`normalize_counts`.
    """

    table = load_counted_parts()
    if not table:
        return
    number = lambda w: float(w) if w.isdigit() else float(_NUMBER_WORDS[w.lower()])  # noqa: E731
    for phenotype in rec.get("phenotypes") or []:
        if phenotype.get("merged_into") or phenotype.get("count_of"):
            continue
        if ncvc_guide._normalize(phenotype.get("unit")).lower() in LENGTH_UNITS:
            continue
        word = _PAREN_RE.sub("", ncvc_guide._normalize(phenotype.get("quality_en"))).strip().lower()
        match = _COMPOUND_COUNT.match(word)
        if match is None or match.group(3) not in table:
            continue
        if ground_phenotype(res, phenotype).kind == "assertion":
            continue  # the word is a quality with a term
        row = table[match.group(3)]
        high = number(match.group(2))
        low = number(match.group(1)) if match.group(1) else high
        if low > high:
            continue
        entity = _PAREN_RE.sub("", ncvc_guide._normalize(phenotype.get("entity_en"))).strip()
        part = row["part"]
        specific = f"{entity} {part}" if entity and not entity.lower().endswith(part) else entity
        counted, container = part, entity
        if specific and ground_bearer(res, {"entity_en": specific, "po_label": specific})[0]:
            counted, container = specific, ""  # PO names the part of this organ ("calyx lobe")
        elif _singular(entity.lower()) == part or not entity:
            container = ""
        phenotype.update({
            "count_of": counted, "count_container": container,
            "count_collection_size": int(row["collection_size"]) if row.get("collection_size") else None,
            "count_collection": False, "count_quality": phenotype.get("quality_en"),
            "entity_en": counted, "po_label": counted, "quality_en": "amount", "pato_label": "amount",
            "value_low": low, "value_high": high, "unit": "count", "count_from_compound": word,
        })


# Counts without a number (docs/odp/13-indefinite-count.md): the words, by the amount they state.
INDEFINITE_AMOUNTS = {
    "few": ["very few", "a few", "few", "peu nombreux", "peu nombreuses", "peu nombreuse", "pauci"],
    "several": ["several", "plusieurs"],
    "many": ["very numerous", "very many", "numerous", "many", "nombreux", "nombreuses", "nombreuse", "multi"],
}
_INDEFINITE_WORD = {word: amount for amount, words in INDEFINITE_AMOUNTS.items() for word in words}
_INDEFINITE_COMPOUND = re.compile(r"^(few|several|many|numerous|multi|pauci)\s*-+\s*([a-z]+)$", re.IGNORECASE)


def indefinite_counts(rec: dict, res: "Resources") -> None:
    """"seeds numerous", "few-flowered", "many-seeded": a count without a number.

    The counted part is stated as present, and the word for how many is kept with the row
    (``count_word``); the part named in a compound word comes from the reviewed table
    ``config/flora_counted_parts.tsv``, as for "5-flowered" (:func:`counts_from_compounds`).
    """

    table = load_counted_parts()
    for phenotype in rec.get("phenotypes") or []:
        if phenotype.get("merged_into") or phenotype.get("count_of"):
            continue
        if phenotype.get("value_low") is not None or phenotype.get("value_high") is not None:
            continue
        if (phenotype.get("qualifiers") or {}).get("negated") in (True, "true", "True"):
            continue
        original = _PAREN_RE.sub("", ncvc_guide._normalize(phenotype.get("quality_en"))).strip()
        word = original.lower()
        entity = _PAREN_RE.sub("", ncvc_guide._normalize(phenotype.get("entity_en"))).strip()
        compound = _INDEFINITE_COMPOUND.match(word)
        if word in _INDEFINITE_WORD:
            if not entity:
                continue
            amount, counted, container = _INDEFINITE_WORD[word], entity, ""
        elif compound and compound.group(2) in table and not table[compound.group(2)].get("collection_size"):
            amount = _INDEFINITE_WORD.get(compound.group(1).lower(), "many")
            part = table[compound.group(2)]["part"]
            specific = f"{entity} {part}" if entity and not entity.lower().endswith(part) else entity
            counted, container = part, entity
            if specific and ground_bearer(res, {"entity_en": specific, "po_label": specific})[0]:
                counted, container = specific, ""
            elif _singular(entity.lower()) == part or not entity:
                container = ""
        else:
            continue
        if ground_phenotype(res, phenotype).kind == "assertion":
            continue  # the word has a term of its own
        phenotype.update({
            "count_of": counted, "count_container": container, "count_quality": phenotype.get("quality_en"),
            "entity_en": counted, "po_label": counted, "quality_en": "present", "pato_label": "present",
            "count_word": {"amount": amount, "word": original},
        })
        # alternatives listed with the row belong to another quality of the sentence
        if isinstance(phenotype.get("qualifiers"), dict):
            phenotype["qualifiers"] = {**phenotype["qualifiers"], "alternatives": []}


_POSITION_KIND = {"side": "each_side", "node": "per_node", "axil": "per_axil", "apex": "at_region",
                  "base": "at_region", "tip": "at_region", "margin": "at_region"}


def count_position(res: "Resources", container: str, span_text: str, start: int) -> dict | None:
    """"lobes 3-10 on each side", "stomatal rows 5-6 on each side of midrib", "flowers 1-3 per
    node": the kind of place the count is taken at, with its cue in the statement and, where
    the source names it, the structure that marks the place (docs/odp/14-count-at-a-position.md).
    ``None`` when the cue does not stand, once, in the statement."""

    words = container.strip().split()
    kind = _POSITION_KIND.get(_singular(words[-1])) if words else None
    if kind is None:
        return None
    phrase = r"\s+".join(re.escape(w) for w in words) + r"(?:s|es)?"
    cue = re.compile(
        r"(?<![\w-])(?:(?:on|at|in|along|per|to)\s+)?(?:(?:each|either|every|both|the)\s+)?" + phrase
        + r"(?:\s+of\s+(?:the\s+|each\s+)?(?P<landmark>[a-z][a-z-]*(?:\s+[a-z][a-z-]*)?))?(?![\w-])",
        re.IGNORECASE,
    )
    found = list(cue.finditer(span_text))
    if len(found) != 1:
        return None
    match = found[0]
    landmark = ""
    name = match.group("landmark") or ("" if kind in {"each_side", "at_region"} else " ".join(words))
    if name:
        landmark = ground_bearer(res, {"entity_en": name, "po_label": name})[0] or ""
        if not landmark and " " in name:  # "midrib and"-like tails: the first word alone
            landmark = ground_bearer(res, {"entity_en": name.split()[0], "po_label": name.split()[0]})[0] or ""
    out = {"kind": kind, "position_text": span_text[match.start():match.end()],
           "start": start + match.start(), "end": start + match.end()}
    if landmark:
        out["landmark_term"] = landmark
    return out


# "two-seeded", "four-petalled", "one-flowered": a count of the part named by the stem.  "-lobed"
# and "-parted" are not here: "three-lobed" is the quality trilobed.
_COUNT_COMPOUND = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)-(seeded|petall?ed|sepall?ed|flowered|leaved|valved|ovuled)\b",
    re.IGNORECASE,
)
_COMPOUND_PART = {"seeded": "seed", "petalled": "petal", "petaled": "petal", "sepalled": "sepal", "sepaled": "sepal",
                  "flowered": "flower", "leaved": "leaf", "valved": "fruit valve", "ovuled": "ovule"}


def count_from_text(text: str) -> tuple[float, float, str] | None:
    """(low, high, counted part) of "four petals", "3-5 seeds", "a single seed", "two-seeded";
    else None."""

    value = lambda w: float(w) if w.isdigit() else float(_NUMBER_WORDS[w.lower()])  # noqa: E731
    compound = _COUNT_COMPOUND.search(text or "")
    if compound:
        number = value(compound.group(1))
        return number, number, _COMPOUND_PART[compound.group(2).lower()]
    match = _COUNT_PHRASE.search(text or "")
    if not match:
        return None
    low = value(match.group(1))
    high = value(match.group(2)) if match.group(2) else low
    return low, high, _singular(match.group(3))


_OR_CONNECTOR = re.compile(r"^\s*(?:,\s*)?(?:or|/|either)\b|^\s*/\s*$|^\s*,\s*$", re.IGNORECASE)


def alternatives_as_union(relation: dict, extras: list[dict]) -> dict | None:
    """"X or Y" (and "X, Y or Z") as one value, has_quality some (X or Y): an OWL union that
    entails exactly what the source states.  Continua and transitions stay relations: an
    intermediate value is neither endpoint, and a change in time is not a disjunction."""

    relations = [relation, *extras]
    if any(r["relation"]["interpretation"] != "taxon_level_alternatives" for r in relations):
        return None
    if any(r["pato_id"] != relation["pato_id"] for r in relations):
        return None
    if not all(_OR_CONNECTOR.search(r["relation"]["connector_text"]) for r in relations):
        return None  # "pink and white" is both colours, not either
    qualified = [r["relation"][f"{side}_operand"] for r in relations for side in ("from", "to")
                 if r["relation"].get(f"{side}_operand")]
    if any((o.get("degree_qualifier") or "unmodified") != "unmodified" or (o.get("value_qualifier") or "exact") != "exact"
           for o in qualified):
        return None  # a degree cue on one value ("pale yellow or white") stays a relation
    if qualified and len(relations) > 1:
        return None
    values = list(dict.fromkeys(v for r in relations for v in (r["relation"]["from_value"], r["relation"]["to_value"])))
    if len(values) < 2:
        return None
    operands = None
    if qualified or relation.get("across"):
        from flopo2.annotation.operands import make_operand

        rel = relation["relation"]
        second = rel.get("to_operand") or {}
        operands = [
            {"operand_index": 0, "value": rel["from_value"], "text": rel["from_text"], "start": rel["from_start"],
             "end": rel["from_end"], "degree_qualifier": "unmodified", "value_qualifier": "exact",
             "frequency_qualifier": "unspecified"},
            {**{"operand_index": 1, "value": rel["to_value"], "text": rel["to_text"], "start": rel["to_start"],
                "end": rel["to_end"], "degree_qualifier": "unmodified", "value_qualifier": "exact",
                "frequency_qualifier": "unspecified"}, **second, "operand_index": 1},
        ]
    return {"pato_id": relation["pato_id"], "values": values, "operands": operands,
            "across": bool(relation.get("across")),
            "start": min(r["relation"]["from_start"] for r in relations),
            "end": max(r["relation"]["to_end"] for r in relations)}


def merge_rules(
    base: list[NormalizationRule],
    extra_tables: Iterable[Path],
    override_tables: Iterable[Path] = (),
) -> list[NormalizationRule]:
    """Combine rule tables: ``override_tables`` first, then ``base``, then ``extra_tables``.

    A non-hold rule of a later table supersedes a base *hold* on the same word: a hold records
    that no ontology term existed when the base table was reviewed. Rules of ``override_tables``
    (reviewed corrections, e.g. 'petiolate' as the leaf quality FLOPO:0991023 rather than
    'petiole present') replace any base rule for the same word.
    """

    overrides = [rule for path in override_tables for rule in load_normalization_rules(path)]
    extra = [rule for path in extra_tables for rule in load_normalization_rules(path)]
    overridden = {(r.match_field, r.match_key) for r in overrides if r.kind != "hold"}
    grounded = overridden | {(r.match_field, r.match_key) for r in extra if r.kind != "hold"}
    kept = [
        r for r in base
        if (r.match_field, r.match_key) not in overridden
        and not (r.kind == "hold" and (r.match_field, r.match_key) in grounded)
    ]
    return [*overrides, *kept, *extra]


@dataclass(frozen=True)
class HoldRule:
    rule_id: str
    pdf_page: int
    action: str
    entity_regex: str
    quality_regex: str
    source_regex: str
    reason_code: str
    reason: str
    evidence: str

    def matches(self, page: int, phenotype: dict) -> bool:
        if page != self.pdf_page or self.action not in {"hold", "hold_all"}:
            return False
        if self.action == "hold_all":
            return True
        checks = (
            (self.entity_regex, (phenotype.get("entity_en"), phenotype.get("po_label"))),
            (self.quality_regex, (phenotype.get("quality_en"), phenotype.get("pato_label"))),
            (self.source_regex, (phenotype.get("source_en"),)),
        )
        for pattern, texts in checks:
            if pattern and not any(
                re.search(pattern, str(text or ""), re.IGNORECASE) for text in texts
            ):
                return False
        return True


def load_hold_rules(path: Path = DEFAULT_HOLDS) -> list[HoldRule]:
    rules: list[HoldRule] = []
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            values = {name: (row.get(name) or "").strip() for name in HoldRule.__annotations__}
            values["pdf_page"] = int(values["pdf_page"])
            rules.append(HoldRule(**values))
    return rules


# ---------------------------------------------------------------------------------------------
# Resources
# ---------------------------------------------------------------------------------------------


@dataclass
class Resources:
    po_lexicon: dict[str, list[str]]
    pato_lexicon: dict[str, list[str]]
    po_labels: dict[str, str]
    pato_labels: dict[str, str]
    po_catalog: set[str]
    pato_catalog: set[str]
    flopo_catalog: set[str]
    attribute_ids: set[str]
    combos: dict
    eq_registry: dict
    signature_registry: dict
    flopo_labels: dict[str, str]
    rules: list[NormalizationRule]
    holds: list[HoldRule]
    # Atlas options (off for the reviewed default run): colour phrases read on the ISCC-NBS
    # backbone (flopo2.ingest.colour_words), and alternatives/continua as qualitative relations.
    colour_words: dict | None = None
    relations: bool = False
    absence_as_negation: bool = False
    compound_habits: bool = False
    # For PATO_LABEL_TRAPS the reviewed rule wins over the transcriber's PATO label, which takes
    # PATO names at face value ("ovate" is PATO's solid egg shape, "pubescent" its puberty quality).
    rules_over_pato_label: bool = False
    pato_terms: dict | None = None
    llm_relations: dict | None = None  # (source_id, row) -> flopo2.ingest.llm_relations answer
    llm_relation_chains: dict | None = None  # same key -> answer splitting 3+ values
    rereads: dict | None = None  # same key -> flopo2.ingest.llm_reread answer
    context_words: dict | None = None  # reviewed readings of the stage qualifier (CONTEXT_WORDS)

    def rule_for(self, field_name: str, key: str, bearer_texts: Iterable[str]):
        bearer_texts = list(bearer_texts)
        for rule in self.rules:
            if (
                rule.match_field == field_name
                and rule.match_key == key
                and rule.bearer_ok(bearer_texts)
            ):
                return rule
        return None


def _labels(path: Path) -> dict[str, str]:
    with Path(path).open(encoding="utf-8", newline="") as fh:
        return {row["id"]: row.get("label", "") for row in csv.DictReader(fh, delimiter="\t")}


def _flopo_labels(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("deprecated", "0") != "0":
                continue
            out[row["flopo_iri"].rsplit("/", 1)[-1]] = row.get("label", "")
    return out


def load_resources(
    *,
    po_obo: Path = Path("ont/plant_ontology.obo"),
    po_lexicon: Path = Path("config/po_lexicon.tsv"),
    pato_lexicon: Path = Path("config/pato_lexicon.tsv"),
    flopo_registry: Path = Path("config/flopo_id_registry.tsv"),
    combinations: Path = Path("config/valid_combinations.tsv"),
    normalization: Path = DEFAULT_NORMALIZATION,
    holds: Path = DEFAULT_HOLDS,
) -> Resources:
    res = Resources(
        po_lexicon=ncvc_guide.load_obo_exact_lexicon(po_obo, "PO"),
        pato_lexicon=ncvc_guide.load_lexicon(pato_lexicon),
        po_labels=_labels(po_lexicon),
        pato_labels=_labels(pato_lexicon),
        po_catalog=gates.load_catalog_ids(po_lexicon),
        pato_catalog=gates.load_catalog_ids(pato_lexicon),
        flopo_catalog=gates.load_flopo_ids(flopo_registry),
        attribute_ids=gates.load_pato_attribute_terms(pato_lexicon),
        combos=gates.load_combinations(combinations),
        eq_registry=gates.load_eq_registry(flopo_registry),
        signature_registry=gates.load_signature_registry(flopo_registry),
        flopo_labels=_flopo_labels(flopo_registry),
        rules=load_normalization_rules(normalization),
        holds=load_hold_rules(holds),
    )
    check_rule_identifiers(res)
    return res


def check_rule_identifiers(res: Resources) -> None:
    """Refuse a rule table that names an identifier absent from the live catalogs."""

    problems: list[str] = []
    for rule in res.rules:
        if rule.po_id and rule.po_id not in res.po_catalog | res.flopo_catalog:
            problems.append(f"{rule.rule_id}: unknown bearer {rule.po_id}")
        if rule.pato_id and rule.pato_id not in res.pato_catalog:
            problems.append(f"{rule.rule_id}: unknown PATO {rule.pato_id}")
        if rule.container_id and rule.container_id not in res.po_catalog | res.flopo_catalog:
            problems.append(f"{rule.rule_id}: unknown whole {rule.container_id}")
        for flopo in (rule.value_term, rule.flopo_class):
            if flopo and flopo not in res.flopo_labels:
                problems.append(f"{rule.rule_id}: unknown or deprecated FLOPO {flopo}")
    if problems:
        raise ValueError("; ".join(problems))


def _label(res: Resources, identifier: str) -> str:
    return (
        res.po_labels.get(identifier)
        or res.pato_labels.get(identifier)
        or res.flopo_labels.get(identifier)
        or ""
    )


# ---------------------------------------------------------------------------------------------
# Span location
# ---------------------------------------------------------------------------------------------


def _find_all(text: str, phrase: str, *, casefold: bool) -> list[int]:
    if not phrase:
        return []
    left = r"(?<!\w)" if phrase[0].isalnum() else ""
    right = r"(?!\w)" if phrase[-1].isalnum() else ""
    flags = re.IGNORECASE if casefold else 0
    return [m.start() for m in re.finditer(left + re.escape(phrase) + right, text, flags)]


def _clause_bounds(text: str, position: int) -> tuple[int, int]:
    """The clause (between ``;`` or sentence-final ``.``, not decimal points) holding a position."""

    breaks = [m.start() for m in _CLAUSE_BREAK.finditer(text)]
    left = max([b + 1 for b in breaks if b < position], default=0)
    right = min([b for b in breaks if b >= position], default=len(text))
    return left, right


def _pick(
    starts: list[int],
    cursor: int,
    used: frozenset[int] = frozenset(),
    covered: tuple[tuple[int, int], ...] = (),
    text: str = "",
) -> int | None:
    """First occurrence at/after the cursor, else a unique one; spans already used lose ties.

    With ``covered`` (spans of measurement statements) and ``text``, an occurrence lying inside
    a measurement loses to a free one in the cursor's clause, even one before the
    cursor: transcriptions do not always list statements in printed order ("long terminal
    spikes" listed as terminal, then long, must not take the "long" of a later "10.5 mm long").
    """

    if covered and text:
        free = [s for s in starts if s not in used and not any(a <= s < b for a, b in covered)]
        inside = [s for s in starts if s not in free]
        if free and inside:
            left, right = _clause_bounds(text, cursor)
            same = [s for s in free if left <= s < right]
            after = [s for s in free if s >= cursor]
            if same:
                return min(same, key=lambda s: (s < cursor, abs(s - cursor)))
            if after:
                return after[0]
    fresh = [s for s in starts if s not in used]
    for pool in (fresh, starts):
        after = [s for s in pool if s >= cursor]
        if after:
            return after[0]
        if len(pool) == 1:
            return pool[0]
    return None


def _phrase_variants(phrase: str) -> list[str]:
    phrase = ncvc_guide._normalize(phrase)
    out = [phrase]
    stripped = ncvc_guide._normalize(_PAREN_RE.sub("", phrase))
    out.append(stripped)
    out.append(stripped.strip(" ,;.:"))
    return [p for p in dict.fromkeys(out) if p]


_DASHES = "-‐‑‒–—"
_TOKEN_RE = re.compile(r"[\w.%s×]+" % _DASHES)
_STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "with",
    "of",
    "in",
    "and",
    "its",
    "it",
    "their",
    "has",
    "have",
    "be",
    "being",
    "which",
    "that",
    "sic",
    "on",
    "at",
    "by",
    "as",
}
_WINDOW_BREAK = re.compile(r"[.;]\s")
_CLAUSE_BREAK = re.compile(r";|\.(?!\d)")


def _tokens(text: str) -> list[tuple[str, int, int]]:
    out = []
    for match in _TOKEN_RE.finditer(text):
        token = match.group(0).strip(".")
        if not token:
            continue
        start = match.start() + match.group(0).index(token)
        out.append((token.lower(), start, start + len(token)))
    return out


def _token_equal(want: str, have: str) -> bool:
    want = re.sub(f"[{_DASHES}]", "-", want)
    have = re.sub(f"[{_DASHES}]", "-", have)
    if any(ch.isdigit() for ch in want):
        return want == have
    if want == have:
        return True
    stem = want[: max(3, len(want) - 2)]
    return len(want) >= 3 and have.startswith(stem) and abs(len(have) - len(want)) <= 3


def _token_window(
    text: str,
    phrase: str,
    cursor: int,
    used: frozenset[int] = frozenset(),
    covered: tuple[tuple[int, int], ...] = (),
) -> tuple[int, int] | None:
    """Smallest in-order window of the phrase's content tokens within one clause."""

    wanted = [t for t, _s, _e in _tokens(_PAREN_RE.sub("", phrase)) if t not in _STOPWORDS]
    if not wanted:
        return None
    have = _tokens(text)
    limit = 3 * len(wanted) + 3
    hits: list[tuple[int, int]] = []
    for i, (token, start, _end) in enumerate(have):
        if not _token_equal(wanted[0], token):
            continue
        j, k, end = i, 1, have[i][2]
        while k < len(wanted) and j + 1 < len(have) and j + 1 - i < limit:
            j += 1
            if _WINDOW_BREAK.search(text[have[j - 1][2] : have[j][1] + 1]):
                break
            if _token_equal(wanted[k], have[j][0]):
                k += 1
                end = have[j][2]
        if k == len(wanted):
            hits.append((start, end))
    starts = [s for s, _e in hits]
    chosen = _pick(starts, cursor, used, covered, text)
    if chosen is None:
        return None
    return next(h for h in hits if h[0] == chosen)


def locate_span(
    text: str,
    source_phrase: str,
    fallback_words: Iterable[tuple[str, str]],
    cursor: int = 0,
    used: frozenset[int] = frozenset(),
    covered: tuple[tuple[int, int], ...] = (),
) -> tuple[int, int, str] | None:
    """Return ``(start, end, method)`` for a transcribed phrase inside the segment text.

    The literal ``source_en`` is tried first (exact, then case-insensitive, then without
    bracketed transcriber notes), then an in-order window of its content tokens inside one
    clause; failing that, the first of ``fallback_words`` found after the cursor (or occurring
    exactly once) is used. Returns ``None`` when nothing is locatable.
    """

    for variant in _phrase_variants(source_phrase):
        for casefold, method in ((False, "source_en_exact"), (True, "source_en_casefold")):
            start = _pick(_find_all(text, variant, casefold=casefold), cursor, used, covered, text)
            if start is not None:
                return start, start + len(variant), method
    window = _token_window(text, source_phrase, cursor, used, covered)
    if window is not None:
        return window[0], window[1], "source_en_token_window"
    for word, method in fallback_words:
        word = ncvc_guide._normalize(word)
        if len(word) < 3:
            continue
        start = _pick(_find_all(text, word, casefold=True), cursor, used, covered, text)
        if start is not None:
            return start, start + len(word), method
    return None


def _fallback_words(phenotype: dict) -> list[tuple[str, str]]:
    """Whole quality phrases first, then their individual words (a weaker, review-only anchor)."""

    whole: list[tuple[str, str]] = []
    parts: list[tuple[str, str]] = []
    for value in (phenotype.get("quality_en"), phenotype.get("pato_label")):
        key = normalize_key(value)
        if key:
            whole.append((key, "quality_word"))
            parts.extend(
                (part, "quality_word_partial")
                for part in re.split(r"[\s,/]+", key)
                if len(part) > 3 and part != key
            )
    return list(dict.fromkeys(whole + parts))


def _bearer_mention(text: str, start: int, end: int, phenotype: dict) -> tuple[int, int] | None:
    """Exact bearer word inside the anchored span, if the entity is named there."""

    span = text[start:end]
    candidates: list[str] = []
    for value in (phenotype.get("entity_en"), phenotype.get("po_label")):
        key = normalize_key(value)
        if not key:
            continue
        candidates.extend([key + "es", key + "s", key])
        if key.endswith("f"):
            candidates.append(key[:-1] + "ves")
        if key.endswith("y"):
            candidates.append(key[:-1] + "ies")
    for candidate in sorted(dict.fromkeys(candidates), key=len, reverse=True):
        hits = _find_all(span, candidate, casefold=True)
        if len(hits) == 1:
            return start + hits[0], start + hits[0] + len(candidate)
    return None


# ---------------------------------------------------------------------------------------------
# Grounding
# ---------------------------------------------------------------------------------------------


@dataclass
class Grounding:
    """Outcome of normalizing one transcribed phenotype row."""

    kind: str  # assertion | unresolved
    po_id: str = ""
    pato_id: str = ""
    value_terms: list[str] = field(default_factory=list)
    flopo_class: str = ""
    reason: str = ""
    provenance: list[str] = field(default_factory=list)
    normalization_status: str = "auto"
    rule_ids: list[str] = field(default_factory=list)
    approximate: str = ""  # cue word of a RELATED ("-ish") colour reading
    negate: bool = False  # the rule itself states an absence ("leafless", "spineless")


def ground_bearer(res: Resources, phenotype: dict) -> tuple[str, str, str]:
    """Return ``(po_id, provenance, rule_id)`` for the transcribed bearer."""

    for value in (phenotype.get("po_label"), phenotype.get("entity_en")):
        key = ncvc_guide._normalize(value).lower()
        ids = res.po_lexicon.get(key, [])
        if len(ids) == 1:
            return ids[0], f"bearer: exact PO label/EXACT synonym {key!r} -> {ids[0]}", ""
    for value in (phenotype.get("po_label"), phenotype.get("entity_en")):
        rule = res.rule_for("bearer", normalize_key(value), [])
        # a rule proposed from the lexicon may name a class PO has since made obsolete
        if rule and (rule.po_id in res.po_catalog or rule.po_id in res.flopo_catalog):
            return (
                rule.po_id,
                f"bearer: reviewed rule {rule.rule_id} {normalize_key(value)!r} -> {rule.po_id} "
                f"({rule.evidence})",
                rule.rule_id,
            )
    return "", "", ""


# "sub-" before a value word means "almost, not quite" (suborbicular, subentire, subequal,
# subopposite): the value itself, qualified as approximate, the reading RELATED colour words get.
# A word with its own rule or term (subsessile, subacute, subglobose, submerged) never gets here.
_SUB_PREFIX = re.compile(r"sub-?([a-z][a-z-]{3,})")
_MORE_OR_LESS = re.compile(r"^(?:±|\+\s*/\s*-|\+-|more\s+or\s+less)\s*", re.IGNORECASE)
_MORE_OR_LESS_CUE = r"(?:±|\+\s*/\s*-|\+-|more\s+or\s+less)"
_NOT_SUB_VALUES = {"shrub", "shrubby", "tree", "species", "family", "genus"}


def ground_phenotype(res: Resources, phenotype: dict) -> Grounding:
    grounding = _ground_phenotype(res, phenotype)
    if grounding.kind == "unresolved" and grounding.reason == "no_ontology_term_for_quality":
        word = str(phenotype.get("quality_en") or "")
        cue = _MORE_OR_LESS.match(word.strip())
        if cue and word.strip()[cue.end():].strip():
            # "± erect", "more or less glabrous": the value, qualified as approximate
            rest = word.strip()[cue.end():].strip()
            base = ground_phenotype(res, {**phenotype, "quality_en": rest, "pato_label": ""})
            if base.kind == "assertion" and not base.negate:
                if not base.approximate:
                    base.approximate = cue.group(0).strip()
                base.normalization_status = "proposed"
                base.provenance.append(f"quality: {word.strip()!r} read as approximately {rest!r} ('±' cue)")
                return base
        match = _SUB_PREFIX.fullmatch(normalize_key(word))
        if match and match.group(1) not in _NOT_SUB_VALUES:
            base = _ground_phenotype(res, {**phenotype, "quality_en": match.group(1), "pato_label": ""})
            if base.kind == "assertion" and not base.negate and not base.approximate:
                base.approximate = word.strip()
                base.normalization_status = "proposed"
                base.provenance.append(
                    f"quality: {word.strip()!r} read as approximately {match.group(1)!r} ('sub-' pattern)"
                )
                return base
    return grounding


def _ground_phenotype(res: Resources, phenotype: dict) -> Grounding:
    po_id, bearer_prov, bearer_rule = ground_bearer(res, phenotype)
    provenance = [bearer_prov] if bearer_prov else []
    rule_ids = [bearer_rule] if bearer_rule else []
    status = "proposed" if bearer_rule else "auto"
    bearer_texts = [
        phenotype.get("entity_en", ""),
        phenotype.get("po_label", ""),
        res.po_labels.get(po_id, ""),
    ]

    if res.colour_words is not None and phenotype.get("value_low") is None and phenotype.get("value_high") is None:
        for text in (phenotype.get("quality_en"), phenotype.get("pato_label")):
            colour = colour_value(str(text or ""), res.colour_words)
            if colour is None:
                continue
            value, scope, reading = colour
            if not po_id:
                return Grounding("unresolved", pato_id=COLOUR_ATTRIBUTE, reason="missing_or_unsupported_bearer",
                                 provenance=provenance)
            provenance.append(f"quality: colour {text!r} -> {value} ({scope}; {reading}; flopo2.ingest.colour_words)")
            return Grounding(
                "assertion", po_id=po_id, pato_id=COLOUR_ATTRIBUTE, value_terms=[value],
                provenance=provenance, normalization_status="proposed",
                approximate=str(text) if scope == "RELATED" else "",
            )

    pato_id = ""
    negate = False
    pato_label = ncvc_guide._normalize(phenotype.get("pato_label")).lower()
    ids = res.pato_lexicon.get(pato_label, []) if pato_label else []
    quality_key = normalize_key(phenotype.get("quality_en"))
    label_trap = bool(res.rules_over_pato_label and pato_label in PATO_LABEL_TRAPS
                      and res.rule_for("quality", pato_label, bearer_texts))
    if label_trap or (res.rules_over_pato_label and quality_key in PATO_LABEL_TRAPS and res.rule_for(
        "quality", quality_key, bearer_texts
    )):
        ids = []
    if len(ids) == 1:
        pato_id = ids[0]
        provenance.append(f"quality: exact PATO lexicon label/synonym {pato_label!r} -> {pato_id}")
        if res.rules_over_pato_label and pato_id == PATO_PUBERTY:
            pato_id = PATO_BOTANICAL_PUBESCENCE
            provenance.append(f"quality: plant pubescence, not puberty -> {pato_id}")
    elif len(ids) > 1:
        return Grounding("unresolved", reason="pato_label_collision", po_id=po_id)

    if not pato_id:
        key = normalize_key(phenotype.get("quality_en"))
        rule = res.rule_for("quality", key, bearer_texts)
        if rule is None and label_trap:
            # "broadly acute" transcribed with the label "acute": the reviewed rule for the label
            key = pato_label
            rule = res.rule_for("quality", key, bearer_texts)
        if rule is None:
            direct = res.pato_lexicon.get(key, [])
            if len(direct) == 1:
                pato_id = direct[0]
                provenance.append(
                    f"quality: quality_en {key!r} is an exact PATO lexicon label/synonym -> "
                    f"{pato_id}"
                )
            else:
                return Grounding(
                    "unresolved",
                    po_id=po_id,
                    reason="no_ontology_term_for_quality",
                    provenance=provenance,
                )
        else:
            rule_ids.append(rule.rule_id)
            rule_prov = f"quality: reviewed rule {rule.rule_id} {key!r} -> {rule.target_label} ({rule.evidence})"
            if rule.kind == "hold":
                return Grounding(
                    "unresolved",
                    po_id=po_id,
                    reason=f"no_ontology_term:{rule.target_label}",
                    provenance=[*provenance, rule_prov],
                    rule_ids=rule_ids,
                )
            if rule.kind == "flopo_phenotype_class":
                return Grounding(
                    "unresolved",
                    po_id=po_id or WHOLE_PLANT,
                    flopo_class=rule.flopo_class,
                    reason="flopo_phenotype_class_without_eq_signature",
                    provenance=[*provenance, rule_prov],
                    rule_ids=rule_ids,
                )
            status = "proposed"
            provenance.append(rule_prov)
            pato_id = rule.pato_id
            if rule.kind in ("entity_presence", "entity_absence"):
                po_id = rule.po_id
                if rule.kind == "entity_absence":
                    pato_id, negate = PATO_PRESENT, True
            elif rule.kind == "negated_value":
                # "unscented", "spineless": the privative word negates a quality
                negate = True
                if rule.value_term and po_id:
                    return Grounding(
                        "assertion", po_id=po_id, pato_id=rule.pato_id, value_terms=[rule.value_term],
                        provenance=provenance, normalization_status=status, rule_ids=rule_ids, negate=True,
                    )
            elif rule.kind == "flopo_value" and po_id:
                return Grounding(
                    "assertion",
                    po_id=po_id,
                    pato_id=rule.pato_id,
                    value_terms=[rule.value_term],
                    provenance=provenance,
                    normalization_status=status,
                    rule_ids=rule_ids,
                )
    if not po_id:
        return Grounding(
            "unresolved",
            pato_id=pato_id,
            reason="missing_or_unsupported_bearer",
            provenance=provenance,
            rule_ids=rule_ids,
        )
    if po_id not in res.po_catalog and po_id not in res.flopo_catalog:
        return Grounding("unresolved", pato_id=pato_id, reason="bearer_not_in_catalog")
    return Grounding(
        "assertion",
        po_id=po_id,
        pato_id=pato_id,
        provenance=provenance,
        normalization_status=status,
        rule_ids=rule_ids,
        negate=negate,
    )


# ---------------------------------------------------------------------------------------------
# Measurement bounds
# ---------------------------------------------------------------------------------------------


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_bounds(
    low: Any, high: Any, cue_text: str
) -> tuple[float | None, float | None, str, str]:
    """Return ``(low, high, bound_type, problem)`` for one printed value or range.

    A single printed value stored only as an upper (or lower) bound becomes ``low == high``
    unless the text carries an explicit comparator. ``problem`` is non-empty when the
    comparator is one the gate/validator cannot represent (e.g. *less than*, *reaching*).
    """

    low, high = _num(low), _num(high)
    if low is not None and high is not None:
        if low > high:
            low, high = high, low
        return low, high, ("single" if low == high else "range"), ""
    if low is None and high is None:
        return None, None, "none", ""
    if high is not None:
        if _NEGATED_UPPER_RE.search(cue_text):
            return None, high, "upper", "upper_bound_cue_not_supported"  # "rarely less than 7 mm"
        if gates.UPPER_BOUND_EVIDENCE.search(cue_text):
            return None, high, "upper", ""
        if _UNSUPPORTED_UPPER_RE.search(cue_text):
            return None, high, "upper", "upper_bound_cue_not_supported"
        return high, high, "single", ""
    if _LOWER_CUE_RE.search(cue_text):
        return low, None, "lower", ""
    return low, low, "single", ""


_NUMBER = r"\d+(?:[.,]\d+)?"
_DASH = r"[-–—]"
_RANGE_WITH_EXTREMES = re.compile(
    rf"(?:\(\s*({_NUMBER})\s*(?:{_DASH}\s*\)|\)\s*{_DASH})\s*)?"
    rf"({_NUMBER})(?:\s*{_DASH}+\s*({_NUMBER}))?"
    rf"\s*(?:\(\s*{_DASH}\s*({_NUMBER})\s*\))?"
)


def range_extremes(span_text: str, low: Any, high: Any) -> dict | None:
    """Read "(2-)3-8(-11)": the usual range 3-8 with the rare extremes 2 and 11.

    Returns ``{low, high, min_extreme, max_extreme, text}`` for the one printed range of the
    span that has an extreme in parentheses and contains the transcribed bounds; ``None`` when
    there is none, or more than one ("(6-)12(-26) x (19-)21-24(-42) mm" is decided by the
    transcribed numbers). The transcriber often folds an extreme into the range ("3-6(-13)"
    as 6-13); the printed usual range replaces it.
    """

    want = {v for v in (_num(low), _num(high)) if v is not None}
    if not want:
        return None
    number = lambda g: None if g is None else float(g.replace(",", "."))  # noqa: E731
    found = []
    for match in _RANGE_WITH_EXTREMES.finditer(span_text):
        if match.group(1) is None and match.group(4) is None:
            continue
        least, first, second, most = (number(match.group(i)) for i in (1, 2, 3, 4))
        second = first if second is None else second
        if first > second or (least is not None and least >= first) or (most is not None and most <= second):
            continue
        if want <= {v for v in (least, first, second, most) if v is not None}:
            found.append({"low": None if _num(low) is None else first, "high": second,
                          "min_extreme": least, "max_extreme": most, "text": match.group(0).strip()})
    return found[0] if len(found) == 1 else None


# "drying black", "black when dry": the dried specimen, not the living plant
_DRIED_CUE = re.compile(
    r"\b(?:drying|dries|when\s+dr(?:y|ied)|on\s+drying|after\s+drying|in\s+sicco|in\s+(?:the\s+)?dr(?:y|ied)\s+state)\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------------------------
# Record annotation
# ---------------------------------------------------------------------------------------------


@dataclass
class Disposition:
    row: dict
    status: str  # accepted | review | held | unresolved | unanchored
    reason: str
    assertion: dict | None = None


def _hold_for(res: Resources, page: int, phenotype: dict) -> HoldRule | None:
    for rule in res.holds:
        if rule.matches(page, phenotype):
            return rule
    return None


def _page_provenance(rec: dict) -> str:
    printed = rec.get("printed_pages") or []
    printed_text = "-".join(str(p) for p in printed)
    return (
        f"source: {rec.get('source') or ncvc_guide.SOURCE} pdf_page={int(rec['pdf_page'])}"
        + (f" printed_pages={printed_text}" if printed_text else "")
        + f" phenotype_row={{row}}; transcription {EXTRACTOR}"
    )


def _arabic_statement(
    ar_record: dict | None, source_ar: str, cursor: int
) -> tuple[dict | None, int]:
    if ar_record is None or not source_ar:
        return None, cursor
    text = ar_record["text"]
    phrase = ncvc_guide._normalize(source_ar)
    start = _pick(_find_all(text, phrase, casefold=False), cursor)
    if start is None:
        return None, cursor
    end = start + len(phrase)
    statement_id = stable_statement_id(ar_record, start, end, phrase)
    return (
        {
            "statement_id": statement_id,
            "verbatim_text": phrase,
            "start": start,
            "end": end,
            "language": "ar",
            "document_start": ar_record["char_start"] + start,
            "document_end": ar_record["char_start"] + end,
        },
        end,
    )


def _base_assertion(organ: str) -> dict[str, Any]:
    return {
        "po_id": "",
        "pato_id": "",
        "negated": False,
        "negation_scope": "",
        "organ": organ,
        "source_text": "",
        "source_start": None,
        "source_end": None,
        "bearer_start": None,
        "bearer_end": None,
        "modality_start": None,
        "modality_end": None,
        "extractor": EXTRACTOR,
        "value_low": None,
        "value_high": None,
        "value_low_inclusive": True,
        "value_high_inclusive": True,
        "unit": "",
        "value_text": "",
        "trait": "",
        "modifier": "",
        "cardinality": "",
        "confidence": None,
        "raw_entity_text": "",
        "raw_quality_text": "",
        "entity_mention_id": "",
        "quality_mention_ids": [],
        "value_operator": "atomic",
        "bearer_context_qualities": [],
        "developmental_stage_contexts": [],
        "developmental_stage_operator": "atomic",
        "normalization_status": "auto",
        "mapping_provenance": [],
        "source_statement_id": "",
        "frequency_qualifier": "unspecified",
        "epistemic_modality": "asserted",
        "value_qualifier": "exact",
        "degree_qualifier": "unmodified",
        "modality_text": "",
        "season_contexts": [],
        "season_operator": "atomic",
        "value_terms": [],
    }


def _modality(text: str, start: int, end: int, frequency: str) -> tuple[str, int, int] | None:
    """Locate a frequency cue inside the clause holding the anchor (unique occurrence only)."""

    word = frequency.strip().lower()
    if word not in _FREQUENCY_WORDS:
        return None
    left = max(text.rfind(";", 0, start), text.rfind(".", 0, start)) + 1
    right_candidates = [p for p in (text.find(";", end), text.find(".", end)) if p != -1]
    right = min(right_candidates) if right_candidates else len(text)
    hits = _find_all(text[left:right], word, casefold=True)
    if len(hits) != 1:
        return None
    cue_start = left + hits[0]
    return text[cue_start : cue_start + len(word)], cue_start, cue_start + len(word)


# ---------------------------------------------------------------------------------------------
# Qualitative value relations (atlas option): "ovate to oblong", "red tending to orange-yellow"
# ---------------------------------------------------------------------------------------------

_RELATION_CONNECTORS = [
    (re.compile(r"\s+(?:becoming|turning|fading\s+to|ageing\s+to|aging\s+to|changing\s+to|then)\s+", re.I), "temporal_transition"),
    (re.compile(r"\s+(?:tending\s+to(?:wards)?|grading\s+(?:in)?to|passing\s+into)\s+", re.I), "continuum"),
    (re.compile(r"\s+to\s+|\s+[-–—]\s+", re.I), "continuum"),
    (re.compile(r"\s+or\s+|\s*/\s*", re.I), "taxon_level_alternatives"),
]


def _side_class(res: "Resources", bearer: str, side: str) -> str:
    """PO's class of the abaxial or adaxial side of a bearer, or ``""`` (the reviewed table of
    :func:`flopo2.annotation.positional.surface_scope`)."""

    from flopo2.annotation.positional import surface_scope

    mapped = surface_scope(bearer, side, 0, 0)
    return mapped.scope_class if mapped is not None and mapped.scope_class in res.po_catalog else ""


def _attribute_ancestors(res: "Resources", value: str) -> list[str]:
    """Attribute-slim ancestors of a PATO value (itself first if it is one), nearest first.

    An attribute's own ancestors are included: a FLOPO value beneath 2-D shape and a PATO value
    beneath shape share the attribute shape."""

    terms = res.pato_terms or {}
    out, frontier, seen = [], [value.replace("_", ":", 1)], set()
    while frontier:
        current = frontier.pop(0)
        local = current.replace(":", "_", 1)
        if local in res.attribute_ids and local not in out:
            out.append(local)
        seen.add(current)
        term = terms.get(current)
        frontier += [p for p in (term.is_a if term else []) if p not in seen]
    return out


# Attributes too general to relate two values: "spiny or hairy" share only morphology.
_TOO_GENERAL_ATTRIBUTES = {"PATO_0000001", "PATO_0000051", "PATO_0001241"}
QUALITY_ROOT = "PATO_0000001"  # top-level quality of a union across attributes
# PATO has no habit attribute: the growth forms (herbaceous, ligneous, arborescent, frutescent,
# suffrutescent) are related under morphology, as the FLOPO growth-form terms are placed.
_MORPHOLOGY = "PATO_0000051"
_HABIT_VALUES = {"PATO_0002352", "PATO_0002348", "FLOPO_0987001", "FLOPO_0987002", "FLOPO_0987003"}


def ground_value(res: "Resources", word: str, bearer_texts: list[str]) -> tuple[str, list[str]] | None:
    """Ground one quality word to ``(value id, attribute ids nearest first)``."""

    grounded = _ground_value(res, word, bearer_texts)
    if grounded is None:
        return None
    if grounded[0] in _HABIT_VALUES:
        return grounded[0], [_MORPHOLOGY]
    return grounded[0], [a for a in grounded[1] if a not in _TOO_GENERAL_ATTRIBUTES]


def _ground_value(res: "Resources", word: str, bearer_texts: list[str]) -> tuple[str, list[str]] | None:

    if res.colour_words is not None:
        colour = colour_value(word, res.colour_words)
        if colour is not None:
            return colour[0], [COLOUR_ATTRIBUTE]
    key = normalize_key(word)
    rule = res.rule_for("quality", key, bearer_texts)
    if rule is not None and rule.kind == "pato" and rule.pato_id:
        return rule.pato_id, _attribute_ancestors(res, rule.pato_id)
    if rule is not None and rule.kind == "flopo_value" and rule.value_term:
        return rule.value_term, _attribute_ancestors(res, rule.pato_id) or [rule.pato_id]
    ids = res.pato_lexicon.get(key, [])
    if len(ids) == 1:
        return ids[0], _attribute_ancestors(res, ids[0])
    return None


def build_relation(
    res: "Resources", phenotype: dict, text: str, start: int, end: int, po_id: str
) -> dict | None:
    """A qualitative value relation between the row's quality and its one alternative."""

    alternatives = [a for a in (phenotype.get("qualifiers") or {}).get("alternatives") or [] if str(a).strip()]
    if len(alternatives) != 1 or not po_id:
        return None
    bearer_texts = [phenotype.get("entity_en", ""), phenotype.get("po_label", "")]
    window_start, window_end = max(0, start - 60), min(len(text), end + 60)
    window = text[window_start:window_end]
    first_words = [w for w in (phenotype.get("pato_label"), str(phenotype.get("quality_en") or "").split(" to ")[0].split(" or ")[0]) if w]
    for first in first_words:
        for match in re.finditer(re.escape(first.strip()), window, re.I):
            from_start, from_end = window_start + match.start(), window_start + match.end()
            rest = text[from_end:window_end]
            for pattern, interpretation in _RELATION_CONNECTORS:
                connector = pattern.match(rest)
                if not connector:
                    continue
                to_start = from_end + connector.end()
                alt = re.search(re.escape(str(alternatives[0]).strip()), text[to_start:window_end], re.I)
                if not alt or text[to_start : to_start + alt.start()].count(",") or alt.start() > 30:
                    continue
                to_end = to_start + alt.end()
                left = ground_value(res, text[from_start:from_end], bearer_texts)
                right = ground_value(res, alternatives[0], bearer_texts)
                if not left or not right or left[0] == right[0]:
                    return None
                common = [a for a in left[1] if a in right[1]]
                across = False
                if not common:
                    nearest = nearest_shared_attribute([left[0], right[0]], res.attribute_ids)
                    if nearest:
                        common = [nearest]  # the values share an attribute after all: primary pattern
                if not common:
                    # Secondary pattern (docs/odp/alternatives-across-attributes.md): "woody or
                    # fleshy". Only for a plain "or", and only because the two qualities share
                    # no attribute: the same-attribute check above stays the rule.
                    if interpretation != "taxon_level_alternatives" or not re.fullmatch(
                        r"\s*,?\s*or\s+", connector.group(0), re.IGNORECASE
                    ):
                        return None
                    decision = load_union_pairs().get(tuple(sorted((left[0], right[0]))))
                    if decision == "reject" or normalize_key(alternatives[0]) in {"not", "otherwise", "absent", "none"}:
                        return None
                    if decision != "accept":
                        return {"unreviewed_pair": "|".join(sorted((left[0], right[0])))}
                    common, across = [QUALITY_ROOT], True
                if not text[from_end:to_start]:
                    # "whitishstramineous": two words run together in the source (a lost line
                    # break); a relation needs the connector that states it
                    return None
                return {
                    "pato_id": common[0],
                    "across": across,
                    "relation": {
                        "interpretation": interpretation,
                        "from_value": left[0],
                        "to_value": right[0],
                        "from_text": text[from_start:from_end],
                        "from_start": from_start,
                        "from_end": from_end,
                        "connector_text": text[from_end:to_start],
                        "connector_start": from_end,
                        "connector_end": to_start,
                        "to_text": text[to_start:to_end],
                        "to_start": to_start,
                        "to_end": to_end,
                    },
                }
    return None


_PREVIOUS_WORD = re.compile(r"([A-Za-z][A-Za-z-]*)\s+$")
# "dioecious or rarely monoecious": the frequency belongs to the second alternative only
_OPERAND_FREQUENCY_WORDS = {"rarely", "sometimes", "occasionally", "often", "usually", "mostly", "seldom"}


def refine_endpoints(res: "Resources", attribute: str, relation: dict, text: str, bearer_texts: list[str]) -> dict:
    """Keep endpoint modifiers in the relation: "narrowly ovate", "pale yellow", "greenish red".

    The from-endpoint takes in up to two preceding words of its clause when they are degree cues
    or when the longer phrase still grounds under the relation's attribute; the to-endpoint keeps
    its own leading words.  Each endpoint phrase is then re-grounded as a whole (a more specific
    colour such as "pale yellow" replaces "yellow"), and a leading degree cue becomes the
    endpoint's E2 operand (``from_operand``/``to_operand``) with its degree qualifier.
    """

    from flopo2.annotation.operands import DEGREE_CUES, make_operand, parse_qualifier_cue

    rel = dict(relation)
    clause_start = max(text.rfind(c, 0, rel["from_start"]) for c in ",;.:(") + 1
    start = rel["from_start"]
    for _ in range(2):
        match = _PREVIOUS_WORD.search(text, clause_start, start)
        if match is None or match.end() != start:
            break
        word = match.group(1).lower()
        grounded = ground_value(res, text[match.start() : rel["from_end"]], bearer_texts)
        if word in DEGREE_CUES or (grounded and attribute in grounded[1]):
            start = match.start()
            continue
        break
    rel["from_start"], rel["from_text"] = start, text[start : rel["from_end"]]

    for side, index in (("from", 0), ("to", 1)):
        start, end = rel[f"{side}_start"], rel[f"{side}_end"]
        words = list(re.finditer(r"[A-Za-z][A-Za-z-]*", text[start:end]))
        cue_end = start
        for word in words:
            if word.group(0).lower() not in DEGREE_CUES and not (
                side == "to" and word.group(0).lower() in _OPERAND_FREQUENCY_WORDS
            ):
                break
            cue_end = start + word.end()
        core = text[cue_end:end].strip()
        other = rel["to_value" if side == "from" else "from_value"]
        grounded = ground_value(res, core, bearer_texts) if core else None
        if grounded and attribute in grounded[1] and grounded[0] != other:
            rel[f"{side}_value"] = grounded[0]
        if cue_end > start:
            parsed = parse_qualifier_cue(text[start:cue_end])
            rel[f"{side}_operand"] = make_operand(
                index, rel[f"{side}_value"], text, start, end,
                qualifier_start=start, qualifier_end=cue_end,
                degree_qualifier=parsed["degree_qualifier"],
                frequency_qualifier=parsed["frequency_qualifier"],
            )
    return rel


_CHAIN_CONNECTORS = re.compile(
    r"(\s+(?:tending\s+to(?:wards)?|grading\s+(?:in)?to|passing\s+into)\s+|\s*,?\s+or\s+|\s+to\s+|\s*,\s*|\s*/\s*)",
    re.IGNORECASE,
)
_SHAPE_TAIL = re.compile(r"\s+in\s+(?:shape|outline|form|section)\b", re.IGNORECASE)
# "linear-elongate", "elongate-linear": elongate repeats what the other shape word says.
_REDUNDANT_IN_COMPOUND = {"elongate", "elongated"}


def _compound_values(res: "Resources", phrase: str, bearer_texts: list[str]) -> list[dict] | None:
    """The values of one listed shape: a word ("narrowly ovate") or a botanical compound
    ("linear-lanceolate", between linear and lanceolate), as chain values ``{text, term}``."""

    from flopo2.annotation.operands import DEGREE_CUES

    words = phrase.split()
    while words and words[0].lower() in DEGREE_CUES:
        words.pop(0)
    core = " ".join(words)
    if not core:
        return None
    prefix = phrase[: len(phrase) - len(core)]
    if ground_value(res, core, bearer_texts):
        return [{"text": phrase, "term": core}]
    if "-" not in core or " " in core:
        return None
    parts = core.split("-")
    kept = [p for p in parts if p.lower() not in _REDUNDANT_IN_COMPOUND]
    if not kept or any(ground_value(res, p, bearer_texts) is None for p in kept):
        return None
    if len(kept) == 1:
        return [{"text": phrase, "term": kept[0]}]
    if len(kept) != len(parts):
        return None
    return [{"text": prefix + parts[0], "term": parts[0]}, *({"text": p, "term": p} for p in parts[1:])]


def chain_from_phrase(res: "Resources", phrase: str, bearer_texts: list[str]) -> dict | None:
    """Read a list of values with its connectors deterministically, compounds included:
    "ovate to elongate-linear" is ovate to linear; "linear-lanceolate to oblong-ovate" is the
    continuum linear - lanceolate - oblong - ovate.  A compound "X-Y" is between X and Y
    (botanical usage), a continuum.  Leading words that do not ground (the part: "pods linear
    to falcate") and trailing "in shape" are left out.  The answer has the shape of a cached
    LLM chain, for :func:`relations_from_chain`."""

    pieces = _CHAIN_CONNECTORS.split(_SHAPE_TAIL.sub("", phrase.strip(" .;:")))
    segments, connectors = pieces[0::2], pieces[1::2]
    for first in range(len(segments)):
        values: list[dict] = []
        links: list[dict] = []
        for i in range(first, len(segments)):
            segment = segments[i].strip()
            # The first value may follow the part ("pods linear"), the last may precede a noun
            # ("linear-lanceolate [segments]"): try the word windows, longest first.
            words = segment.split()
            n = len(words)
            windows = [(a, b) for size in range(n, 0, -1) for a in range(n - size + 1) for b in [a + size]
                       if (a == 0 or i == first) and (b == n or i == len(segments) - 1)]
            found = None
            for a, b in windows:
                found = _compound_values(res, " ".join(words[a:b]), bearer_texts)
                if found and (len(found) > 1 or first < len(segments) - 1):
                    break
                found = None
            if not found:
                values = []
                break
            if i > first:
                connector = connectors[i - 1]
                disjunctive = re.search(r"\bor\b|,|/", connector)
                links.append({"text": connector,
                              "interpretation": "taxon_level_alternatives" if disjunctive else "continuum"})
            values.append(found[0])
            for value in found[1:]:
                links.append({"text": "-", "interpretation": "continuum"})
                values.append(value)
        if len(values) >= 2:
            return {"values": values, "connectors": links, "model": ""}
    return None


def relations_from_chain(
    res: "Resources", answer: dict, text: str, start: int, end: int, po_id: str, bearer_texts: list[str]
) -> list[dict]:
    """Consecutive pairwise relations of a verified list of 3+ values ("white, pink or purple")."""

    from flopo2.annotation.qualitative import INTERPRETATIONS

    values = [v for v in answer.get("values") or [] if isinstance(v, dict)]
    connectors = [c for c in answer.get("connectors") or [] if isinstance(c, dict)]
    if not po_id or len(values) < 2 or len(connectors) != len(values) - 1:
        return []
    parts = []
    for index, value in enumerate(values):
        parts.append("(%s)" % re.escape(str(value.get("text") or "").strip()))
        if index < len(connectors):
            parts.append(r"(\s*%s\s*)" % re.escape(str(connectors[index].get("text") or "").strip()))
    match = re.compile("".join(parts), re.IGNORECASE).search(text, max(0, start - 80), min(len(text), end + 80))
    if match is None:
        return []
    grounded = []
    for value in values:
        hit = ground_value(res, str(value.get("term") or ""), bearer_texts) or ground_value(
            res, str(value.get("text") or ""), bearer_texts
        )
        if hit is None:
            return []
        grounded.append(hit)
    common = [a for a in grounded[0][1] if all(a in g[1] for g in grounded[1:])]
    if not common:
        return []
    out = []
    for index, connector in enumerate(connectors):
        interpretation = str(connector.get("interpretation") or "")
        left, right = grounded[index][0], grounded[index + 1][0]
        if interpretation not in INTERPRETATIONS or left == right:
            continue
        g_from, g_conn, g_to = 2 * index + 1, 2 * index + 2, 2 * index + 3
        if not match.group(g_conn).strip():
            continue  # two words run together in the source: no connector states the relation
        out.append({
            "pato_id": common[0],
            "relation": {
                "interpretation": interpretation,
                "from_value": left, "to_value": right,
                "from_text": match.group(g_from), "from_start": match.start(g_from), "from_end": match.end(g_from),
                "connector_text": match.group(g_conn), "connector_start": match.start(g_conn), "connector_end": match.end(g_conn),
                "to_text": match.group(g_to), "to_start": match.start(g_to), "to_end": match.end(g_to),
            },
            "llm": answer.get("model", "llm"),
            "chain": f"pair {index + 1} of {len(connectors)} in a list of {len(values)} values",
        })
    return out


def relation_from_llm(
    res: "Resources", answer: dict, text: str, start: int, end: int, po_id: str, bearer_texts: list[str]
) -> dict | None:
    """Verify an LLM-located relation: verbatim consecutive spans near the row, grounded terms."""

    from flopo2.annotation.qualitative import INTERPRETATIONS

    interpretation = str(answer.get("interpretation") or "")
    parts = [str(answer.get(k) or "").strip() for k in ("from_text", "connector_text", "to_text")]
    if interpretation not in INTERPRETATIONS or not all(parts) or not po_id:
        return None
    pattern = re.compile(
        r"(%s)(\s*%s\s*)(%s)" % tuple(re.escape(p) for p in parts), re.IGNORECASE
    )
    window_start, window_end = max(0, start - 80), min(len(text), end + 80)
    match = pattern.search(text, window_start, window_end)
    if match is None:
        return None
    left = ground_value(res, str(answer.get("from_term") or parts[0]), bearer_texts) or ground_value(res, parts[0], bearer_texts)
    right = ground_value(res, str(answer.get("to_term") or parts[2]), bearer_texts) or ground_value(res, parts[2], bearer_texts)
    if not match.group(2).strip() or not left or not right or left[0] == right[0]:
        return None
    common = [a for a in left[1] if a in right[1]]
    if not common:
        return None
    return {
        "pato_id": common[0],
        "relation": {
            "interpretation": interpretation,
            "from_value": left[0],
            "to_value": right[0],
            "from_text": match.group(1),
            "from_start": match.start(1),
            "from_end": match.end(1),
            "connector_text": match.group(2),
            "connector_start": match.start(2),
            "connector_end": match.end(2),
            "to_text": match.group(3),
            "to_start": match.start(3),
            "to_end": match.end(3),
        },
        "llm": answer.get("model", "llm"),
    }


def _mark_approximate(assertion: dict, word: str, text: str) -> None:
    """RELATED colour word: assertion-level 'approximately' with the word as its exact cue."""

    start = assertion.get("source_start") or 0
    end = assertion.get("source_end") or len(text)
    # Search the text itself: lower-casing can change its length ("İ"), which shifts every offset.
    pattern = re.compile(re.escape(word), re.IGNORECASE)
    found = pattern.search(text, start, end)  # a cue outside the statement is no evidence for it
    if found is None and word.lower().startswith("sub"):
        # the transcription gives the English word; the source may print it in its own language
        # ("ovaire subinfère" read as subinferior): the source's own sub- word is the cue
        found = re.search(r"\bsub-?\w+", text[start:end], re.IGNORECASE)
        if found is not None:
            found = re.compile(re.escape(found.group(0))).search(text, start, end)
    position = found.start() if found else -1
    if position < 0 or assertion.get("modality_start") is not None:
        return  # no locatable cue: keep the generalisation without an unsupported qualifier
    assertion["value_qualifier"] = "approximately"
    assertion["modality_text"] = found.group(0)
    assertion["modality_start"] = position
    assertion["modality_end"] = found.end()


def annotate_record(rec: dict, res: Resources) -> tuple[list[dict], list[Disposition]]:
    """Return the corpus segment rows (Arabic/English description and habitat) for one species."""

    if res.compound_habits or res.rereads or res.relations:
        rec = copy.deepcopy(rec)
    if res.compound_habits:
        merge_compound_habits(rec)
    if res.rereads:
        apply_rereads(rec, res.rereads)
    if res.relations:
        measurements_from_quality(rec)
        split_inline_alternatives(rec)
        # "5-merous", "3-seriate", "2-pinnate": a number of units that are not parts (docs/odp/26-28)
        review_patterns.unit_counts(rec, lambda name: bool(ground_bearer(res, {"entity_en": name, "po_label": name})[0]))
        normalize_counts(rec)
        counts_from_compounds(rec, res)
        indefinite_counts(rec, res)
    segments = [seg.to_row() for seg in ncvc_guide.iter_segments_from_records([rec])]
    for seg in segments:
        seg.update(
            {
                "source_statements": [],
                "term_mentions": [],
                "unresolved_spans": [],
                "assertions": [],
                "annotation_extension_iri": ANNOTATION_EXTENSION_IRI,
            }
        )
    en = next((s for s in segments if s["organ"] == "description" and s["language"] == "en"), None)
    ar = next((s for s in segments if s["organ"] == "description" and s["language"] == "ar"), None)
    page = int(rec["pdf_page"])
    page_prov = _page_provenance(rec)
    dispositions: list[Disposition] = []
    en_cursor = ar_cursor = 0
    used_starts: set[int] = set()
    used_spans: list[tuple[int, int]] = []
    pending: list[tuple[dict, Disposition]] = []

    # Spans of measurements ("7.5–10.5 mm long"): the words in them belong to the measurement, so
    # a bare quality word ("long" of "long terminal spikes") is not anchored inside one.  Those
    # whose phrase occurs exactly once are known before the loop (statements are not always
    # listed in printed order).
    unique_spans: dict[int, tuple[int, int]] = {}
    if en is not None:
        for index, phenotype in enumerate(rec.get("phenotypes") or []):
            if phenotype.get("value_low") is None and phenotype.get("value_high") is None:
                continue
            phrase = ncvc_guide._normalize(phenotype.get("source_en", ""))
            hits = _find_all(en["text"], phrase, casefold=False) if phrase else []
            if len(hits) == 1:
                unique_spans[index] = (hits[0], hits[0] + len(phrase))

    for index, phenotype in enumerate(rec.get("phenotypes") or []):
        row = {"pdf_page": page, "row": index, **phenotype}
        if phenotype.get("merged_into"):
            dispositions.append(Disposition(row, "merged", f"merged_into:{phenotype['merged_into']}"))
            continue
        grounding = ground_phenotype(res, phenotype)
        hold = _hold_for(res, page, phenotype)
        qualifiers = phenotype.get("qualifiers") or {}
        if en is None:
            dispositions.append(Disposition(row, "unanchored", "no_english_description"))
            continue
        text = en["text"]
        has_value = (
            phenotype.get("value_low") is not None or phenotype.get("value_high") is not None
        )
        # A measurement must be anchored on its printed numbers, never on a bare quality word.
        fallback = [] if has_value else _fallback_words(phenotype)
        located = locate_span(
            text,
            phenotype.get("source_en", ""),
            fallback,
            en_cursor,
            frozenset(used_starts),
            tuple(used_spans) + tuple(v for k, v in unique_spans.items() if k != index),
        )
        ar_statement, ar_cursor_next = _arabic_statement(
            ar, phenotype.get("source_ar", ""), ar_cursor
        )
        if ar_statement is not None:
            ar_cursor = ar_cursor_next
            if all(
                s["statement_id"] != ar_statement["statement_id"] for s in ar["source_statements"]
            ):
                ar["source_statements"].append(ar_statement)
        if located is None:
            row["hold_rule"] = hold.rule_id if hold else ""
            dispositions.append(
                Disposition(row, "unanchored", "source_span_not_found_in_description_en")
            )
            continue
        start, end, method = located
        en_cursor = start
        used_starts.add(start)
        if has_value:
            used_spans.append((start, end))
        span_text = text[start:end]

        reason = grounding.reason if grounding.kind == "unresolved" else ""
        unit_count = None
        if phenotype.get("unit_count") and not reason:
            # the number of whorl members, series, orders or turns stands beside the value it
            # chooses (docs/odp/26-merosity.md, 27, 28)
            read = phenotype["unit_count"]
            cues = [m for m in re.finditer(re.escape(read["cue_text"]), span_text)]
            if phenotype["unit_count_quality"] not in {grounding.pato_id, *grounding.value_terms}:
                reason = "unit_count_quality_not_grounded"
            elif len(cues) != 1:
                reason = "unit_count_cue_not_in_source_span"
            else:
                unit_count = {**read, "start": start + cues[0].start(), "end": start + cues[0].end()}
        elif phenotype.get("unit_count_unread") and reason:
            reason = phenotype["unit_count_unread"]  # "4-5-merous": no one value holds
        if reason == "missing_or_unsupported_bearer" and phenotype.get("count_entity") and (
            _POSITIONS.search(str(phenotype.get("count_container") or ""))
            or review_patterns.is_rate_container(str(phenotype.get("count_container") or ""))
        ):
            # "leaf blade with 3-10 lobes on each side": the lobes are those of the row's organ
            organ, part = str(phenotype["count_entity"]), str(phenotype.get("count_of") or "")
            if part == "teeth" and review_patterns.is_rate_container(str(phenotype.get("count_container") or "")):
                part = "tooth"  # "5-7 teeth per cm" of a leaf margin
            for name in dict.fromkeys((f"{organ} {part}", f"{organ.split()[0]} {part}")):
                if part and ground_bearer(res, {"entity_en": name, "po_label": name})[0]:
                    phenotype.update({"entity_en": name, "po_label": name})
                    grounding = ground_phenotype(res, phenotype)
                    reason = grounding.reason if grounding.kind == "unresolved" else ""
                    break
        towards = None
        ratio = None
        relational_gap = reason == "no_ontology_term_for_quality" or reason.startswith(
            "no_ontology_term:comparison or relation"
        )
        if relational_gap and grounding.po_id and res.relations and not has_value:
            ratio = self_ratio(phenotype, span_text)  # "2-3 times as long as wide"
            if ratio is not None:
                grounding = Grounding(
                    "assertion", po_id=grounding.po_id, pato_id=RATIO_QUALITY,
                    provenance=[*grounding.provenance,
                                f"ratio: {ratio['text']!r} -> {ratio['numerator']} to {ratio['denominator']}"],
                    normalization_status="proposed", rule_ids=list(grounding.rule_ids),
                )
                reason = ""
        if not reason and not has_value and res.relations and grounding.kind == "assertion" and ratio is None and (
            {grounding.pato_id, *grounding.value_terms} & RELATIONAL_VALUES
        ):
            # "stamens opposite the petals": the value has a term; the source names the other part
            towards = comparison(res, phenotype, text, start, end, grounding.po_id,
                                 only={"PATO_0000642"} if "FLOPO_0991129" in grounding.value_terms
                                 else {grounding.pato_id, *grounding.value_terms})
            if towards is not None:
                towards.pop("pato_id")
                grounding.provenance.append(towards.pop("provenance"))
        if relational_gap and reason and grounding.po_id and res.relations and not has_value:
            # "style slightly shorter than the corolla tube": a relational quality and its target
            towards = comparison(res, phenotype, text, start, end, grounding.po_id)
            if towards is not None:
                grounding = Grounding(
                    "assertion", po_id=grounding.po_id, pato_id=towards.pop("pato_id"),
                    provenance=[*grounding.provenance, towards.pop("provenance")],
                    normalization_status="proposed", rule_ids=list(grounding.rule_ids),
                )
                reason = ""
        counterpart = None
        if relational_gap and reason and grounding.po_id and res.relations and not has_value and not gates._has_real_disjunction(span_text):
            # "paler beneath", "the inner smaller": the second term is the same part at the
            # opposite place (docs/odp/25-comparison-with-an-implied-counterpart.md)
            counterpart = review_patterns.implied_counterpart(
                phenotype, span_text, grounding.po_id, lambda bearer, side: _side_class(res, bearer, side),
                flopo_position.positioned_parts(),
            )
            if counterpart is not None:
                grounding = Grounding(
                    "assertion", po_id=counterpart.get("po_id", grounding.po_id), pato_id=counterpart["pato_id"],
                    provenance=[*grounding.provenance, counterpart.pop("provenance")],
                    normalization_status="proposed", rule_ids=list(grounding.rule_ids),
                )
                reason = ""
        if reason in {"no_ontology_term_for_quality", "missing_or_unsupported_bearer"} and phenotype.get("reread_reason"):
            reason = phenotype["reread_reason"]
        container_po = ""
        position = count_word = None
        if not reason and phenotype.get("count_word"):
            # the word that states the count must stand in the statement
            words = INDEFINITE_AMOUNTS[phenotype["count_word"]["amount"]]
            found = re.search(
                r"(?<![\w])(?:" + "|".join(re.escape(w) for w in [phenotype["count_word"]["word"], *words]) + r")(?:-+\w+)?",
                span_text, re.IGNORECASE,
            )
            if found is None or re.search(r"\d", span_text):
                # no word for the count in the statement, or a number beside it ("few (4 or 5)")
                reason = "count_word_not_in_source_span"
            else:
                count_word = {"amount": phenotype["count_word"]["amount"], "count_text": found.group(0),
                              "start": start + found.start(), "end": start + found.end()}
        rate = review_patterns.count_rate(span_text) if (
            not reason and has_value and phenotype.get("count_of") and not phenotype.get("count_collection_size")) else None
        if rate is not None:
            # "5-7 teeth per cm", "glands 10-65 per sq. cm": the count is taken on a stated length
            # or area (docs/odp/29-count-per-unit.md); no phenotype class, as for a count at a place
            position = {"kind": rate["kind"], "position_text": rate["position_text"], "start": start + rate["cue_start"],
                        "end": start + rate["cue_end"], "per_value": rate["per_value"], "per_unit": rate["per_unit"]}
            landmark = ground_bearer(res, {"entity_en": rate["landmark"], "po_label": rate["landmark"]})[0] if rate["landmark"] else ""
            if landmark:
                position["landmark_term"] = landmark
            named = str(phenotype.get("count_container") or "")
            for organ in (str(phenotype.get("count_entity") or ""), "" if review_patterns.is_rate_container(named) else named):
                organ_po = ground_bearer(res, {"entity_en": organ, "po_label": organ})[0] if organ else ""
                if organ_po and organ_po != grounding.po_id:
                    container_po = organ_po
                    break
            grounding.provenance.append(
                f"count: on a stated {'area' if rate['kind'] == 'per_area' else 'length'} ({rate['position_text']!r} -> "
                f"{rate['kind']}, {rate['per_value']:g} {rate['per_unit']}); no phenotype class, the number is not that of the whole organ"
            )
        elif not reason and phenotype.get("count_container") and _POSITIONS.search(phenotype["count_container"]):
            # "1-3 fruits per leaf axil": the fruits are in the axil, not part of it. The count is
            # one per place of that kind (docs/odp/14-count-at-a-position.md).
            position = count_position(res, phenotype["count_container"], span_text, start) if has_value else None
            if position is None:
                reason = "count_per_position"
            else:
                organ = str(phenotype.get("count_entity") or "")
                organ_po = ground_bearer(res, {"entity_en": organ, "po_label": organ})[0] if organ else ""
                if organ_po and organ_po != grounding.po_id:
                    container_po = organ_po
                grounding.provenance.append(
                    f"count: at each place of a kind ({position['position_text']!r} -> {position['kind']}"
                    + (f", {position['landmark_term']}" if position.get("landmark_term") else "")
                    + "); no phenotype class, the number is not that of the whole organ"
                )
        if not reason and position is None and not phenotype.get("count_container") and grounding.pato_id == PATO_PRESENT:
            # "rooting at the nodes": the part is present at a place, by a reviewed rule
            # (docs/odp/22-part-present-at-a-place.md)
            place_rule = res.rule_for("quality", normalize_key(phenotype.get("quality_en")), [])
            if place_rule is not None and place_rule.kind == "entity_presence" and place_rule.container_id \
                    and place_rule.po_id == grounding.po_id:
                container_po = place_rule.container_id
                grounding.provenance.append(
                    f"presence: {grounding.po_id} at {container_po} (reviewed rule {place_rule.rule_id})"
                )
        if not reason and position is None and not phenotype.get("count_container") and not container_po:
            # "stipular colleter": a part with the whole it belongs to, by a reviewed rule
            for name in (phenotype.get("po_label"), phenotype.get("entity_en")):
                bearer_rule = res.rule_for("bearer", normalize_key(name), [])
                if bearer_rule is not None and bearer_rule.container_id and bearer_rule.po_id == grounding.po_id:
                    container_po = bearer_rule.container_id
                    grounding.provenance.append(
                        f"bearer: {normalize_key(name)!r} is part of {container_po} (reviewed rule {bearer_rule.rule_id})"
                    )
                    break
        if not reason and position is None and phenotype.get("count_container"):
            container = phenotype["count_container"]
            container_po, container_prov, _ = ground_bearer(res, {"entity_en": container, "po_label": container})
            if container_po:
                grounding.provenance.append(f"count: {phenotype.get('count_of')} part_of some {container}; {container_prov}")
            else:
                reason = "count_container_not_grounded"
        if not reason and phenotype.get("count_collection") and not phenotype.get("count_collection_size"):
            grounding.provenance.append(f"count: the number of {phenotype.get('count_of')} in each group (a collection)")
        if not reason and phenotype.get("count_collection_size"):
            grounding.provenance.append(
                f"count: pairs, a collection of exactly {phenotype['count_collection_size']} {phenotype.get('count_of')}"
            )
        alternatives = [a for a in qualifiers.get("alternatives") or [] if str(a).strip()]
        extremes = range_extremes(span_text, phenotype.get("value_low"), phenotype.get("value_high")) if has_value else None
        if extremes is not None:
            # the extreme is not an alternative value of the trait
            outside = {extremes["min_extreme"], extremes["max_extreme"]}
            alternatives = [a for a in alternatives
                            if _num(re.sub(r"[^\d.,]", "", str(a)).replace(",", ".") or None) not in outside]
        low = high = None
        source_unit = ""
        strict_low = strict_high = False
        unit = ncvc_guide._normalize(phenotype.get("unit"))
        if not reason and alternatives and res.relations:
            # Alternatives the transcriber listed although none of them is in the source sentence
            # ("white flowers" with alternative "pink" from another entry): the row states one value.
            left = max(text.rfind(c, 0, start) for c in ".;") + 1
            right = min([i for i in (text.find(c, end) for c in ".;") if i >= 0] or [len(text)])
            sentence = text[left:right].lower()
            if not any(str(a).strip().lower() in sentence for a in alternatives):
                grounding.provenance.append(
                    "alternatives: " + ", ".join(map(str, alternatives)) + " not in the source sentence; the row states one value"
                )
                alternatives = []
        optional = None
        if not reason and not grounding.value_terms and grounding.pato_id in {PATO_PRESENT, PATO_ABSENT} \
                and not phenotype.get("count_word") and position is None:
            # "with or without stipules", "pedicels absent or to 0.5 mm": present in some plants
            # only (docs/odp/23-optional-part.md)
            optional = review_patterns.optional_part(span_text)
            if optional is not None:
                alternatives = []
        lower_tail = has_value and review_patterns.lower_bound_tail(
            span_text, phenotype.get("value_low"), phenotype.get("value_high"))
        bound_tail = lower_tail or (has_value and review_patterns.maximum_at_least(
            span_text, phenotype.get("value_low"), phenotype.get("value_high")) is not None)
        disjunction_text = review_patterns.without_bound_tail(span_text) if bound_tail else span_text
        if not reason and alternatives:
            reason = "taxon_level_alternatives_or_continuum"
        if not reason and optional is None and gates._has_real_disjunction(disjunction_text):
            reason = "explicit_disjunction"
        nearly_so = None
        if not reason:
            # "4 or 5 leaves" is the range 4-5 only when the transcription has both numbers, and
            # "glabrous or nearly so" is approximate only for the value the words follow
            value_word = ncvc_guide._normalize(phenotype.get("quality_en"))
            nearly = gates.OR_NEARLY_SO.search(span_text)
            if nearly and not has_value and value_word and re.search(
                re.escape(value_word) + r"\W*$", span_text[:nearly.start()], re.IGNORECASE
            ):
                nearly_so = nearly.group(0).lstrip(", ")
            if optional is None and gates.unexplained_disjunction(
                disjunction_text, phenotype.get("value_low") if has_value else None,
                phenotype.get("value_high") if has_value else None, nearly_so or "",
            ):
                reason = "explicit_disjunction"
        context = bearer_whole = None
        stage_relation = "present_during"
        if not reason and str(qualifiers.get("stage") or "").strip():
            context = stage_context(
                res, str(qualifiers["stage"]), text, start, end,
                [phenotype.get("entity_en", ""), phenotype.get("po_label", ""), res.po_labels.get(grounding.po_id, "")],
            )
            if context is not None and context[0]["kind"] == "bearer_quality" and context[0]["target"] in {
                grounding.pato_id, *grounding.value_terms
            }:
                context = None  # the context word is the quality itself
            # "on both surfaces", "throughout", "when present": said of the bearer as a whole
            unscoped = context is not None and context[0]["kind"] == "unscoped"
            if unscoped:
                grounding.provenance.append(
                    f"context: {text[context[1]:context[2]]!r} restricts nothing: the statement holds of the bearer ({CONTEXT_WORDS})"
                )
                context = None
            scope_plan = None
            if context is not None and context[0]["kind"] in {"surface", "region"}:
                # any "or" between the statement and its place word, also "5 or 6" of another
                # statement: the span would run across it
                if container_po or grounding.pato_id == PATO_PRESENT or grounding.negate or gates.unexplained_disjunction(
                    text[min(start, context[1]):max(end, context[2])]
                ):
                    # a counted part has its container; "hairs present beneath" is another statement;
                    # "involute or expanded at the base": which alternative the cue belongs to is open
                    context = None
                else:
                    scope_plan, _why = plan_bearer_scope(
                        res, grounding.po_id, grounding.pato_id, list(grounding.value_terms),
                        has_value, context[0]["kind"], context[0]["target"],
                        text[context[1]:context[2]], context[1], context[2],
                    )
                    if scope_plan is None:
                        context = None
            if context is None and not container_po and not unscoped:
                bearer_whole = whole_context(res, str(qualifiers["stage"]), text, start, end, grounding.po_id)
            if context is None and bearer_whole is None and not unscoped:
                # "after anthesis", "before flowering" (docs/odp/24-before-or-after-a-stage.md)
                boundary = review_patterns.stage_boundary(res, str(qualifiers["stage"]), text, start, end)
                if boundary is not None:
                    context, stage_relation = boundary[:3], boundary[3]
            if context is None and bearer_whole is None and not unscoped:
                reason = "developmental_stage_context"
        if not reason and has_value:
            if unit not in LENGTH_UNITS and unit.lower() not in SI_CONVERSION and not is_supported_count(
                unit, grounding.pato_id
            ):
                reason = "count_or_non_length_measurement" if unit else "measurement_missing_unit"
            elif grounding.pato_id not in res.attribute_ids and not review_patterns.extent_quality(
                    grounding.pato_id, list(grounding.value_terms)):
                reason = "numeric_quality_not_pato_attribute"
            else:
                at_least = review_patterns.maximum_at_least(span_text, phenotype.get("value_low"), phenotype.get("value_high"))
                extent_of = review_patterns.extent_quality(grounding.pato_id, list(grounding.value_terms)) if (
                    grounding.value_terms or grounding.pato_id not in res.attribute_ids) else ""
                if lower_tail:
                    # "8 or more": the number is the lower bound, whichever slot the transcription used
                    number = phenotype.get("value_low") if phenotype.get("value_low") is not None else phenotype.get("value_high")
                    phenotype = {**phenotype, "value_low": number, "value_high": None}
                    extremes = None
                low, high, _bound, problem = (at_least["value"], at_least["value"], "single", "") if at_least else (
                    _num(phenotype["value_low"]), None, "lower", "") if lower_tail else normalize_bounds(
                    extremes["low"] if extremes else phenotype.get("value_low"),
                    extremes["high"] if extremes else phenotype.get("value_high"), span_text
                )
                reason = problem
                if not reason and low is None and high is None:
                    reason = "measurement_value_not_numeric"  # value_low "few", "many"
                strict_high = _bound == "upper" and bool(_STRICT_UPPER_RE.search(span_text))
                strict_low = _bound == "lower" and bool(_STRICT_LOWER_RE.search(span_text))
                if not reason and unit.lower() in SI_CONVERSION and unit not in LENGTH_UNITS:
                    si_unit, factor = SI_CONVERSION[unit.lower()]
                    stated = "-".join(f"{v:g}" for v in dict.fromkeys(x for x in (low, high) if x is not None))
                    low, high = to_si(low, factor), to_si(high, factor)
                    if extremes is not None:
                        extremes = {**extremes, "min_extreme": to_si(extremes["min_extreme"], factor),
                                    "max_extreme": to_si(extremes["max_extreme"], factor)}
                    converted = "-".join(f"{v:g}" for v in dict.fromkeys(x for x in (low, high) if x is not None))
                    grounding.provenance.append(
                        f"unit: {stated} {unit} in the source, converted to {converted} {si_unit} (x {factor:g})"
                    )
                    source_unit, unit = unit, si_unit
        if not has_value or reason:
            at_least, extent_of = None, ""
        if at_least is not None and extent_of:
            reason = "upper_bound_cue_not_supported"  # an open bound on an extent is not read
        negated = bool(qualifiers.get("negated")) and str(qualifiers.get("negated")).strip().lower() not in {
            "false", "0", "no", "none"
        }
        if optional is not None and not reason:
            # the part is neither stated present nor absent
            negated = False
            grounding.pato_id, grounding.negate = PATO_PRESENT, False
            grounding.provenance.append(
                f"presence: {optional['cue_text']!r} -> present in some plants of the taxon only; no phenotype class"
            )
        if not reason and grounding.negate:
            negated = True
            grounding.provenance.append("negation: the reviewed rule states the absence of the part")
        elif not reason and res.absence_as_negation and grounding.pato_id == PATO_ABSENT:
            # Atlas: one representation of absence, the OWL complement of "has part some E",
            # whether the source says "petals absent", "no petals" or "without petals".
            negated = not negated
            grounding.pato_id = PATO_PRESENT
            grounding.provenance.append("negation: 'absent' expressed as the complement of presence")
        elif not reason and negated and grounding.pato_id == PATO_ABSENT:
            negated = False
            grounding.provenance.append("negation: PATO absent already expresses the negation")
        if not reason and negated and not gates.NEGATION_EVIDENCE.search(span_text):
            reason = "negation_cue_not_in_source_span"
        if not reason and negated and grounding.pato_id == PATO_PRESENT and not grounding.value_terms:
            if grounding.negate:
                # "peduncle ebracteate", "stems leafless": the part is absent from the organ
                # described, which is not a statement about the other organs of the plant
                organ = ground_bearer(res, phenotype)[0]
                if organ and organ not in {grounding.po_id, WHOLE_PLANT} and not container_po and bearer_whole is None:
                    container_po = organ  # (a qualified whole already says where the part is absent)
                    grounding.provenance.append(f"negation: absent from {organ}, the organ described")
            else:
                reason = absence_scope_problem(span_text, [phenotype.get("entity_en"), phenotype.get("po_label")])

        relation = union = None
        extra_relations: list[dict] = []
        compound = reason == "no_ontology_term_for_quality" and "-" in str(phenotype.get("quality_en") or "")
        # a row read as a count word ("few-flowered") states presence: an "or" beside it joins
        # other qualities of the sentence, and the row stays unresolved
        if res.relations and not negated and not has_value and not str(phenotype.get("unit") or "").strip() \
                and not phenotype.get("count_word") \
                and (compound or reason in {"taxon_level_alternatives_or_continuum", "explicit_disjunction"}):
            relation = build_relation(res, phenotype, text, start, end, grounding.po_id)
            unreviewed_pair = ""
            if relation is not None and relation.get("unreviewed_pair"):
                unreviewed_pair, relation = relation["unreviewed_pair"], None
            answer = (res.llm_relations or {}).get((ncvc_guide._source_id(rec), index))
            bearer_texts = [phenotype.get("entity_en", ""), phenotype.get("po_label", "")]
            if relation is None:
                # Compounds and lists read deterministically ("ovate to elongate-linear").
                read = chain_from_phrase(res, text[start:end], bearer_texts)
                chained = relations_from_chain(res, read, text, start, end, grounding.po_id, bearer_texts) if read else []
                if chained:
                    relation, extra_relations = chained[0], chained[1:]
                    for extra in extra_relations:
                        extra["relation"] = refine_endpoints(res, extra["pato_id"], extra["relation"], text, bearer_texts)
            if relation is None and answer is not None:
                relation = relation_from_llm(res, answer, text, start, end, grounding.po_id, bearer_texts)
            chain = (res.llm_relation_chains or {}).get((ncvc_guide._source_id(rec), index))
            if relation is None and chain is not None:
                chained = relations_from_chain(res, chain, text, start, end, grounding.po_id, bearer_texts)
                if chained:
                    relation, extra_relations = chained[0], chained[1:]
                    for extra in extra_relations:
                        extra["relation"] = refine_endpoints(res, extra["pato_id"], extra["relation"], text, bearer_texts)
            if relation is not None:
                relation["relation"] = refine_endpoints(
                    res, relation["pato_id"], relation["relation"], text, bearer_texts
                )
            if relation is not None and grounding.kind == "assertion" and not compound:
                # "Erect, ascending or rarely procumbent perennial shrub": the list is that of the
                # rows "erect", "ascending" and "procumbent". The rows "perennial" and "shrub" share
                # the sentence, not the list: they keep their own quality, on their own word.
                own = {grounding.pato_id, *grounding.value_terms} - {""}
                word = ncvc_guide._normalize(phenotype.get("quality_en")).lower()
                listed, texts = set(), []
                for item in (relation, *extra_relations):
                    listed |= {item["relation"]["from_value"], item["relation"]["to_value"]}
                    texts += [item["relation"]["from_text"].lower(), item["relation"]["to_text"].lower()]
                if not own & listed and not any(word and (word in t or t in word) for t in texts):
                    relation, extra_relations = None, []
                    found = [m for m in re.finditer(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", text[start:end], re.IGNORECASE)] if word else []
                    if len(found) == 1:
                        start, end = start + found[0].start(), start + found[0].end()
                        span_text = text[start:end]
                        reason = ""
                        grounding.provenance.append(
                            "disjunction: the alternatives of the sentence are those of other rows; "
                            f"the statement is narrowed to {span_text!r}"
                        )
            if relation is not None:
                held_reason, reason = reason, ""
                rel = relation["relation"]
                start, end = min(start, rel["from_start"]), max(end, rel["to_end"])
                union = alternatives_as_union(relation, extra_relations)
                if union is None and relation.get("across"):
                    relation, reason = None, held_reason
                if union is not None:
                    start, end = min(start, union["start"]), max(end, union["end"])
                    grounding.provenance.append(
                        "disjunction: " + " or ".join(union["values"]) + " -> has_quality some (union of the values)"
                    )
                    relation, extra_relations = None, []
                span_text = text[start:end]
            elif unreviewed_pair:
                # two qualities under different attributes, not yet reviewed as alternatives
                reason = f"alternatives_across_attributes_unreviewed:{unreviewed_pair}"

        if reason:
            candidate = grounding.pato_id if grounding.pato_id in res.pato_catalog else ""
            unresolved = {
                "start": start,
                "end": end,
                "surface_form": span_text,
                "reason": reason,
                "candidate_pato_id": candidate,
                "extractor": EXTRACTOR,
                "transcribed_entity": ncvc_guide._normalize(phenotype.get("entity_en")),
                "transcribed_quality": ncvc_guide._normalize(phenotype.get("quality_en")),
            }
            if reason == "missing_or_unsupported_bearer":
                unresolved["pending_bearer"] = ncvc_guide._normalize(
                    phenotype.get("po_label") or phenotype.get("entity_en")
                )
            en["unresolved_spans"].append(unresolved)
            row.update(
                {
                    "po_id": grounding.po_id,
                    "pato_id": grounding.pato_id,
                    "flopo_class": grounding.flopo_class,
                    "hold_rule": hold.rule_id if hold else "",
                    "anchor_method": method,
                    "rules": "|".join(grounding.rule_ids),
                }
            )
            dispositions.append(Disposition(row, "unresolved", reason))
            continue

        assertion = _base_assertion(en["organ"])
        assertion.update(
            {
                "po_id": grounding.po_id,
                "pato_id": grounding.pato_id,
                "value_terms": list(grounding.value_terms),
                "source_text": span_text,
                "source_start": start,
                "source_end": end,
                "normalization_status": grounding.normalization_status,
                "raw_quality_text": ncvc_guide._normalize(phenotype.get("quality_en")),
            }
        )
        if ratio is not None:
            assertion.update({
                "value_low": ratio["low"], "value_high": ratio["high"], "unit": "ratio",
                "value_low_inclusive": ratio["low_inclusive"], "value_high_inclusive": ratio["high_inclusive"],
                "ratio_numerator": ratio["numerator"], "ratio_denominator": ratio["denominator"],
            })
        if has_value and at_least is not None:
            # the number bounds the largest plants from below; the record has no range
            assertion.update({"maximum_at_least": {
                "value": low, "unit": unit, "inclusive": at_least["inclusive"], "cue_text": at_least["cue_text"],
                "start": start + at_least["cue_start"], "end": start + at_least["cue_end"]}})
            grounding.provenance.append(
                f"value: {at_least['cue_text']!r} -> the maximum is at least {low:g} {unit}; no range, no phenotype class"
            )
        elif has_value and extent_of:
            # the number measures the state, not a dimension of the part: the class is that of the
            # state, the number stays in the record
            assertion["extent"] = {"quality": extent_of, "value_low": low, "value_high": high, "unit": unit}
            if strict_high:
                assertion["extent"]["value_high_inclusive"] = False
            if strict_low:
                assertion["extent"]["value_low_inclusive"] = False
            grounding.provenance.append(
                f"value: the extent of {extent_of} ({review_patterns.extent_qualities()[extent_of]['measures']})"
            )
        elif has_value:
            assertion.update({"value_low": low, "value_high": high, "unit": unit})
            if source_unit:
                assertion.update({"source_unit": source_unit, "unit_conversion_factor": SI_CONVERSION[source_unit.lower()][1]})
            if strict_high:
                assertion["value_high_inclusive"] = False
            if extremes is not None and low is not None and extremes["min_extreme"] is not None:
                assertion["value_min_extreme"] = extremes["min_extreme"]
            if extremes is not None and high is not None and extremes["max_extreme"] is not None:
                assertion["value_max_extreme"] = extremes["max_extreme"]
            if extremes is not None:
                grounding.provenance.append(
                    f"value: usual range and extremes read from {extremes['text']!r} (extremes in parentheses)"
                )
            if strict_low:
                assertion["value_low_inclusive"] = False
        if container_po:
            assertion["bearer_container"] = container_po
        if optional is not None:
            assertion["presence_variable"] = {
                "cue_text": optional["cue_text"], "start": start + optional["cue_start"], "end": start + optional["cue_end"]}
        if counterpart is not None and relation is None and union is None:
            # (a row whose own value is "oblong-ovate" keeps that reading; the "largest" beside it
            # belongs to another row)
            target = counterpart["towards"]
            target.update({"start": start + target["start"], "end": start + target["end"]})
            assertion["towards"] = target
            if counterpart.get("bearer_context_qualities"):
                assertion["bearer_context_qualities"] = counterpart["bearer_context_qualities"]
        if position is not None:
            assertion["count_position"] = position
        if unit_count is not None and union is not None:
            # "unbranched or branched 1 time": the number belongs to one alternative only, and
            # the record states the union, so the number is not kept
            grounding.provenance.append(
                f"value: {unit_count['cue_text']!r} belongs to one of the alternatives; the number is not kept"
            )
            unit_count = None
        if unit_count is not None:
            assertion["unit_count"] = unit_count
            grounding.provenance.append(
                f"value: {unit_count['cue_text']!r} -> {unit_count['value_low']:g}"
                + (f"-{unit_count['value_high']:g}" if unit_count["value_high"] != unit_count["value_low"] else "")
                + f" {unit_count['unit']}; the number chooses the value and stays in the record "
                  f"(docs/odp, pattern {review_patterns.unit_count_patterns()[unit_count['unit'].replace('row', 'series')]})"
            )
        if count_word is not None:
            assertion["count_word"] = count_word
            grounding.provenance.append(
                f"count: {count_word['count_text']!r} states no number: the part is present, "
                f"amount word {count_word['amount']!r} (docs/odp/13-indefinite-count.md)"
            )
        if phenotype.get("count_collection_size"):
            assertion["bearer_collection_size"] = int(phenotype["count_collection_size"])
        elif phenotype.get("count_collection"):
            assertion["bearer_collection"] = True
        if union is not None:
            assertion.update({"pato_id": union["pato_id"], "value_terms": union["values"], "value_operator": "one_of"})
            if union.get("operands"):
                assertion["value_operands"] = union["operands"]
            if union.get("across"):
                assertion["value_union_scope"] = "across_attributes"
        if relation is not None:
            assertion.update({"pato_id": relation["pato_id"], "value_terms": [],
                              "qualitative_value_relation": relation["relation"]})
            if relation.get("llm"):
                grounding.provenance.append(f"relation: endpoints located by {relation['llm']} (flopo2.ingest.llm_relations), verified verbatim and grounded")
            if relation.get("chain"):
                grounding.provenance.append(f"relation: {relation['chain']}")
            grounding.provenance.append(
                f"relation: {relation['relation']['interpretation']} "
                f"{relation['relation']['from_value']} -> {relation['relation']['to_value']} "
                f"(connector {relation['relation']['connector_text'].strip()!r})"
            )
        if negated:
            # "no petals" / "leafless": the part is absent; "no scent": the part lacks the quality.
            scope = "absence" if grounding.pato_id == PATO_PRESENT and not grounding.value_terms else "quality"
            assertion.update({"negated": True, "negation_scope": scope})
        bearer = _bearer_mention(text, start, end, phenotype)
        if bearer is not None:
            assertion.update(
                {
                    "raw_entity_text": text[bearer[0] : bearer[1]],
                    "bearer_start": bearer[0],
                    "bearer_end": bearer[1],
                }
            )
        cue = _modality(text, start, end, str(qualifiers.get("frequency") or ""))
        own_frequency = [
            o for o in [*(assertion.get("value_operands") or []),
                        *[(assertion.get("qualitative_value_relation") or {}).get(f"{side}_operand") or {}
                          for side in ("from", "to")]]
            if (o.get("frequency_qualifier") or "unspecified") != "unspecified"
        ]
        if cue is not None and own_frequency:
            cue = None  # "usually hairy or rarely glabrous": each alternative has its own frequency
        if cue is not None:
            assertion.update(
                {
                    "modality_text": cue[0],
                    "modality_start": cue[1],
                    "modality_end": cue[2],
                    "frequency_qualifier": FREQUENCY_ALIASES.get(cue[0].lower(), "unspecified"),
                }
            )
        if grounding.approximate:
            _mark_approximate(assertion, grounding.approximate, text)
        elif not has_value and union is None and relation is None:
            # "stem ± erect" transcribed as "erect": the cue stands before the value in the source
            value_word = ncvc_guide._normalize(phenotype.get("quality_en"))
            cue = value_word and re.search(
                "(" + _MORE_OR_LESS_CUE + r")\s*" + re.escape(value_word), span_text, re.IGNORECASE
            )
            if cue:
                _mark_approximate(assertion, cue.group(1), text)
                if assertion.get("value_qualifier") == "approximately":
                    grounding.provenance.append(f"quality: {cue.group(1)!r} before the value read as approximately")
            elif nearly_so:
                # "glabrous or nearly so": the value, approximately
                _mark_approximate(assertion, nearly_so, text)
                if assertion.get("value_qualifier") == "approximately":
                    grounding.provenance.append(f"quality: {nearly_so!r} after the value read as approximately")
        if towards is not None:
            approximate_cue = towards.pop("approximate", "")
            assertion["towards"] = towards
            if approximate_cue and not grounding.approximate:
                _mark_approximate(assertion, approximate_cue.split()[-1], text)
            begin, finish = min(start, towards["start"]), max(end, towards["end"])
            if assertion.get("source_start") is not None:
                assertion.update({"source_start": begin, "source_end": finish, "source_text": text[begin:finish]})
        if bearer_whole is not None:
            assertion["bearer_whole"] = bearer_whole
            grounding.provenance.append(
                f"context: {bearer_whole['whole_text']!r} -> part of {bearer_whole['whole_term']} "
                f"with {', '.join(bearer_whole['qualities'])}"
            )
        if context is not None:
            reading, cue_start, cue_end = context
            if reading["kind"] == "stage":
                assertion["developmental_stage_contexts"] = [{
                    "stage_term": reading["target"], "temporal_relation": stage_relation,
                    "stage_text": text[cue_start:cue_end], "start": cue_start, "end": cue_end,
                }]
            elif reading["kind"] in {"surface", "region"}:
                grounding.provenance.append(scope_plan.pop("provenance"))
                assertion.update(scope_plan)
                grounding.po_id = assertion["po_id"]
                if "pato_id" in scope_plan:
                    grounding.pato_id, grounding.value_terms = scope_plan["pato_id"], scope_plan["value_terms"]
                # the retained evidence covers the positional cue
                if assertion.get("source_start") is not None and assertion.get("source_end") is not None:
                    begin, finish = min(assertion["source_start"], cue_start), max(assertion["source_end"], cue_end)
                    assertion.update({"source_start": begin, "source_end": finish, "source_text": text[begin:finish]})
            elif reading["kind"] == "specimen_condition":
                assertion["specimen_condition"] = {
                    "condition": reading["target"], "condition_text": text[cue_start:cue_end],
                    "start": cue_start, "end": cue_end,
                }
            else:
                assertion["bearer_context_qualities"] = [reading["target"]]
            grounding.provenance.append(
                f"context: {text[cue_start:cue_end]!r} -> {reading['kind']} {reading['target']} "
                f"({reading['target_label']}; {CONTEXT_WORDS})"
            )
        elif not has_value and (dried := _DRIED_CUE.search(span_text)):
            # "drying black" without a stage qualifier in the transcription
            assertion["specimen_condition"] = {
                "condition": "dried", "condition_text": dried.group(0),
                "start": start + dried.start(), "end": start + dried.end(),
            }
            grounding.provenance.append(f"context: {dried.group(0)!r} -> specimen_condition dried (cue in the source span)")
        provenance = [page_prov.format(row=index), f"anchor: {method}", *grounding.provenance]
        if ar_statement is not None:
            provenance.append(
                f"source_ar: {ar_statement['statement_id']} description_ar"
                f"[{ar_statement['start']}:{ar_statement['end']}]"
            )
        elif phenotype.get("source_ar"):
            provenance.append("source_ar: not located verbatim in description_ar")
        if has_value and (low, high) != (
            _num(phenotype.get("value_low")),
            _num(phenotype.get("value_high")),
        ):
            provenance.append("value: single printed value normalized to low=high")
        if hold is not None:
            provenance.append(f"held: {hold.reason_code} ({hold.rule_id}: {hold.reason})")
            assertion["normalization_status"] = "proposed"
        assertion["mapping_provenance"] = provenance
        entity_label = _label(res, grounding.po_id)
        quality_label = _label(res, (grounding.value_terms or [grounding.pato_id])[0])
        if relation is not None:
            rel = relation["relation"]
            quality_label = f"{_label(res, rel['from_value'])} {rel['connector_text'].strip()} {_label(res, rel['to_value'])}"
        comp_reasons = [f"ncvc_hold:{hold.reason_code}"] if hold else []
        if method == "quality_word_partial":
            comp_reasons.append("anchor_partial_quality_word")
        assertion["composition"] = {
            "status": "review" if comp_reasons else "accept",
            "confidence": 0.5 if comp_reasons else 1.0,
            "reasons": comp_reasons,
            "entity_label": entity_label,
            "quality_label": quality_label,
            "clause": span_text,
        }
        en["assertions"].append(assertion)
        row.update(
            {
                "po_id": grounding.po_id,
                "pato_id": grounding.pato_id,
                "value_terms": "|".join(grounding.value_terms),
                "hold_rule": hold.rule_id if hold else "",
                "anchor_method": method,
                "rules": "|".join(grounding.rule_ids),
            }
        )
        disposition = Disposition(
            row, "held" if hold else "pending", hold.reason_code if hold else ""
        )
        pending.append((assertion, disposition))
        dispositions.append(disposition)
        for extra in extra_relations:
            # Further pairs of a 3+ value list: same statement, one relation each.
            rel = extra["relation"]
            other = copy.deepcopy(assertion)
            other.update({"pato_id": extra["pato_id"], "qualitative_value_relation": rel,
                          "source_start": min(start, rel["from_start"]), "source_end": max(end, rel["to_end"])})
            other["source_text"] = text[other["source_start"] : other["source_end"]]
            if any(((rel.get(f"{side}_operand") or {}).get("frequency_qualifier") or "unspecified") != "unspecified"
                   for side in ("from", "to")):
                # "erect, ascending or rarely procumbent": this pair states its own frequency
                # (and the cue copied from the first pair, "purplish" as approximately purple,
                # is not a cue of this pair: "purplish, pink, or sometimes white")
                other.update({"frequency_qualifier": "unspecified", "value_qualifier": "exact", "modality_text": "",
                              "modality_start": None, "modality_end": None})
            other["mapping_provenance"] = [
                *[p for p in assertion["mapping_provenance"] if not p.startswith("relation:")],
                *([f"relation: endpoints located by {extra['llm']} (flopo2.ingest.llm_relations), verified verbatim and grounded"]
                  if extra.get("llm") else []),
                f"relation: {extra['chain']}",
                f"relation: {rel['interpretation']} {rel['from_value']} -> {rel['to_value']} (connector {rel['connector_text'].strip()!r})",
            ]
            other["composition"] = {**assertion["composition"], "clause": other["source_text"],
                                    "quality_label": f"{_label(res, rel['from_value'])} {rel['connector_text'].strip()} {_label(res, rel['to_value'])}"}
            en["assertions"].append(other)
            pending.append((other, disposition))

    if en is not None and en["assertions"]:
        gated = gates.gate_segment(
            en,
            res.combos,
            res.eq_registry,
            res.signature_registry,
            res.attribute_ids,
            pato_catalog_ids=res.pato_catalog,
            flopo_catalog_ids=res.flopo_catalog,
            po_catalog_ids=res.po_catalog,
        )
        en.clear()
        en.update(gated)
        for (_old, disposition), assertion in zip(pending, en["assertions"], strict=True):
            hold_code = disposition.reason
            gate = assertion["gate"]
            if hold_code:
                gate["reasons"] = [*gate["reasons"], f"ncvc_hold:{hold_code}"]
                if gate["status"] == "accepted":
                    gate["status"] = "review"
            if assertion.get(
                "frequency_qualifier", "unspecified"
            ) != "unspecified" and not assertion.get("modality_text"):
                assertion["frequency_qualifier"] = "unspecified"
            if not assertion.get("qualitative_value_relation") and not assertion.get("specimen_condition") and not assertion.get("count_position") \
                    and not assertion.get("maximum_at_least") and not assertion.get("presence_variable"):
                # "leaves alternate", "sepals connate": the axis or the whorl has the quality
                # (docs/odp/16-quality-of-a-whole-towards-its-parts.md)
                whole = carrier_rules.carrier_for(assertion)
                if whole is not None:
                    assertion["carrier"] = whole
                ovary_position.apply(assertion)            # "ovary 1/2 inferior" is half-inferior
                ensure_annotation_class_iri(assertion)
            disposition.assertion = assertion
            if not hold_code:
                disposition.status = gate["status"]
                disposition.reason = ";".join(gate["reasons"])
    return segments, dispositions


# ---------------------------------------------------------------------------------------------
# Side tables
# ---------------------------------------------------------------------------------------------

GROWTH_FIELDS = [
    "source_id",
    "pdf_page",
    "taxon",
    "taxon_family",
    "table",
    "trait",
    "value_en",
    "value_ar",
    "low",
    "high",
    "unit",
    "bound_type",
    "months",
    "ontology_hint",
    "note",
]
TRAIT_UNITS = {"soil_salinity_ppm": "ppm", "temperature_c": "°C", "elevation_m": "m"}
TRAIT_HINTS = {
    "flowering": "TO:0002616 flowering time; PO:0007616 flowering stage (season/month context)",
    "growth_rate": "PATO:0001492 growth rate (whole plant)",
    "drought": "TO:0000276 drought tolerance",
    "waterlogging": "TO:0000114 flooding related trait / TO:0000524 submergence tolerance",
    "soil_salinity_ppm": "TO:0006001 salt tolerance; PATO:0085001 salinity (of the soil, ENVO context)",
    "temperature_c": "PATO:0000146 temperature (environmental tolerance range); TO:0000259 heat tolerance",
    "frost": "TO:0000303 cold tolerance (nearest; no frost-specific TO term in ont/trait.obo)",
    "elevation_m": "PATO:0001687 elevation (occurrence context, not a phenotype)",
    "planting_time": "cultivation practice (no ontology target)",
}


def iter_growth_rows(records: Iterable[dict]) -> Iterable[dict]:
    for rec in records:
        base = {
            "source_id": ncvc_guide._source_id(rec),
            "pdf_page": int(rec["pdf_page"]),
            "taxon": ncvc_guide.taxon_from_record(rec).name_string,
            "taxon_family": ncvc_guide._normalize(rec.get("family")),
        }
        for table in ("growth_adaptation", "cultivation"):
            for trait, cell in sorted((rec.get(table) or {}).items()):
                if not isinstance(cell, dict):
                    continue
                value_en = ncvc_guide._normalize(cell.get("en"))
                note = ""
                low = high = None
                bound = "categorical"
                if "low" in cell or "high" in cell:
                    low, high, bound, problem = normalize_bounds(
                        cell.get("low"),
                        cell.get("high"),
                        value_en + " " + str(cell.get("ar") or ""),
                    )
                    if problem:
                        note = "explicit comparator (strict/open bound)"
                    if (low, high) != (_num(cell.get("low")), _num(cell.get("high"))):
                        note = "single printed value normalized to low=high"
                    if bound == "none":
                        bound = "unparsed"
                yield {
                    **base,
                    "table": table,
                    "trait": trait,
                    "value_en": value_en,
                    "value_ar": ncvc_guide._normalize(cell.get("ar")),
                    "low": "" if low is None else low,
                    "high": "" if high is None else high,
                    "unit": TRAIT_UNITS.get(trait, ""),
                    "bound_type": bound,
                    "months": "|".join(str(m) for m in cell.get("months") or []),
                    "ontology_hint": TRAIT_HINTS.get(trait, ""),
                    "note": note,
                }


def _read_optional_tsv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def join_distribution(
    rows: list[dict], gazetteer: list[dict], taxa: list[dict]
) -> tuple[list[dict], list[str]]:
    """Left-join optional gazetteer (by Arabic or English place name) and taxa (by page/name)."""

    extra_fields: list[str] = []
    gaz_index: dict[str, dict] = {}
    if gazetteer:
        gaz_keys = [
            k
            for k in ("verbatim_ar", "name_ar", "locality_verbatim_ar", "name_en", "locality_name")
            if k in gazetteer[0]
        ]
        for g in gazetteer:
            for key in gaz_keys:
                value = ncvc_guide._normalize(g.get(key))
                if value:
                    gaz_index.setdefault(value.lower(), g)
        extra_fields += [f"gaz_{k}" for k in gazetteer[0]]
    taxa_index: dict[str, dict] = {}
    if taxa:
        for t in taxa:
            for key in ("source_id", "pdf_page", "scientific_name", "taxon"):
                value = ncvc_guide._normalize(t.get(key))
                if value:
                    taxa_index.setdefault(f"{key}={value.lower()}", t)
        extra_fields += [f"taxa_{k}" for k in taxa[0]]
    out = []
    for row in rows:
        row = dict(row)
        if gazetteer:
            hit = None
            for value in (row.get("verbatim_ar"), row.get("locality_name")):
                value = ncvc_guide._normalize(value).lower()
                if value and value in gaz_index:
                    hit = gaz_index[value]
                    break
            for k in gazetteer[0]:
                row[f"gaz_{k}"] = (hit or {}).get(k, "")
        if taxa:
            page = row["source_id"].rsplit("page-", 1)[-1].lstrip("0")
            hit = (
                taxa_index.get(f"source_id={row['source_id'].lower()}")
                or taxa_index.get(f"pdf_page={page}")
                or taxa_index.get(f"scientific_name={row['taxon'].lower()}")
            )
            for k in taxa[0]:
                row[f"taxa_{k}"] = (hit or {}).get(k, "")
        out.append(row)
    return out, extra_fields


TAXA_FIELDS = [
    "source_id",
    "pdf_page",
    "printed_pages",
    "scientific_name",
    "authority",
    "name_as_printed",
    "family",
    "family_ar",
    "arabic_names",
    "synonyms",
    "abundance_en",
    "native_range_en",
    "ksa_regions_all",
    "data_quality_flags",
]


def iter_taxa_rows(records: Iterable[dict], holds: list[HoldRule]) -> Iterable[dict]:
    for rec in records:
        page = int(rec["pdf_page"])
        flags = [h for h in holds if h.pdf_page == page]
        synonyms = rec.get("synonyms") or []
        if any(h.action == "drop_synonyms" for h in flags):
            synonyms = []
        yield {
            "source_id": ncvc_guide._source_id(rec),
            "pdf_page": page,
            "printed_pages": "|".join(str(p) for p in rec.get("printed_pages") or []),
            "scientific_name": ncvc_guide._normalize(rec.get("scientific_name")),
            "authority": ncvc_guide._normalize(rec.get("authority")),
            "name_as_printed": ncvc_guide._normalize(rec.get("name_as_printed")),
            "family": ncvc_guide._normalize(rec.get("family")),
            "family_ar": ncvc_guide._normalize(rec.get("family_ar")),
            "arabic_names": "|".join(rec.get("arabic_names") or []),
            "synonyms": "|".join(ncvc_guide._normalize(s) for s in synonyms),
            "abundance_en": ncvc_guide._normalize(rec.get("abundance_en")),
            "native_range_en": ncvc_guide._normalize(rec.get("native_range_en")),
            "ksa_regions_all": bool(rec.get("ksa_regions_all")),
            "data_quality_flags": "|".join(f"{h.rule_id}:{h.reason_code}" for h in flags),
        }


DISPOSITION_FIELDS = [
    "source_id",
    "pdf_page",
    "taxon",
    "row",
    "status",
    "reason",
    "entity_en",
    "quality_en",
    "po_label",
    "pato_label",
    "po_id",
    "pato_id",
    "value_terms",
    "flopo_class",
    "flopo_signature",
    "flopo_iri",
    "po_pato_status",
    "hold_rule",
    "rules",
    "anchor_method",
    "source_en",
    "reread_from",
]


def holds_from_taxa(taxa: list[dict], existing: list[HoldRule]) -> list[HoldRule]:
    """Hold every phenotype of a page the taxon review marked ``unreliable_description``."""

    covered = {h.pdf_page for h in existing if h.action == "hold_all"}
    out = []
    for row in taxa:
        page = ncvc_guide._normalize(row.get("pdf_page"))
        if row.get("reliability") != "unreliable_description" or not page.isdigit():
            continue
        if int(page) in covered:
            continue
        out.append(
            HoldRule(
                rule_id=f"T{int(page):03d}",
                pdf_page=int(page),
                action="hold_all",
                entity_regex="",
                quality_regex="",
                source_regex="",
                reason_code="description_unreliable_taxa_review",
                reason=ncvc_guide._normalize(row.get("notes"))[:200],
                evidence="taxa.tsv reliability=unreliable_description",
            )
        )
    return out


def join_taxa(rows: list[dict], taxa: list[dict]) -> tuple[list[dict], list[str]]:
    """Attach the taxon-review columns (accepted name/family, WFO/POWO id) by PDF page."""

    if not taxa:
        return rows, []
    by_page = {ncvc_guide._normalize(t.get("pdf_page")): t for t in taxa}
    fields = [f"taxa_{k}" for k in taxa[0] if k != "pdf_page"]
    out = []
    for row in rows:
        hit = by_page.get(str(row["pdf_page"]), {})
        out.append({**row, **{f"taxa_{k}": hit.get(k, "") for k in taxa[0] if k != "pdf_page"}})
    return out, fields


def _novel_candidates(dispositions: list[Disposition], res: Resources) -> list[dict]:
    groups: dict[str, dict] = {}
    for d in dispositions:
        a = d.assertion
        if a is None:
            continue
        gate = a["gate"]
        if gate["po_pato_status"] != "novel" or gate["flopo_status"] != "new_class_candidate":
            continue
        signature = gate["flopo_signature"]
        g = groups.setdefault(
            signature,
            {
                "signature": signature,
                "po_id": a["po_id"],
                "pato_id": a["pato_id"],
                "count": 0,
                "taxa": set(),
                "examples": [],
                "held": 0,
                "numeric": 0,
            },
        )
        g["count"] += 1
        g["taxa"].add(d.row.get("taxon", ""))
        g["held"] += d.status == "held"
        g["numeric"] += a.get("value_low") is not None or a.get("value_high") is not None
        if len(g["examples"]) < 3:
            g["examples"].append(
                f"{d.row.get('taxon', '')} (p{d.row['pdf_page']}): {a['source_text']}"
            )
    out = []
    for g in sorted(groups.values(), key=lambda g: (-g["count"], g["signature"])):
        quality = g["signature"].rsplit("|", 1)[-1]
        out.append(
            {
                "signature": g["signature"],
                "po_id": g["po_id"],
                "po_label": _label(res, g["po_id"]),
                "quality_id": quality,
                "quality_label": _label(res, quality),
                "proposed_label": f"{_label(res, g['po_id'])} {_label(res, quality)}".strip(),
                "pato_is_attribute": g["pato_id"] in res.attribute_ids,
                "count": g["count"],
                "taxon_count": len(g["taxa"]),
                "held_count": g["held"],
                "numeric_count": g["numeric"],
                "example_1": g["examples"][0] if g["examples"] else "",
                "example_2": g["examples"][1] if len(g["examples"]) > 1 else "",
                "example_3": g["examples"][2] if len(g["examples"]) > 2 else "",
                "review_status": "pending",
            }
        )
    return out


def _write_tsv(path: Path, fields: list[str], rows: Iterable[dict]) -> int:
    return ncvc_guide._write_tsv(path, fields, rows)


# ---------------------------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------------------------


def page_coverage(raw: Path, first: int = 15, last: int = 317) -> dict[str, Any]:
    pages: Counter[int] = Counter()
    dividers: list[int] = []
    files = sorted(raw.glob("*.jsonl")) if raw.is_dir() else [raw]
    for file in files:
        with file.open(encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rec = json.loads(line)
                    pages[int(rec.get("pdf_page", 0))] += 1
                    if rec.get("non_species_page"):
                        dividers.append(int(rec["pdf_page"]))
    expected = set(range(first, last + 1))
    return {
        "expected": f"{first}-{last}",
        "present": len(expected & set(pages)),
        "missing": sorted(expected - set(pages)),
        "duplicates": sorted(p for p, n in pages.items() if n > 1),
        "non_species_pages": sorted(dividers),
    }


def colour_backbone_migrator():
    from flopo2.verify.gates import load_signature_registry
    from flopo2.verify.migrate_colour_backbone import REGISTRY, Migrator, load_rules

    return Migrator(load_rules(live_equivalents=True), load_signature_registry(REGISTRY))


def run(
    corpus_dir: Path,
    out_dir: Path | None = None,
    res: Resources | None = None,
    catalog_paths: dict[str, Path] | None = None,
    extra_rules: Iterable[Path] = (),
    override_rules: Iterable[Path] = (),
    atlas: bool = False,
) -> dict[str, Any]:
    """Build every derived artifact, validate the corpus JSONL, and write ``REPORT.md``.

    ``catalog_paths`` (``po_lexicon``/``pato_lexicon``/``flopo_registry``) must match ``res``
    when custom resources are supplied; the defaults are the repository config tables.
    """
    raw = corpus_dir / "raw"
    out_dir = out_dir or corpus_dir / "derived"
    out_dir.mkdir(parents=True, exist_ok=True)
    if res is None:
        res = load_resources()
        # Optional extra rule tables (the Saudi Flora atlas adds the Collenette and LLM-proposed
        # rules); they apply after this guide's reviewed rules.
        res.rules = merge_rules(res.rules, extra_rules, override_rules)
        if atlas:
            enable_atlas_options(res)
    records = list(ncvc_guide.iter_records(raw))
    # FLOPO's EQ classes use the ISCC-NBS colour backbone: write colour values on it, so the
    # gate's FLOPO lookup and every downstream signature match the live registry.
    colour_migrator = colour_backbone_migrator()
    gazetteer = _read_optional_tsv(corpus_dir / "gazetteer.tsv")
    taxa_extra = _read_optional_tsv(corpus_dir / "taxa.tsv")
    res.holds = [*res.holds, *holds_from_taxa(taxa_extra, res.holds)]
    all_dispositions: list[Disposition] = []
    whole_plant_rows: list[dict] = []
    counts: Counter[str] = Counter()
    with (out_dir / "ncvc-saudi-annotated.jsonl").open("w", encoding="utf-8") as fh:
        for rec in records:
            segments, dispositions = annotate_record(rec, res)
            taxon = ncvc_guide.taxon_from_record(rec).name_string
            source_id = ncvc_guide._source_id(rec)
            for d in dispositions:
                d.row.update({"taxon": taxon, "source_id": source_id})
                if d.row.get("flopo_class"):
                    whole_plant_rows.append(
                        {
                            "source_id": source_id,
                            "pdf_page": d.row["pdf_page"],
                            "taxon": taxon,
                            "taxon_family": ncvc_guide._normalize(rec.get("family")),
                            "flopo_class": d.row["flopo_class"],
                            "flopo_label": res.flopo_labels.get(d.row["flopo_class"], ""),
                            "quality_en": d.row.get("quality_en", ""),
                            "source_en": d.row.get("source_en", ""),
                            "rule": d.row.get("rules", ""),
                            "hold_rule": d.row.get("hold_rule", ""),
                        }
                    )
            all_dispositions.extend(dispositions)
            for seg in segments:
                colour_migrator.migrate_record(seg)
                counts["segments"] += 1
                counts[f"segments_{seg['language']}"] += 1
                counts["source_statements"] += len(seg["source_statements"])
                counts["unresolved_spans"] += len(seg["unresolved_spans"])
                fh.write(json.dumps(seg, ensure_ascii=False) + "\n")

    disposition_rows = []
    for d in all_dispositions:
        a = d.assertion or {}
        gate = a.get("gate") or {}
        disposition_rows.append(
            {
                **{k: d.row.get(k, "") for k in DISPOSITION_FIELDS},
                "status": d.status,
                "reason": d.reason,
                "value_terms": "|".join(a.get("value_terms") or []) or d.row.get("value_terms", ""),
                "flopo_signature": gate.get("flopo_signature", ""),
                "flopo_iri": gate.get("flopo_iri", ""),
                "po_pato_status": gate.get("po_pato_status", ""),
            }
        )
    _write_tsv(
        out_dir / "ncvc-saudi-phenotype-dispositions.tsv", DISPOSITION_FIELDS, disposition_rows
    )
    whole_fields = [
        "source_id",
        "pdf_page",
        "taxon",
        "taxon_family",
        "flopo_class",
        "flopo_label",
        "quality_en",
        "source_en",
        "rule",
        "hold_rule",
    ]
    _write_tsv(out_dir / "ncvc-saudi-whole-plant-classes.tsv", whole_fields, whole_plant_rows)
    novel = _novel_candidates(all_dispositions, res)
    novel_fields = list(novel[0]) if novel else ["signature"]
    _write_tsv(out_dir / "ncvc-saudi-novel-eq-candidates.tsv", novel_fields, novel)

    distribution = list(ncvc_guide.iter_distribution_rows(records))
    distribution, extra = join_distribution(distribution, gazetteer, taxa_extra)
    _write_tsv(
        out_dir / "ncvc-saudi-distribution.tsv",
        ncvc_guide.DISTRIBUTION_FIELDS + extra,
        distribution,
    )
    growth = list(iter_growth_rows(records))
    _write_tsv(out_dir / "ncvc-saudi-growth-traits.tsv", GROWTH_FIELDS, growth)
    taxa_rows = list(iter_taxa_rows(records, res.holds))
    taxa_rows, taxa_fields = join_taxa(taxa_rows, taxa_extra)
    _write_tsv(out_dir / "ncvc-saudi-taxa.tsv", TAXA_FIELDS + taxa_fields, taxa_rows)

    status_counts = Counter(d.status for d in all_dispositions)
    reason_counts = Counter(
        d.reason for d in all_dispositions if d.status in {"unresolved", "unanchored", "held"}
    )
    assertions = [d.assertion for d in all_dispositions if d.assertion is not None]
    region_counts = Counter(r["iso_3166_2"] for r in distribution if r["level"] == "region")
    hold_rule_hits = Counter(
        d.row.get("hold_rule") for d in all_dispositions if d.row.get("hold_rule")
    )
    summary = {
        "species_records": len(records),
        "distinct_taxa": len({ncvc_guide.taxon_from_record(r).name_string for r in records}),
        "page_coverage": page_coverage(raw),
        **dict(counts),
        "phenotype_rows": len(all_dispositions),
        "dispositions": dict(sorted(status_counts.items())),
        "assertions": len(assertions),
        "assertions_linked_to_existing_flopo": sum(
            1 for a in assertions if a["gate"]["flopo_status"] == "existing"
        ),
        "assertions_novel_pair": sum(
            1 for a in assertions if a["gate"]["po_pato_status"] == "novel"
        ),
        "novel_eq_candidates": len(novel),
        "whole_plant_class_rows": len(whole_plant_rows),
        "reasons": dict(reason_counts.most_common()),
        "hold_rule_hits": dict(sorted(hold_rule_hits.items())),
        "hold_rules_without_hits": sorted(
            h.rule_id
            for h in res.holds
            if h.action in {"hold", "hold_all"} and h.rule_id not in hold_rule_hits
        ),
        "distribution_rows": len(distribution),
        "region_taxon_counts": dict(sorted(region_counts.items())),
        "distribution_joined": {"gazetteer": bool(gazetteer), "taxa": bool(taxa_extra)},
        "growth_trait_rows": len(growth),
        "assertions_by_gate": dict(
            sorted(Counter(a["gate"]["status"] for a in assertions).items())
        ),
        "assertions_by_normalization": dict(
            sorted(Counter(a["normalization_status"] for a in assertions).items())
        ),
        "assertions_via_reviewed_rules": sum(
            1 for d in all_dispositions if d.assertion is not None and d.row.get("rules")
        ),
        "whole_plant_classes": dict(
            Counter(r["flopo_label"] for r in whole_plant_rows).most_common()
        ),
        "locality_rows": sum(1 for r in distribution if r["level"] == "locality"),
        "locality_rows_with_region": sum(
            1 for r in distribution if r["level"] == "locality" and r["iso_3166_2"]
        ),
        "taxa_without_region": sorted(
            ncvc_guide._source_id(r)
            for r in records
            if not r.get("ksa_regions") and not r.get("ksa_regions_all")
        ),
        "taxa_family_corrections": sum(
            1
            for t in taxa_rows
            if t.get("taxa_accepted_family") and t["taxa_accepted_family"] != t["family"]
        ),
        "duplicate_taxa": sorted(
            name
            for name, n in Counter(
                ncvc_guide.taxon_from_record(r).name_string for r in records
            ).items()
            if n > 1
        ),
    }
    validation = validate_jsonl(
        out_dir / "ncvc-saudi-annotated.jsonl",
        stage="gated",
        require_annotation_class=True,
        strict_source_statements=True,
        **(catalog_paths or {}),
    )
    (out_dir / "validation.json").write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    summary["validation"] = {
        k: validation[k] for k in ("errors", "errors_by_code", "gate_statuses", "ok")
    }
    write_report(out_dir / "REPORT.md", summary, novel)
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return summary


def _table(headers: list[str], rows: Iterable[Iterable[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for row in rows:
        lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |")
    return "\n".join(lines)


def write_report(path: Path, summary: dict[str, Any], novel: list[dict]) -> None:
    cov = summary["page_coverage"]
    disp = summary["dispositions"]
    gate = summary["assertions_by_gate"]
    held = disp.get("held", 0)
    region_rows = [
        (code, ncvc_guide.SAUDI_REGIONS[code], n)
        for code, n in sorted(summary["region_taxon_counts"].items())
    ]
    reasons = list(summary["reasons"].items())
    val = summary["validation"]
    text = f"""# NCVC Saudi native-plants guide: FLOPO annotation corpus

Generated by `flopo2.ingest.ncvc_annotate` (deterministic; rerun with
`.venv/bin/python -m flopo2.ingest.ncvc_annotate local-corpora/saudi-ncvc-guide`). All numbers
below are recomputed on every run from `raw/*.jsonl`; see `summary.json` for the full breakdown.

## Coverage

* PDF pages {cov["expected"]}: {cov["present"]} present, missing {cov["missing"] or "none"},
  duplicated {cov["duplicates"] or "none"}; non-species divider pages {cov["non_species_pages"]}.
* Species records: {summary["species_records"]} ({summary["distinct_taxa"]} distinct names;
  printed twice: {", ".join(summary["duplicate_taxa"]) or "none"}).
* Segments: {summary["segments"]} ({summary["segments_en"]} English, {summary["segments_ar"]}
  Arabic; description and habitat per language). Source statements: {summary["source_statements"]}
  (English assertion evidence plus Arabic `source_ar` spans on the Arabic description segment).

## Outputs (`derived/`)

| File | Content |
|---|---|
| `ncvc-saudi-annotated.jsonl` | corpus records (stage-22 wire format): segments, `source_statements`, gated `assertions` with FAC class IRIs, `unresolved_spans` |
| `ncvc-saudi-phenotype-dispositions.tsv` | every transcribed phenotype row with its status, reason, grounding, rule and hold IDs |
| `ncvc-saudi-whole-plant-classes.tsv` | taxon to existing FLOPO whole-plant class (life span/growth form) that has no EQ signature |
| `ncvc-saudi-novel-eq-candidates.tsv` | novel PO+PATO pairs (pair, count, examples); candidates only, nothing minted |
| `ncvc-saudi-distribution.tsv` | taxon occurrence by ISO 3166-2 region and named locality (+ joined `taxa.tsv`/`gazetteer.tsv` columns when present) |
| `ncvc-saudi-growth-traits.tsv` | growth/ecological-adaptation and cultivation table cells per taxon (long format) |
| `ncvc-saudi-taxa.tsv` | taxon list with synonyms (dropped where flagged), data-quality flags, joined taxon review |
| `validation.json`, `summary.json` | data-model validation report and run summary |

## Phenotype statements

Transcribed rows: {summary["phenotype_rows"]}.

{_table(["disposition", "rows"], sorted(disp.items()))}

* Assertions (PO/FLOPO bearer + PATO quality or FLOPO value, anchored by exact offsets in
  `description_en`): **{summary["assertions"]}**; gate {gate}. Linked to an existing FLOPO EQ class (any gate
  status): **{summary["assertions_linked_to_existing_flopo"]}**. Novel PO+PATO pair (gate
  `po_pato_novel`, review): {summary["assertions_novel_pair"]}. Normalized through reviewed
  rules (`flopo2/ingest/ncvc_normalization.tsv`): {summary["assertions_via_reviewed_rules"]}.
* Held for data quality (`flopo2/ingest/ncvc_data_quality_holds.tsv` and `taxa.tsv`
  `unreliable_description`): {held} assertions stay in the corpus with composition/gate `review`,
  gate reason `ncvc_hold:<code>` and a `held:` mapping-provenance entry. The schema's
  `NormalizationStatus` enum has no `held` value, so they carry `normalization_status: proposed`.
  Rule hits: {summary["hold_rule_hits"]}; rules matching no anchored row:
  {summary["hold_rules_without_hits"] or "none"}.
* Unresolved spans (verbatim, first-class audit evidence, never asserted): {disp.get("unresolved", 0)};
  unanchored rows (no locatable English span; kept only in the dispositions TSV):
  {disp.get("unanchored", 0)}.

Top unresolved/held reasons:

{_table(["reason", "rows"], reasons[:20])}

### Habit, life span, fruit and inflorescence types

The transcription's rows without a PATO label were normalized with the reviewed table
`flopo2/ingest/ncvc_normalization.tsv` (every rule cites its evidence; no identifiers minted):

* Life span and growth form map to existing FLOPO whole-plant classes (`whole plant perennial`,
  `annual`, `biennial`, `arborescent` = tree, `frutescent` = shrub, `lianescent` = climber,
  `shoot axis suffruticose` = subshrub). These classes have registry signature `OTHER` (no EQ
  definition), so they cannot be EQ assertions; they are recorded as unresolved spans with reason
  `flopo_phenotype_class_without_eq_signature` and listed per taxon in
  `ncvc-saudi-whole-plant-classes.tsv`: {summary["whole_plant_classes"]}.
* `evergreen`/`deciduous`/`semi-deciduous` map to PATO `evergreen (plant)`, `deciduous (plant)`
  (whole plant) or `deciduous (generic)` (caducous organs); `herb` to PATO `herbaceous`
  (existing FLOPO `whole plant herbaceous`); `woody` to PATO `ligneous`; `bisexual` to PATO
  `hermaphrodite`.
* Fruit types (capsule, legume/pod, drupe, berry, achene, follicle, nut/nutlet, silique,
  mericarp, schizocarp, samara) and inflorescence types (raceme/racemose, spike, umbel, panicle,
  cyme, corymb, capitulum) are entities: PO fruit/inflorescence class + PATO `present`.
  `petiolate` leaves become PO `petiole` + `present`.
* No ontology counterpart (held as unresolved): dioecious/monoecious/unisexual, axillary,
  solitary, subsessile, leaf-opposed, winged (non-fruit), counts such as many-flowered.

## Novel PO+PATO pair candidates

{len(novel)} distinct novel pairs (checked against `config/valid_combinations.tsv`; the gate marks
them `po_pato_novel`, and `flopo2.verify.novel_combinations` can build the curator sheet from the
annotated JSONL). They remain assertions carrying their EQ signature. Top 25:

{_table(["signature", "label", "count", "taxa", "example"], [(r["signature"], r["proposed_label"], r["count"], r["taxon_count"], r["example_1"]) for r in novel[:25]])}

## Geography

The trait data model has no place for taxon occurrence: `SeasonContext.geographic_context`
qualifies a season, not a taxon, and segments carry only `taxon`/`source_id`. Distribution is
therefore a separate table, `ncvc-saudi-distribution.tsv` ({summary["distribution_rows"]} rows;
{summary["locality_rows"]} locality rows, {summary["locality_rows_with_region"]} with a region
code). Joined inputs: gazetteer.tsv = {summary["distribution_joined"]["gazetteer"]},
taxa.tsv = {summary["distribution_joined"]["taxa"]} (accepted names, WFO/POWO IDs, family
corrections: {summary["taxa_family_corrections"]} taxa whose accepted family differs from the
printed one). Taxa with no administrative region stated: {len(summary["taxa_without_region"])}.

{_table(["ISO 3166-2", "region", "taxa"], region_rows)}

## Growth and cultivation traits

`ncvc-saudi-growth-traits.tsv` ({summary["growth_trait_rows"]} rows) keeps flowering months,
growth rate, drought/waterlogging/frost tolerance, soil salinity (ppm), temperature (°C),
elevation (m), propagation, planting time, irrigation, fertilization, care, toxicity, pests and
stresses. These are ecological or horticultural traits, not PATO phenotypes of a plant part, and
are not asserted in the corpus. Single printed values stored only as an upper bound become
low = high; explicit comparators (*less than*, *up to*, *>*) keep an open bound.

Possible ontology targets (column `ontology_hint`): flowering months as TO:0002616 *flowering
time* or a PO:0007616 *flowering stage* context with month bounds (the model's `SeasonContext`
already supports month ranges); drought TO:0000276, salinity TO:0006001 (with PATO:0085001
*salinity* for the soil value), frost TO:0000303 *cold tolerance* (nearest), waterlogging
TO:0000114 / TO:0000524, heat TO:0000259, growth rate PATO:0001492. Elevation (PATO:0001687) is
occurrence context, not a trait.

## Validation

`python -m flopo2.verify.data_model derived/ncvc-saudi-annotated.jsonl --stage gated
--strict-source-statements --require-annotation-class`: errors = {val["errors"]}, ok =
{val["ok"]}, gate statuses {val["gate_statuses"]}.

## Open issues

* `held` is not a schema `NormalizationStatus`; holds are expressed through composition/gate
  `review`, `ncvc_hold:` gate reasons and `held:` provenance. Adding the enum value would make
  them first-class.
* Whole-plant life span and growth-form classes (perennial, tree, shrub, climber) have no EQ
  definitions in FLOPO, so {summary["whole_plant_class_rows"]} habit statements live only as
  unresolved spans plus the side table.
* Sexual system (dioecious, monoecious, unisexual) and position terms (axillary, solitary,
  subsessile) have no PATO/FLOPO term in the lexicon.
* Alternatives (`X or Y`, `X to Y`) are held as unresolved rather than converted into
  `one_of` or qualitative relations; a follow-up could reuse `recover_llm_one_of_expressions`
  or the qualitative-relation recovery.
* Counts (numbers of flowers, seeds, leaflets) are not representable as length measurements.
* The bearer `leaf` grounds to PO:0025034 (exact label), while much of the existing corpus uses
  PO:0009025 *vascular leaf*; some "novel" leaf pairs exist in FLOPO under vascular leaf.
* Taxon occurrence has no slot in the trait schema (see Geography).
* The English text is a literal translation; offsets anchor the translation, and the Arabic
  evidence is linked only through `source_ar` statements on the Arabic segment.
"""
    path.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("corpus_dir", type=Path, help="local-corpora/saudi-ncvc-guide")
    ap.add_argument("-o", "--out-dir", type=Path, default=None)
    ap.add_argument("--extra-rules", type=Path, nargs="*", default=[],
                    help="rule tables applied after the reviewed NCVC rules")
    ap.add_argument("--override-rules", type=Path, nargs="*", default=[],
                    help="reviewed rule tables that replace NCVC rules for the same word")
    ap.add_argument("--atlas", action="store_true",
                    help="colour phrases on the ISCC-NBS backbone; alternatives as qualitative relations")
    args = ap.parse_args(argv)
    summary = run(args.corpus_dir, args.out_dir, extra_rules=args.extra_rules,
                  override_rules=args.override_rules, atlas=args.atlas)
    json.dump(summary, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
