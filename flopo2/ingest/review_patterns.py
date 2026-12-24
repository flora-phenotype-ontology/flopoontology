"""Readings of the annotation patterns 19 to 29 (docs/odp), added after the second-model review
of 23 November 2026 (19 to 25) and after its last 204 batches, 24 December 2026 (26 to 29).

Each function reads one construction from a transcribed row and its source span and returns the
slot of the annotation record, or ``None`` when the construction is not there. The annotator
(:mod:`flopo2.ingest.ncvc_annotate`) calls them at the place where it would otherwise leave the
statement unresolved.

* 19 ``maximum_at_least``: "to more than 1.5 m", "to at least 6 cm", "up to 4 cm long or longer"
* 20 ``extent``: "exserted 5-6 mm", "fused for 1.2 cm", "decurrent 3-20 mm"
* 21 a growth-form noun ("Lianas", "Vines") is a rule to a habit value: no code here
* 22 a part present at a place ("rooting at the nodes") is a presence rule with a place: the
  annotator reads the place from the rule
* 23 ``presence_variable``: "with or without stipules", "lenticellate or not", "pedicels absent or to 0.5 mm"
* 24 a stage boundary: "after anthesis", "before flowering", "by flowering"
* 25 ``towards`` with an implied counterpart: "paler beneath", "the inner smaller"
* 26 ``unit_count`` of members per whorl: "flowers 5-merous", "4(-5)-mères"
* 27 ``unit_count`` of series or rows: "involucre 3-seriate", "in 2 rows"
* 28 ``unit_count`` of orders or turns: "leaves 2-pinnate", "branched 3 times", "twisted twice"
* 29 a count per unit of length or area: "5-7 teeth per cm", "glands 10-65 per sq. cm"
"""

from __future__ import annotations

import csv
import re
from functools import lru_cache
from pathlib import Path

EXTENT_QUALITIES = Path("config/extent_qualities.tsv")
UNIT_COUNT_VALUES = Path("config/unit_count_values.tsv")

# 19 ---------------------------------------------------------------------------------------------
_COMPARATIVE = r"(?:more|longer|taller|higher|larger|wider|broader|greater|thicker|bigger)"
_MAXIMUM_AT_LEAST = re.compile(
    r"\b(?P<to>(?:up\s+)?to|reaching|attaining|jusqu['’]?\s*[aà]|hasta)\s+"
    r"(?P<cue>more\s+than|over|at\s+least|above|plus\s+de|m[aá]s\s+de)\b"
    r"|(?P<tail>\bor\s+" + _COMPARATIVE + r"\b|\band\s+more\b|\bou\s+plus\b|\bo\s+m[aá]s\b)",
    re.IGNORECASE,
)
_RARE = re.compile(r"\b(?:rarely|seldom|never|not|scarcely|hardly|occasionally|sometimes)\b", re.IGNORECASE)


def _numbers(low, high) -> set | None:
    """The numbers of a row; ``None`` when a slot holds a word (Qwen writes "width", "lanceolate")."""

    try:
        return {float(v) for v in (low, high) if v is not None and v != ""}
    except (TypeError, ValueError):
        return None


def maximum_at_least(span_text: str, low, high) -> dict | None:
    """"to more than 1.5 m": the largest plants are larger than the number, and how large is not
    said. ``{value, inclusive, cue_text, cue_start, cue_end}`` (offsets within the span); ``None``
    when the span has no such cue, a range, or a word that makes the bound a rare case."""

    numbers = _numbers(low, high)
    if numbers is None:
        return None
    if len(numbers) != 1 or _RARE.search(span_text):
        return None
    found = _MAXIMUM_AT_LEAST.search(span_text)
    if found is None:
        return None
    if found.group("tail"):
        # "up to 4 cm long or longer" bounds the maximum; "8 or more sporangia" is a lower bound
        # on every plant (pattern 02, :func:`lower_bound_tail`)
        if not re.search(r"\b(?:to|reaching|attaining|jusqu['’]?\s*[aà]|hasta)\b[^\d]*\d", span_text[:found.start()], re.IGNORECASE):
            return None
        inclusive = True
    else:
        inclusive = bool(re.fullmatch(r"at\s+least", found.group("cue"), re.IGNORECASE))
    return {"value": numbers.pop(), "inclusive": inclusive, "cue_text": found.group(0),
            "cue_start": found.start(), "cue_end": found.end()}


def lower_bound_tail(span_text: str, low, high) -> bool:
    """"8 or more sporangia", "1 m or more in diameter": one number with "or more" after it and no
    "to" before it is a lower bound (pattern 02)."""

    numbers = _numbers(low, high)
    if numbers is None:
        return False
    found = _MAXIMUM_AT_LEAST.search(span_text)
    return bool(len(numbers) == 1 and found and found.group("tail") and not _RARE.search(span_text)
                and re.search(r"\d", span_text[:found.start()]) and maximum_at_least(span_text, low, high) is None)


def without_bound_tail(span_text: str) -> str:
    """The span without "or longer", for the checks that look for alternatives."""

    from flopo2.verify.gates import BOUND_TAIL

    return BOUND_TAIL.sub(" ", span_text)


# 20 ---------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def extent_qualities(path: Path = EXTENT_QUALITIES) -> dict[str, dict]:
    """``{quality class: row}`` of the states and relations whose extent a flora measures."""

    with path.open(encoding="utf-8", newline="") as handle:
        return {row["quality"]: row for row in csv.DictReader(handle, delimiter="\t")}


def extent_quality(pato_id: str, value_terms: list[str]) -> str:
    """The class of the row that may carry an extent, or ``""``."""

    known = extent_qualities()
    return next((term for term in [*value_terms, pato_id] if term in known), "")


# 23 ---------------------------------------------------------------------------------------------
_OPTIONAL = re.compile(
    r"\bwith\s+or\s+without\b|\bpresent\s+or\s+(?:absent|lacking|wanting|missing|not)\b"
    r"|\b(?:absent|lacking|wanting|missing|none|0)\s+or\b|\bor\s+(?:absent|lacking|wanting|missing|none|not|0)\b"
    r"|\bsometimes\s+(?:absent|lacking|wanting|missing)\b|\bavec\s+ou\s+sans\b|\bcon\s+o\s+sin\b",
    re.IGNORECASE,
)


def optional_part(span_text: str) -> dict | None:
    """"with or without stipules", "lenticellate or not", "pedicels absent or to 0.5 mm": the
    part is there in some plants of the taxon and not in others. ``{cue_text, cue_start,
    cue_end}`` (offsets within the span) or ``None``."""

    found = _OPTIONAL.search(span_text)
    if found is None or len(_OPTIONAL.findall(span_text)) != 1:
        return None
    return {"cue_text": found.group(0), "cue_start": found.start(), "cue_end": found.end()}


# 24 ---------------------------------------------------------------------------------------------
_BOUNDARY = re.compile(
    r"^(?P<word>after|following|since|post|apr[eè]s|despu[eé]s\s+de"
    r"|before|prior\s+to|until|avant|antes\s+de"
    r"|by)\s+(?:the\s+)?(?P<stage>.+)$",
    re.IGNORECASE,
)
_RELATION = {"after": "present_after", "following": "present_after", "since": "present_after",
             "post": "present_after", "après": "present_after", "apres": "present_after",
             "before": "present_before", "prior to": "present_before", "until": "present_before",
             "avant": "present_before", "antes de": "present_before", "by": "present_during"}


def stage_boundary(res, word: str, text: str, start: int, end: int):
    """"after anthesis", "before flowering", "by flowering": ``(reading, cue_start, cue_end,
    relation)`` when the words after the preposition have a reviewed reading as a stage and the
    phrase stands once in the clause; else ``None``. "by flowering" says that the state is
    reached no later than the stage, so it holds during it."""

    match = _BOUNDARY.match(" ".join(str(word).split()))
    if match is None:
        return None
    key = " ".join(match.group("word").lower().split())
    relation = _RELATION.get(key) or ("present_after" if key.startswith("desp") else None)
    if relation is None:
        return None
    stage = match.group("stage").strip().lower()
    words = getattr(res, "context_words", None) or {}
    reading = None
    for candidate in (stage, f"at {stage}", f"in {stage}", f"when {stage}"):
        reading = next((r for r in words.get(candidate, []) if r["kind"] == "stage"), None)
        if reading is not None:
            break
    if reading is None:
        return None
    left = max(text.rfind(c, 0, start) for c in ".;") + 1
    right = min([i for i in (text.find(c, end) for c in ".;") if i >= 0] or [len(text)])
    phrase = r"\s+".join(re.escape(part) for part in str(word).split())
    found = list(re.finditer(r"(?<![\w-])" + phrase + r"(?![\w-])", text[left:right], re.IGNORECASE))
    if len(found) != 1:
        return None
    return reading, left + found[0].start(), left + found[0].end(), relation


# 25 ---------------------------------------------------------------------------------------------
# comparative word -> quality; the colour words have no relational class in PATO and take the
# value they compare by ("paler": low saturation, with the other side as the second term)
IMPLIED_COMPARISONS = {
    "shorter": "PATO_0000574", "longer": "PATO_0000573", "longest": "PATO_0000573", "shortest": "PATO_0000574",
    "broader": "PATO_0000600", "wider": "PATO_0000600", "narrower": "PATO_0000599",
    "larger": "PATO_0000586", "bigger": "PATO_0000586", "largest": "PATO_0000586",
    "smaller": "PATO_0000587", "smallest": "PATO_0000587",
    "thicker": "PATO_0000591", "thinner": "PATO_0000592",
    "paler": "PATO_0000328", "lighter": "PATO_0000665", "darker": "PATO_0000327",
}
# position word -> (kind, own key); the counterpart is the opposite key of the same kind
_SIDES = {"abaxial": "adaxial", "adaxial": "abaxial"}
_SIDE_WORDS = {
    "beneath": "abaxial", "below": "abaxial", "underneath": "abaxial", "abaxially": "abaxial",
    "abaxial": "abaxial", "lower surface": "abaxial", "lower side": "abaxial", "underside": "abaxial",
    "above": "adaxial", "adaxially": "adaxial", "adaxial": "adaxial", "upper surface": "adaxial",
    "upper side": "adaxial",
}
_SERIES = {"FLOPO_0991378": "FLOPO_0991379", "FLOPO_0991379": "FLOPO_0991378",   # inner / outer
           "FLOPO_0991376": "FLOPO_0991377", "FLOPO_0991377": "FLOPO_0991376",   # upper / lower
           "FLOPO_0991002": "FLOPO_0991117", "FLOPO_0991117": "FLOPO_0991002"}   # basal / cauline
_SERIES_WORDS = {
    "inner": "FLOPO_0991378", "outer": "FLOPO_0991379", "upper": "FLOPO_0991376", "lower": "FLOPO_0991377",
    "uppermost": "FLOPO_0991376", "lowermost": "FLOPO_0991377", "lowest": "FLOPO_0991377",
    "basal": "FLOPO_0991002", "radical": "FLOPO_0991002", "cauline": "FLOPO_0991117", "stem": "FLOPO_0991117",
}
_WORD = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, IMPLIED_COMPARISONS), key=len, reverse=True)) + r")(?![\w-])",
                   re.IGNORECASE)
_SIDE = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, _SIDE_WORDS), key=len, reverse=True)) + r")(?![\w-])",
                   re.IGNORECASE)
_SERIES_RE = re.compile(r"(?<![\w])(" + "|".join(sorted(map(re.escape, _SERIES_WORDS), key=len, reverse=True)) + r")(?![\w])",
                        re.IGNORECASE)
_THAN_OTHER = re.compile(r"\bthan\s+(?:the\s+)?(" + "|".join(map(re.escape, _SERIES_WORDS)) + r")\b(?!\s+[a-z])",
                         re.IGNORECASE)


def implied_counterpart(phenotype: dict, span_text: str, bearer: str, surface_class, positioned) -> dict | None:
    """"paler beneath", "the inner smaller", "narrower than the upper": a comparison whose second
    term is the same part at the opposite place.

    ``surface_class(bearer, side)`` gives the class of a side of the bearer or ``""``;
    ``positioned`` is the table of named positioned parts ``{(part, position): (class, label)}``.
    Returns the updates of the record: ``pato_id``, optionally ``po_id`` or
    ``bearer_context_qualities``, and ``towards`` (with ``implied: True`` and, where the second
    term has no class of its own, ``counterpart_position``). Offsets are within the span.
    """

    quality = " ".join(str(phenotype.get("quality_en") or "").lower().split())
    word = _WORD.search(span_text) or _WORD.search(quality)
    if word is None or len({m.group(1).lower() for m in _WORD.finditer(span_text)}) > 1:
        return None
    if re.search(r"\b(?:not|no|never|nor)\s+" + re.escape(word.group(1)), span_text, re.IGNORECASE):
        return None
    pato = IMPLIED_COMPARISONS[word.group(1).lower()]
    cue = _SIDE.search(span_text)
    if cue is not None and len(_SIDE.findall(span_text)) == 1:
        own = _SIDE_WORDS[cue.group(1).lower()]
        own_class, other_class = surface_class(bearer, own), surface_class(bearer, _SIDES[own])
        if own_class and other_class and own_class != other_class:
            return {"pato_id": pato, "po_id": own_class, "outer_bearer": bearer,
                    "towards": {"target_term": other_class, "target_text": cue.group(0), "start": cue.start(),
                                "end": cue.end(), "comparison_text": word.group(1), "implied": True},
                    "provenance": f"relation: {word.group(1)!r} {cue.group(0)!r} -> {pato} of the {own} side "
                                  f"({own_class}) towards the {_SIDES[own]} side ({other_class})"}
        return None
    than = _THAN_OTHER.search(span_text)
    if than is not None:
        other, cue = _SERIES_WORDS[than.group(1).lower()], than
        own = _SERIES[other]
    else:
        found = list(_SERIES_RE.finditer(span_text))
        if len(found) != 1:
            return None
        cue = found[0]
        own = _SERIES_WORDS[cue.group(1).lower()]
        other = _SERIES[own]
    out = {"pato_id": pato}
    own_named, other_named = positioned.get((bearer, own)), positioned.get((bearer, other))
    target = {"target_text": cue.group(0), "start": cue.start(), "end": cue.end(),
              "comparison_text": word.group(1), "implied": True}
    if own_named and other_named:
        out["po_id"], target["target_term"] = own_named[0], other_named[0]
        out["outer_bearer"] = bearer
    else:
        out["bearer_context_qualities"] = [own]
        target.update({"target_term": bearer, "counterpart_position": other})
    out["towards"] = target
    out["provenance"] = (f"relation: {word.group(1)!r} with {cue.group(0)!r} -> {pato}, the part at {own} "
                         f"towards the same part at {other}")
    return out


# 26, 27, 28 -------------------------------------------------------------------------------------
# A number of units that are not parts of the bearer: members of each whorl, series or rows,
# orders of division, turns. The number chooses the value class (config/unit_count_values.tsv)
# and is kept beside it in the record.
_N = r"\d+(?:[.,]\d+)?"
_DASH = r"\s*(?:--|-|–|—|−)\s*"
# "5", "4-5", "(4-)5", "5(-7)", "(3-)4-5(-6)", "5(6)"
_UNIT_RANGE = (
    rf"(?<![\w.,()–—−-])(?:\(\s*(?P<min>{_N}){_DASH}?\)\s*)?(?P<low>{_N})(?:{_DASH}(?P<high>{_N}))?"
    rf"(?:\s*\(\s*(?:-|–|—|−)?\s*(?P<max>{_N})\s*\))?"
)
_TIMES_WORDS = {"once": 1.0, "twice": 2.0, "thrice": 3.0}
_STATE_WORDS = {
    "pinnate": "pinnate", "pinnately compound": "pinnate", "penné": "pinnate", "pennée": "pinnate",
    "pennés": "pinnate", "pennées": "pinnate", "pinnado": "pinnate", "pinnada": "pinnate",
    "pinnados": "pinnate", "pinnadas": "pinnate",
    "pinnatifid": "pinnatifid", "pinnatisect": "pinnatisect",
    "branched": "branched", "branching": "branched", "ramified": "branched", "ramifié": "branched",
    "ramifiée": "branched", "ramifiés": "branched", "ramifiées": "branched", "ramificado": "branched",
    "ramificada": "branched", "ramificados": "branched", "ramificadas": "branched",
    "dichotomous": "dichotomous", "dichotomously branched": "dichotomous", "dichotomously forked": "dichotomous",
    "dichotomously divided": "dichotomous", "forked": "dichotomous", "dichotomique": "dichotomous",
    "dichotomiques": "dichotomous",
    "twisted": "twisted", "coiled": "coiled",
}
_STATE = "(?P<state>" + "|".join(sorted(map(re.escape, _STATE_WORDS), key=len, reverse=True)) + ")"
# "2-pinnate" is an order of division; "2-branched" is two branches
_COMPOUND_STATE = "(?P<state>" + "|".join(sorted((re.escape(w) for w, s in _STATE_WORDS.items() if s.startswith("pinnat")),
                                                  key=len, reverse=True)) + ")"
_TIMES = r"(?:times|time|×|x|fois|veces|vez)"
_UNIT_COUNT_CUES = [
    # 26 merosity: "5-merous", "4(-5)-mères", "5-meras"
    ("member_per_whorl", "merous", re.compile(
        _UNIT_RANGE + r"\s*-?\s*(?:merous|m[eè]res?|m[eé]r[oa]s?)(?![\w-])", re.IGNORECASE)),
    # 27 series: "3-seriate", "5-6-sérié", "2-seriadas"; "in 2 rows", "en 3 séries"
    ("series", "seriate", re.compile(
        _UNIT_RANGE + r"\s*-?\s*(?:seriate|s[eé]ri[eé]e?s?|seriad[oa]s?)(?![\w-])", re.IGNORECASE)),
    ("series", "seriate", re.compile(
        r"(?<![\w-])(?:in|en|sur)\s+" + _UNIT_RANGE
        + r"\s+(?P<word>rows?|series|s[eé]ries?|rang[eé]es?|rangs?|hileras?|filas?)(?![\w-])", re.IGNORECASE)),
    # 28 orders of division: "2-3-pinnate", "3 times pinnate", "2-3 fois ramifiées", "branched 3 times"
    ("order", "", re.compile(_UNIT_RANGE + r"\s*-\s*" + _COMPOUND_STATE + r"(?![\w-])", re.IGNORECASE)),
    ("order", "", re.compile(
        r"(?:" + _UNIT_RANGE + r"\s*" + _TIMES + r"|(?P<times>once|twice|thrice))\s+" + _STATE + r"(?![\w-])", re.IGNORECASE)),
    ("order", "", re.compile(
        _STATE + r"\s+(?:" + _UNIT_RANGE + r"\s*" + _TIMES + r"|(?P<times>once|twice|thrice))(?![\w-])", re.IGNORECASE)),
]
_UNIT_COUNT_ROW = re.compile(
    r"merous|m[eè]res?\b|m[eé]r[oa]s?\b|seri|s[eé]ri|\brows?\b|rang|hilera|fila|pinnat|penn[eé]|pinnad|branch|ramifi"
    r"|ramific|dichotom|forked|twisted|coiled|\btimes?\b|\bfois\b|\bveces\b", re.IGNORECASE)
_PLAIN_COUNT = {"amount", "number", "count", "quantity", "nombre", "número", "numero"}
# what Qwen writes as the entity when it takes the word itself for a part
_NOT_A_BEARER = {"", "part", "parts", "merou", "merous", "mère", "mères", "serie", "series", "sery", "row", "rows",
                 "time", "times", "whorl member", "member"}


@lru_cache(maxsize=1)
def unit_count_values(path: Path = UNIT_COUNT_VALUES) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def unit_count_quality(unit: str, state: str, low: float, high: float) -> tuple[str, str] | None:
    """``(class, label)`` of the value that holds for every number from ``low`` to ``high``:
    the row whose interval contains both, else the row without numbers (the state itself:
    "3-4-pinnate" is pinnate). ``None`` when the numbers fall under two values and no class
    covers both ("4-5-merous", "1-2-seriate")."""

    general = None
    for row in unit_count_values():
        if row["unit"] != unit or row["state"] != state:
            continue
        if not row["low"]:
            general = (row["quality"], row["label"])
        elif float(row["low"]) <= low and high <= (float(row["high"]) if row["high"] else float("inf")):
            return row["quality"], row["label"]
    return general


def unit_count_patterns() -> dict[str, str]:
    """``{unit: pattern number}`` (docs/odp)."""

    return {row["unit"]: row["pattern"] for row in unit_count_values()}


def _number(text: str | None) -> float | None:
    return float(text.replace(",", ".")) if text else None


def read_unit_count(text: str) -> dict | None:
    """The unit count of a statement: ``{unit, state, value_low, value_high, value_min_extreme,
    value_max_extreme, cue_text, cue_start, cue_end}`` (offsets within ``text``), or ``None``.
    The cue must stand once; a statement with two ("2-seriate ... 3-seriate") is not read."""

    found = []
    for unit, state, pattern in _UNIT_COUNT_CUES:
        for match in pattern.finditer(text or ""):
            if not any(match.start() < other.end() and other.start() < match.end() for _, _, other in found):
                found.append((unit, state, match))
    if len(found) != 1:
        return None
    unit, state, match = found[0]
    groups = match.groupdict()
    if groups.get("times"):
        low = high = _TIMES_WORDS[groups["times"].lower()]
    else:
        low = _number(groups.get("low"))
        high = _number(groups.get("high")) or low
    if low is None or high < low:
        return None
    if groups.get("state"):
        state = _STATE_WORDS[" ".join(groups["state"].lower().split())]
        if state in {"twisted", "coiled"}:
            unit = "turn"
    if unit != "turn" and (low != int(low) or high != int(high)):
        return None  # only turns come in halves
    if (groups.get("word") or "").lower().startswith(("row", "rang", "hilera", "fila")):
        unit = "row"
    out = {"unit": unit, "state": state, "value_low": low, "value_high": high,
           "cue_text": match.group(0), "cue_start": match.start(), "cue_end": match.end()}
    for key, group in (("value_min_extreme", "min"), ("value_max_extreme", "max")):
        extreme = _number(groups.get(group))
        if extreme is not None:
            if (key == "value_min_extreme" and extreme >= low) or (key == "value_max_extreme" and extreme <= high):
                return None
            out[key] = extreme
    return out


def unit_counts(rec: dict, bearer_known) -> None:
    """Rows that state a number of whorl members, series, rows, orders of division or turns
    (docs/odp/26 to 28) are rewritten before the count reading takes "5-merous" for a count of
    parts: the quality becomes the value the number chooses, and the number goes to
    ``unit_count``. ``bearer_known(name)`` says whether a name grounds to a part.

    A row is read only when its own quality (or, for a plain count, its entity or unit) names
    the unit; "pappus 2-seriate, denticulate" leaves the row "denticulate" alone."""

    for phenotype in rec.get("phenotypes") or []:
        if phenotype.get("merged_into") or phenotype.get("unit_count"):
            continue
        quality = " ".join(str(phenotype.get("quality_en") or "").split())
        entity = " ".join(str(phenotype.get("entity_en") or "").split())
        unit_word = " ".join(str(phenotype.get("unit") or "").split())
        own = bool(_UNIT_COUNT_ROW.search(quality)) or (
            quality.lower() in _PLAIN_COUNT and bool(_UNIT_COUNT_ROW.search(f"{entity} {unit_word}")))
        if not own:
            continue
        source = str(phenotype.get("source_en") or "")
        read = read_unit_count(source)
        if read is None:
            continue
        chosen = unit_count_quality("series" if read["unit"] == "row" else read["unit"], read["state"],
                                    read["value_low"], read["value_high"])
        if chosen is None:
            phenotype["unit_count_unread"] = "unit_count_range_spans_values"
            continue
        bearer = entity
        if _PAREN_RE.sub("", bearer).strip().lower() in _NOT_A_BEARER or not bearer_known(bearer):
            if read["unit"] == "member_per_whorl" and re.search(r"\b(?:flowers?|fleurs?|flor(?:es)?)\b", source, re.IGNORECASE):
                bearer = "flower"
            else:
                continue  # the row does not say what bears the number
        qualifiers = phenotype.get("qualifiers") if isinstance(phenotype.get("qualifiers"), dict) else {}
        phenotype.update({
            "unit_count": {key: read[key] for key in read if key not in {"state", "cue_start", "cue_end"}},
            "unit_count_quality": chosen[0], "unit_count_source_quality": quality,
            "entity_en": bearer, "po_label": bearer, "quality_en": chosen[1], "pato_label": chosen[1],
            "value_low": None, "value_high": None, "unit": "",
            # the other numbers of the range are not alternative values
            "qualifiers": {**qualifiers, "alternatives": []},
        })


_PAREN_RE = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")


# 29 ---------------------------------------------------------------------------------------------
_RATE_UNITS = {
    "mm": ("per_length", "mm"), "cm": ("per_length", "cm"), "dm": ("per_length", "dm"), "m": ("per_length", "m"),
    "inch": ("per_length", "in"), "in": ("per_length", "in"),
}
_RATE = re.compile(
    r"(?<![\w-])(?:per|pour|por|/)\s*(?P<n>\d+(?:[.,]\d+)?)?\s*"
    r"(?:(?P<area>sq\.?|square)\s*)?(?P<unit>mm|cm|dm|m|inch|in)\b\.?\s*(?P<exp>2|²)?"
    r"(?:\s*\bof\s+(?:the\s+)?(?P<landmark>[a-z][a-z-]*(?:\s+[a-z][a-z-]*)?))?",
    re.IGNORECASE,
)


def count_rate(span_text: str) -> dict | None:
    """"5-7 teeth per cm", "3-5 dents pour 2 cm", "glands 10-65 per sq. cm": the count is taken on
    a stated length or area. ``{kind, per_value, per_unit, position_text, cue_start, cue_end,
    landmark}`` (offsets within the span) or ``None`` when the cue does not stand once."""

    found = list(_RATE.finditer(span_text or ""))
    if len(found) != 1:
        return None
    match = found[0]
    kind, unit = _RATE_UNITS[match.group("unit").lower()]
    if match.group("area") or match.group("exp"):
        kind = "per_area"
    text = match.group(0).rstrip(" .")
    return {"kind": kind, "per_value": _number(match.group("n")) or 1.0, "per_unit": unit,
            "position_text": text, "cue_start": match.start(), "cue_end": match.start() + len(text),
            "landmark": match.group("landmark") or ""}


def is_rate_container(container: str) -> bool:
    """Whether the container read from "per X" is a unit of length or area, not a structure."""

    return bool(re.fullmatch(r"(?:\d+(?:[.,]\d+)?\s*)?(?:sq\.?\s*|square\s+)?(?:mm|cm|dm|m|inch|in)\.?\s*(?:2|²)?(?:\s+of\b.*)?",
                             (container or "").strip(), re.IGNORECASE))
