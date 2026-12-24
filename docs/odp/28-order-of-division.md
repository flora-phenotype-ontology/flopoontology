# 28. Order of division

**Intent.** The flora says how many times a part is divided, branched or twisted.
**Wording.** "Leaves 2-3-pinnate", "leaves 3-4(-5)-pinnate", "fronds 3 times pinnate", "cymes 2-3
fois ramifiées", "inflorescence branching 1-3 times", "peduncle 1-3(-4) × dichotomously
branched", "peristome teeth twisted 1.5-2 times".

## Annotation

```json
{"po_id": "PO_0025034", "pato_id": "PATO_0000410",
 "unit_count": {"unit": "order", "value_low": 3, "value_high": 4, "value_max_extreme": 5,
                "cue_text": "3-4(-5)-pinnate", "start": 7, "end": 22}}
```

The quality is the state. Where FLOPO names the state at an order, the number chooses it
(`config/unit_count_values.tsv`):

| State | 1 | 2 | 3 | any other number or range |
|---|---|---|---|---|
| pinnate | pinnate PATO:0000410 | bipinnate FLOPO:0991014 | tripinnate FLOPO:0991159 | pinnate |
| pinnatifid | pinnatifid FLOPO:0991078 | bipinnatifid FLOPO:0991227 | | pinnatifid |
| pinnatisect | pinnatisect FLOPO:0991155 | bipinnatisect FLOPO:0991284 | tripinnatisect FLOPO:0991441 | pinnatisect |
| branched | | | | branched PATO:0000402 |
| dichotomously branched, forked | | | | bifurcated PATO:0001784 |
| twisted, coiled (turns) | | | | torsioned PATO:0002445, coiled PATO:0000404 |

"2-3-pinnate" is pinnate with the orders 2 and 3 in `unit_count`: bipinnate and tripinnate are
both pinnate, so the general value holds for every plant of the taxon. `unit` is `order`, or
`turn` for twisted and coiled parts, the only unit that takes halves.

## OWL

The expression below is the defining property of the class; the class itself is its phene,
`'flora phenotype' and 'phenotype of' some (...)` (pattern 00).

`has part some (leaf and has characteristic some pinnate)`, or the class of bipinnate or
tripinnate where one number is given. The order is a count of successive divisions, not of
parts, and not a magnitude of an attribute: the number stays in RDF, as the extent of a state
does (pattern 20).

## RDF

```turtle
<record> fb:bearer obo:PO_0025034 ; fb:quality obo:PATO_0000410 ;
    fb:unitCountOf "order" ; fb:unitCountLow 3.0 ; fb:unitCountHigh 4.0 ;
    fb:unitCountMaxExtreme 5.0 ; fb:unitCountText "3-4(-5)-pinnate" .
```

## Rules

The rules of pattern 26 (`unit_count_*`), and the shape `OrderOfDivision` (ShEx): the number
with unit `order` or `turn`, its words, no measurement.

## Related work

The Manual of Leaf Architecture codes leaf organisation as simple, once, twice or thrice
compound; inflorescence descriptions give the order of branching ("thyrse branched to 3
orders"). PATO has branchiness PATO:0002009 as an attribute without a count.

## Limits

"2-branched" is two branches and is not read here. "2 or 3 times pinnate" (with "or") and
"thyrse branched to 3 or 4 orders" are not read. "Ternate-1-2-pinnate" stays unresolved. About
1,900 unresolved statements carry such words.
