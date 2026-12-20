#!/usr/bin/env python3
"""Compact copy of the release table (traits-all.tsv.gz, release 20261217-1607) as parquet.

Keeps the columns the analyses use, shortens IRIs, assigns the annotation pattern of each row from its
filled columns (docs/odp numbering), and converts sizes to metres.
    $PY 02_slim.py tmp/traits-all.tsv.gz slim/all.parquet
"""
import csv, gzip, sys
import pyarrow as pa, pyarrow.parquet as pq

pa.set_cpu_count(1); pa.set_io_thread_count(1)
csv.field_size_limit(10**9)
TO_M = {"mm": 1e-3, "cm": 1e-2, "m": 1.0, "µm": 1e-6, "μm": 1e-6, "um": 1e-6}
KEEP = ["source", "taxon_name", "family", "ipni_id", "status", "entity_id", "entity_label", "quality_id",
        "quality_label", "value_operator", "attribute_id", "unit_symbol", "qualifier", "frequency", "stage_label",
        "bearer_state_label", "positioned_part_label", "scope_label", "carrier_kind", "presence", "organ_group",
        "trait_group", "flopo_class_id", "comparison", "alternative_frequencies", "specimen_condition"]
DICT = set(KEEP) - {"taxon_name", "ipni_id"}


def pattern(r):
    if r["negated"].lower() == "true" and r["quality_id"] in ("PATO:0000467", ""):
        return "15 absence of a part"
    if r["ratio_low"] or r["ratio_high"] or r["ratio_numerator_id"]:
        return "10-11 ratio"
    if r["comparison"] or r["towards_id"] and not r["carrier_id"]:
        return "09/25 relation or comparison"
    if r["carrier_id"]:
        return "16 quality of a whole towards its parts"
    if r["count_position"] or r["count_landmark_id"]:
        return "14 count at a position"
    if r["count_word"]:
        return "13 indefinite count"
    if r["max_at_least"]:
        return "19 lower bound on the maximum"
    if r["extent_low"] or r["extent_high"]:
        return "20 measured extent of a state"
    if r["relation"] == "continuum":
        return "17 continuum between two values"
    if r["relation"] == "taxon_level_alternatives":
        return "07 alternatives"
    if r["relation"] == "temporal_transition":
        return "24 before or after a stage"
    if r["low"] or r["high"]:
        if r["unit_symbol"] == "count":
            return "03 count of parts"
        if r["min_extreme"] or r["max_extreme"]:
            return "05 range with extremes"
        if r["qualifier"]:
            return "01 approximate value"
        return "02 bounded measurement"
    if r["alternative_frequencies"]:
        return "08 alternative with frequency"
    if r["value_operator"] == "one_of":
        return "07 alternatives"
    if r["stage_relation"]:
        return "24 before or after a stage"
    if r["presence"]:
        return "23 optional part"
    if r["whole_id"]:
        return "12 part of qualified whole"
    if r["positioned_part_id"]:
        return "18/22 position"
    if r["bearer_state_id"] or r["stage_id"]:
        return "04 state of the bearer"
    if r["specimen_condition"]:
        return "06 specimen condition"
    return "00 part and quality"


def num(s, f=1.0):
    try:
        return float(s) * f
    except ValueError:
        return None


def main(src, out):
    writer = None
    cols = None

    def flush():
        nonlocal writer
        arrays = {}
        for k, v in cols.items():
            if k in ("low_m", "high_m", "min_ext_m", "max_ext_m", "low", "high"):
                arrays[k] = pa.array(v, pa.float64())
            elif k == "negated":
                arrays[k] = pa.array(v, pa.bool_())
            elif k in DICT or k == "pattern":
                arrays[k] = pa.array(v, pa.string()).dictionary_encode()
            else:
                arrays[k] = pa.array(v, pa.string())
        t = pa.table(arrays)
        if writer is None:
            writer = pq.ParquetWriter(out, t.schema, compression="zstd", use_dictionary=True)
        writer.write_table(t.cast(writer.schema))
        for v in cols.values():
            v.clear()

    names = ["record", "taxon"] + KEEP + ["negated", "pattern", "low", "high", "low_m", "high_m", "min_ext_m", "max_ext_m", "text"]
    cols = {k: [] for k in names}
    n = 0
    with gzip.open(src, "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            cols["record"].append(r["record"].rsplit("/", 1)[-1])
            cols["taxon"].append(r["taxon"].rsplit("/", 1)[-1])
            for k in KEEP:
                cols[k].append(r[k])
            cols["negated"].append(r["negated"].lower() == "true")
            cols["pattern"].append(pattern(r))
            u = TO_M.get(r["unit_symbol"])
            cols["low"].append(num(r["low"])); cols["high"].append(num(r["high"]))
            for k, c in (("low_m", "low"), ("high_m", "high"), ("min_ext_m", "min_extreme"), ("max_ext_m", "max_extreme")):
                cols[k].append(num(r[c], u) if u else None)
            cols["text"].append(r["source_text"][:160])
            n += 1
            if n % 500000 == 0:
                flush(); print(n, flush=True)
    flush(); writer.close(); print("rows", n)


main(*sys.argv[1:3])
