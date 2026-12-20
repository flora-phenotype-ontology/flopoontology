#!/usr/bin/env python3
"""Statement-level trait tables from the compact atlas table.

slim/catst.parquet  one row per statement that states a value of a compared categorical trait:
                    record, source, species (lower-case binomial), family, trait, values (|), n_values, frequency,
                    stage, bearer_state, pattern, status, text
slim/numst.parquet  one row per size statement (height, leaf length/width, seed length, fruit length/width, petal length):
                    record, source, species, family, trait, low_m, high_m, min_ext_m, max_ext_m, qualifier, frequency,
                    stage, bearer_state, pattern, status, text
Blocked and negated records are left out, as in tools/trait_comparison/compare.py.
"""
import re
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq

pa.set_cpu_count(1); pa.set_io_thread_count(1)
WHOLE = "PO:0000003"
LEAF = {"PO:0020039", "PO:0025034"}
HABIT = {"PATO:0002352": "herb", "FLOPO:0987002": "shrub", "FLOPO:0987001": "tree", "FLOPO:0987003": "subshrub",
         "FLOPO:0991108": "climber", "FLOPO:0991412": "climber", "FLOPO:0991411": "climber"}
LIFE = {"PATO:0104360": "annual", "PATO:0104367": "biennial", "PATO:0104361": "perennial"}
SUBSTRATE = {"FLOPO:0991110": "epiphyte", "FLOPO:0991111": "terrestrial"}
SEX = {"FLOPO:0991072": "dioecious", "FLOPO:0991071": "monoecious"}
PERSIST_W = {"PATO:0001731": "deciduous", "PATO:0001733": "evergreen"}
PERSIST_L = {"PATO:0001730": "deciduous", "PATO:0001732": "evergreen", "PATO:0001733": "evergreen", "PATO:0001731": "deciduous"}
ARR = {"PATO:0001932": "alternate", "PATO:0001933": "opposite", "PATO:0001951": "whorled"}
COMPOUND = {"PATO:0000410": "compound", "FLOPO:0991014": "compound", "FLOPO:0980424": "compound", "FLOPO:0991161": "compound",
            "FLOPO:0991286": "compound", "PATO:0001503": "simple"}
FRUITS = ("capsule", "berry", "drupe", "legume", "achene", "follicle", "nut", "schizocarp", "silique", "utricle", "caryopsis", "samara")
SIZE = {("height", "PATO:0000119"): {WHOLE, "PO:0009047"}, ("leaf_length", "PATO:0000122"): LEAF, ("leaf_width", "PATO:0000921"): LEAF,
        ("seed_length", "PATO:0000122"): {"PO:0009010"}, ("fruit_length", "PATO:0000122"): {"PO:0009001"},
        ("fruit_width", "PATO:0000921"): {"PO:0009001"}, ("petal_length", "PATO:0000122"): {"PO:0009032"}}
BIN = re.compile(r"^([A-Z][a-z-]+) (?:[×x] )?([a-z][a-z-]+)")


def binomial(n):
    m = BIN.match(n or "")
    return f"{m.group(1)} {m.group(2)}".lower() if m else None


cols = ["record", "source", "taxon_name", "family", "status", "entity_id", "entity_label", "quality_id", "frequency", "stage_label",
        "bearer_state_label", "pattern", "negated", "low_m", "high_m", "min_ext_m", "max_ext_m", "qualifier", "text", "unit_symbol"]
f = pq.ParquetFile("slim/all.parquet")
cat, num = [], []
for b in f.iter_batches(batch_size=400000, columns=cols, use_threads=False):
    d = b.to_pandas()
    d = d[(d.status != "blocked") & ~d.negated]
    for c in ("source", "family", "status", "entity_id", "entity_label", "quality_id", "frequency", "stage_label", "bearer_state_label", "pattern", "qualifier"):
        d[c] = d[c].astype(str)
    d["species"] = d.taxon_name.map(binomial)
    d = d[d.species.notna()]
    n = d[d.low_m.notna() | d.high_m.notna()]
    for (trait, q), ents in SIZE.items():
        s = n[(n.quality_id == q) & n.entity_id.isin(ents)]
        if len(s):
            s = s.assign(trait=trait)
            num.append(s[["record", "source", "species", "family", "trait", "low_m", "high_m", "min_ext_m", "max_ext_m", "qualifier", "frequency",
                          "stage_label", "bearer_state_label", "pattern", "status", "text", "entity_id"]])
    c = d[d.low_m.isna() & d.high_m.isna() & (d.unit_symbol.astype(str) == "")]
    rows = []
    for r in c.itertuples(index=False):
        qs = r.quality_id.split("|")
        e = r.entity_id
        out = {}
        if e == WHOLE:
            for name, m in (("habit", HABIT), ("life_span", LIFE), ("substrate", SUBSTRATE), ("sex", SEX), ("leaf_persistence", PERSIST_W)):
                v = {m[q] for q in qs if q in m}
                if v:
                    out[name] = v
            if "PATO:0002348" in qs:
                out.setdefault("woody_word", set()).add("woody")
        elif e in LEAF:
            for name, m in (("leaf_persistence", PERSIST_L), ("leaf_arrangement", ARR), ("leaf_complexity", COMPOUND)):
                v = {m[q] for q in qs if q in m}
                if v and not (name == "leaf_complexity" and re.search(r"hair|stellate|vein|nerv", r.text.lower())):
                    out[name] = v
        elif qs == ["PATO:0000467"] and r.entity_label.endswith(" fruit") and r.entity_label.split()[0] in FRUITS:
            out["fruit_type"] = {r.entity_label.split()[0]}
        for name, v in out.items():
            rows.append((r.record, r.source, r.species, r.family, name, "|".join(sorted(v)), len(qs), r.frequency, r.stage_label,
                         r.bearer_state_label, r.pattern, r.status, r.text))
    cat.append(pd.DataFrame(rows, columns=["record", "source", "species", "family", "trait", "values", "n_values", "frequency", "stage",
                                           "bearer_state", "pattern", "status", "text"]))
cat = pd.concat(cat, ignore_index=True); num = pd.concat(num, ignore_index=True)
cat.to_parquet("slim/catst.parquet", index=False); num.to_parquet("slim/numst.parquet", index=False)
print(cat.trait.value_counts()); print(num.trait.value_counts())
print(cat.groupby("trait").species.nunique()); print(num.groupby("trait").species.nunique())
