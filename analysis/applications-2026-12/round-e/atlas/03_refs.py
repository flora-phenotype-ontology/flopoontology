#!/usr/bin/env python3
"""Reference trait data in one layout (read-only inputs; outputs in refs/).

refs/cat.tsv   ref, species (lower-case binomial), trait, values (|-separated, in the atlas value space)
refs/meas.tsv  ref, species, trait, value_m, kind, basis, dataset   (every size record; filters are applied later)

GIFT 3 (API, 4 Dec 2026: ~/tmp/try-compare/gift), TRY 7 request 54720 (~/tmp/try-v7/work/try-traits.tsv.gz; duplicates and
ErrorRisk > 4 left out; the 35 flora-derived datasets are flagged, not dropped), AusTraits 7.0.0.
"""
import csv, gzip, json, re, sys
from collections import defaultdict
from pathlib import Path

csv.field_size_limit(10**9)
HOME = Path.home()
R = Path("/mnt/data2/leechuck/flopoontology")
sys.path.insert(0, str(R / "tools/trait_comparison"))
import compare_try as CT  # noqa: E402  (catval: TRY original value -> class)

OUT = Path(__file__).parent / "refs"


def binomial(name):
    w = re.sub(r"[×x] ", "", (name or "").strip()).split()
    return f"{w[0]} {w[1]}".lower() if len(w) >= 2 and w[1][:1].islower() else None


cat = defaultdict(set)
meas = open(OUT / "meas.tsv", "w")
meas.write("ref\tspecies\ttrait\tvalue_m\tkind\tbasis\tdataset\n")

# ---- GIFT
G = HOME / "tmp/try-compare/gift"
names = {s["work_ID"]: binomial(s["work_species"]) for s in json.load(open(G / "species.json"))}
GC = {"1.1.1": ("woodiness", {"woody": "woody", "non-woody": "non-woody"}),
      "1.2.1": ("habit", {"herb": "herb", "shrub": "shrub", "tree": "tree"}),
      "2.1.1": ("life_span", {"annual": "annual", "biennial": "biennial", "perennial": "perennial"}),
      "1.4.1": ("climber", {"obligatory": "climber", "facultative": "climber", "self-supporting": "not climber"}),
      "1.3.1": ("substrate", {"obligatory": "epiphyte", "facultative": "epiphyte", "terrestrial": "terrestrial"}),
      "3.4.1": ("sex", {"dioecious": "dioecious", "monoecious": "monoecious", "bisexual": "bisexual"}),
      "2.4.1": ("leaf_persistence", {"deciduous": "deciduous", "evergreen": "evergreen"}),
      "3.16.1": ("fruit_type", {"baccate": "berry", "berry": "berry", "pod": "legume", "capsule": "capsule", "drupe": "drupe",
                                "achene": "achene", "follicle": "follicle", "nut": "nut", "schizocarp": "schizocarp",
                                "siliqua": "silique", "utricle": "utricle", "caryopsis": "caryopsis", "samara": "samara"})}
for tid, (trait, m) in GC.items():
    for row in json.load(open(G / f"trait-{tid}.json")):
        sp = names.get(row["work_ID"])
        if not sp or row["trait_value"] in (None, ""):
            continue
        for p in re.split(r"[/,;]", str(row["trait_value"])):
            v = m.get(p.strip())
            if v:
                cat[("gift", sp, trait)].add(v)
GS = {"1.6.2": ("height", 1.0, "max"), "1.6.1": ("height", 1.0, "min"), "4.6.2": ("leaf_length", .01, "max"), "4.6.1": ("leaf_length", .01, "min"),
      "4.7.2": ("leaf_width", .01, "max"), "4.7.1": ("leaf_width", .01, "min"), "3.10.2": ("seed_length", .001, "max"),
      "3.10.1": ("seed_length", .001, "min"), "3.13.2": ("fruit_length", .01, "max"), "3.13.1": ("fruit_length", .01, "min")}
for tid, (trait, f, kind) in GS.items():
    p = G / f"trait-{tid}.json"
    if not p.exists():
        continue
    for row in json.load(open(p)):
        sp = names.get(row["work_ID"])
        try:
            v = float(row["trait_value"]) * f
        except (TypeError, ValueError):
            continue
        if sp and v > 0:
            meas.write(f"gift\t{sp}\t{trait}\t{v:.6g}\t{kind}\t\t\n")

# ---- TRY 7
derived = set((HOME / "tmp/try-v7/out/flora-derived-datasets.txt").read_text().split())
NUM = {"3106": "height", "3107": "height_generative", "144": "leaf_length", "940": "leaf_length", "145": "leaf_width", "27": "seed_length",
       "918": "fruit_length", "917": "fruit_width", "239": "seed_width"}
TO = {"mm": 1e-3, "cm": 1e-2, "m": 1.0}
TC = {"42": ("habit", "growth form"), "38": ("woodiness", "woodiness"), "59": ("life_span", "life cycle"),
      "37": ("leaf_persistence", "deciduousness"), "99": ("fruit_type", "fruit type")}
with gzip.open(HOME / "tmp/try-v7/work/try-traits.tsv.gz", "rt", encoding="latin-1") as f:
    r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
    next(r)
    for row in r:
        ds, name, tid, _tn, _did, dn, orig, _ou, kind, std, unit, dup, risk = row[:13]
        if dup:
            continue
        try:
            if risk and float(risk) > 4:
                continue
        except ValueError:
            pass
        sp = binomial(name)
        if not sp:
            continue
        if tid in NUM:
            dl = dn.lower()
            if "categorical" in dl or (NUM[tid].startswith("leaf") and "leaflet" in dl):
                continue
            try:
                v = float(std) * TO[unit]
            except (ValueError, KeyError):
                continue
            if v > 0:
                meas.write(f"try\t{sp}\t{NUM[tid]}\t{v:.6g}\t{kind}\t{'flora-derived' if ds in derived else ''}\t{ds}\n")
        elif tid in TC:
            if ds in derived:
                continue
            v = CT.catval(TC[tid][1], orig)
            if v:
                cat[("try", sp, TC[tid][0])].add(v)

# ---- AusTraits
A = R / "local-corpora/trait-vision/external/austraits/data/austraits-7.0.0/traits.csv"
AC = {"plant_growth_form": ("habit", {"herb": "herb", "graminoid": "herb", "tussock": "herb", "shrub": "shrub", "subshrub": "shrub", "tree": "tree",
                                      "mallee": "tree", "climber_herbaceous": "climber", "climber_woody": "climber", "climber": "climber"}),
      "life_history": ("life_span", {"annual": "annual", "ephemeral": "annual", "biennial": "biennial", "perennial": "perennial",
                                     "short_lived_perennial": "perennial"}),
      "fruit_type": ("fruit_type", {k: k for k in ("capsule", "legume", "caryopsis", "follicle", "drupe", "achene", "nut", "berry", "utricle",
                                                   "silique", "samara", "schizocarp")}),
      "leaf_compoundness": ("leaf_complexity", {"simple": "simple", "compound": "compound"}),
      "leaf_phyllotaxis": ("leaf_arrangement", {"alternate": "alternate", "opposite": "opposite", "whorled": "whorled"}),
      "leaf_phenology": ("leaf_persistence", {"evergreen": "evergreen", "deciduous": "deciduous"}),
      "woodiness_detailed": ("woodiness", {"woody": "woody", "herbaceous": "non-woody"}),
      "sex_type": ("sex", {"dioecious": "dioecious", "monoecious": "monoecious", "bisexual": "bisexual", "hermaphrodite": "bisexual"})}
AS = {"plant_height": "height", "leaf_length": "leaf_length", "leaf_width": "leaf_width", "fruit_length": "fruit_length", "fruit_width": "fruit_width",
      "seed_length": "seed_length", "petal_length": "petal_length", "seed_width": "seed_width"}
with open(A, encoding="latin-1") as f:
    for r in csv.DictReader(f):
        t = r["trait_name"]
        if t not in AC and t not in AS:
            continue
        sp = binomial(r["taxon_name"])
        if not sp:
            continue
        if t in AC:
            trait, m = AC[t]
            for tok in r["value"].split():
                if tok in m:
                    cat[("austraits", sp, trait)].add(m[tok])
        elif r["unit"] in TO:
            try:
                v = float(r["value"]) * TO[r["unit"]]
            except ValueError:
                continue
            if v > 0:
                meas.write(f"austraits\t{sp}\t{AS[t]}\t{v:.6g}\t{r['value_type']}\t{r['basis_of_record']}|{r['basis_of_value']}|{r['entity_type']}|{r['life_stage']}\t{r['dataset_id']}\n")
meas.close()
with open(OUT / "cat.tsv", "w") as f:
    f.write("ref\tspecies\ttrait\tvalues\n")
    for (ref, sp, trait), v in sorted(cat.items()):
        f.write(f"{ref}\t{sp}\t{trait}\t{'|'.join(sorted(v))}\n")
print("done", len(cat))
