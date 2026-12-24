# 26. Merosity

**Intent.** The flora gives the number of members in each whorl of the flower as one word.
**Wording.** "Flowers 5-merous", "female flowers 4-merous", "fleurs (4-)5-mères", "flores
5-meras", "calyx 4-merous".

## Annotation

```json
{"po_id": "PO_0009046", "pato_id": "PATO_0000141", "value_terms": ["FLOPO_0991461"],
 "unit_count": {"unit": "member_per_whorl", "value_low": 5, "value_high": 5, "value_max_extreme": 7,
                "cue_text": "5(-7)-merous", "start": 8, "end": 20}}
```

The number chooses the value: dimerous FLOPO:0991458 (2), trimerous FLOPO:0991459 (3),
tetramerous FLOPO:0991460 (4), pentamerous FLOPO:0991461 (5), hexamerous FLOPO:0991462 (6), all
under merosity FLOPO:0991457 (`config/unit_count_values.tsv`). The number stays in `unit_count`
with the words of the source; a number in parentheses is an extreme, as in pattern 05, and does
not change the value. The bearer is the part the flora names (flower, calyx, corolla); where the
transcription names none and the statement says "flowers", it is the flower.

The number is not a count of parts (pattern 03): a 5-merous flower may have 10 stamens and 2
carpels. Before this pattern "5-merous" was read as five parts named "merous" and stayed
unresolved.

## OWL

The expression below is the defining property of the class; the class itself is its phene,
`'flora phenotype' and 'phenotype of' some (...)` (pattern 00).

`has part some (flower and has characteristic some pentamerous)`. The value classes are named
classes of FLOPO, added on 2026-12-24 for this pattern; they have no definition by a number yet
(pattern 17 would give `pentamerous EquivalentTo merosity and 'has number of members per whorl'
value 5`, which needs a relation FLOPO does not have).

## RDF

```turtle
<record> fb:bearer obo:PO_0009046 ; fb:quality obo:FLOPO_0991461 ;
    fb:unitCountOf "member_per_whorl" ; fb:unitCountLow 5.0 ; fb:unitCountHigh 5.0 ;
    fb:unitCountMaxExtreme 7.0 ; fb:unitCountText "5(-7)-merous" .
```

## Rules

| Rule | Layer | Statement |
|---|---|---|
| `unit_count_cue_not_verbatim` | data model | the cue stands at its offsets in the source |
| `unit_count_value_disagrees_with_number` | data model | the value is the one the number chooses in `config/unit_count_values.tsv` |
| `unit_count_bounds_not_ordered`, `unit_count_not_a_whole_number`, `unit_count_extreme_inside_range` | data model | the numbers are whole, ordered, and the extremes lie outside the range |
| `unit_count_with_measurement` | data model | the record has no `value_low` or `value_high` |
| `unit_count_range_spans_values`, `unit_count_cue_not_in_source_span`, `unit_count_quality_not_grounded` | annotator | the row is held |
| shape `Merosity` | ShEx | a merosity value, the number, its words, no measurement |
| `unit_count_bounds_ordered`, `unit_count_is_not_a_measurement` | SPARQL | on the RDF |

## Related work

Floral formulae and floral diagrams give the number of members whorl by whorl; "n-merous" is
the short form for a flower whose whorls agree. SDD [5] would code it as a categorical
character with one state per number. Balhoff et al. [3] and the EQ model [1] have counts of
named parts only.

## Limits

A range that falls under two values ("4-5-merous", "5-6-merous": about one statement in ten)
is held as `unit_count_range_spans_values`: a union of two values needs the words of an
alternative (pattern 07), and the range has none. Numbers above 6 have no value class.
"Calyx 5-merous, corolla 4-merous" in one row is not read (two cues). Found by the second-model
review of 2026-11-23 (finished 2026-12-24); 6,382 unresolved statements of the finished floras
carry such a word.
