# 29. Count per unit of length or area

**Intent.** The flora counts parts on a stated length or area of an organ, not on the organ.
**Wording.** "Margins with 5-7 teeth per cm", "3-5 dents pour 2 cm", "cilia 6-9 per mm",
"pellucid dots 1-5 per mm2", "glands 10-65 per sq. cm", "10-12 per mm of rachilla".

## Annotation

```json
{"po_id": "PO_0025518", "pato_id": "PATO_0000070", "value_low": 5, "value_high": 7, "unit": "count",
 "bearer_container": "PO_0020128",
 "count_position": {"kind": "per_length", "per_value": 1, "per_unit": "cm",
                    "position_text": "per cm", "start": 24, "end": 30}}
```

The record is a count at a position (pattern 14) whose place is a length (`per_length`) or an
area (`per_area`): `per_value` and `per_unit` give it as the source does ("pour 2 cm": 2, cm;
"per sq. cm": 1, cm, area). The numbers are not converted to a common rate. "Of rachilla"
after the unit gives the landmark.

## OWL

The expression below is the defining property of the class; the class itself is its phene,
`'flora phenotype' and 'phenotype of' some (...)` (pattern 00).

None. The number is not the number of teeth of the leaf, so a class `tooth amount 5-7` would be
false, and the classes of FLOPO have no densities. The record carries no phenotype class, as in
pattern 14.

## RDF

```turtle
<record> fb:bearer obo:PO_0025518 ; fb:container obo:PO_0020128 ; fb:quality obo:PATO_0000070 ;
    fb:low 5.0 ; fb:high 7.0 ; fb:unit obo:UO_0000189 ;
    fb:countPosition "per_length" ; fb:countPositionText "per cm" ;
    fb:countPerValue 1.0 ; fb:countPerUnitSymbol "cm" .
```

An area has the unit symbol with "2" ("cm2").

## Rules

| Rule | Layer | Statement |
|---|---|---|
| the rules of pattern 14 | data model | cue verbatim, a count, no phenotype class |
| `count_rate_without_unit` | data model | a rate has `per_unit` and a positive `per_value` |
| `count_rate_unit_without_rate` | data model | the other kinds of place have neither |
| shape `CountPerUnit` | ShEx | amount, count unit, kind, the length or area, no phenotype class |
| `count_rate_has_a_unit` | SPARQL | on the RDF |

## Related work

PATO has linear density PATO:0001352 and area density PATO:0001351 as attributes of a bearer;
they would make the organ the bearer and lose the counted part. Stomatal density and vein
density are standard leaf traits recorded this way in trait databases.

## Limits

Rows whose transcription lost the counted part ("5-40 per sq mm" with the entity "per sq mm":
about half of the 566 unresolved statements) stay unresolved. Rates per mass ("seeds per pound")
and per group ("3-4 per diagonal row") are not read.
