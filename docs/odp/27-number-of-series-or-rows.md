# 27. Number of series or rows

**Intent.** The flora says in how many series, rows or whorls the members of a structure stand.
**Wording.** "Involucre 3-seriate", "phyllaries 5-6-seriate", "bractées environ 5-sériées",
"pappus (1-)2(-3)-seriate", "ovules in 2 rows", "spikelets in 2 rows".

## Annotation

```json
{"po_id": "PO_0009100", "pato_id": "PATO_0000060", "value_terms": ["FLOPO_0991084"],
 "unit_count": {"unit": "series", "value_low": 5, "value_high": 6,
                "cue_text": "5-6-seriate", "start": 10, "end": 21}}
```

One series is uniseriate FLOPO:0991090, two are biseriate FLOPO:0991089, three or more are
multiseriate FLOPO:0991084 (`config/unit_count_values.tsv`). "5-6-seriate" is multiseriate with
the numbers 5 and 6 in `unit_count`; `unit` is `series` or `row`, after the word of the source.
The bearer is the part the flora names. Before this pattern the row was read as a count of parts
named "series" and stayed unresolved, and "multiseriate" was reached only by the word itself.

## OWL

The expression below is the defining property of the class; the class itself is its phene,
`'flora phenotype' and 'phenotype of' some (...)` (pattern 00).

`has part some (involucre and has characteristic some multiseriate)`. The number above 2 is not
in the class: the three values are defined by the number of rows (pattern 17, 'has number of
rows' FLOPO:0995002, with the bounds in the OWL DL bridge), and a class per number would add
nothing a reader looks for.

## RDF

```turtle
<record> fb:bearer obo:PO_0009100 ; fb:quality obo:FLOPO_0991084 ;
    fb:unitCountOf "series" ; fb:unitCountLow 5.0 ; fb:unitCountHigh 6.0 ;
    fb:unitCountText "5-6-seriate" .
```

## Rules

The rules of pattern 26 (`unit_count_*`), and the shape `NumberOfSeriesOrRows` (ShEx): one of
the three values, the number, its words, no measurement.

## Related work

Keys to Asteraceae use the number of series of phyllaries and of pappus elements as characters;
SDD [5] would code them as a numeric character of the involucre. The EQ model [1] has no slot
for a count of something that is not a part.

## Limits

A range that falls under two values ("2-3-seriate", "in 1-2 rows") is held as
`unit_count_range_spans_values`. Rows whose transcription names no bearer ("in 4 series" with
the entity "serie") stay unresolved: the statement does not say what stands in series. "(2
or)3-seriate" is not read. Whether the bearer should be the whorl (involucre) when the flora
names its member (bract) is left as the flora writes it; pattern 16 moves set-level values to
the whorl only for calyx, corolla and androecium. The arrangement of an involucral bract PO:0009045
is on the list of blocked combinations, so such rows are blocked at the gate (10 of 182 in a trial
on six floras) and no longer read as a count of bracts. 3,605 unresolved statements carry such words.
