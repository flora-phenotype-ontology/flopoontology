#!/usr/bin/env python3
"""Task 3: do independent floras agree on the same species?

Sources: every flora read directly; World Flora Online, POWO-Kew, the additional eFloras and Plazi/PhytoKeys treatments are
left out (aggregators or single treatments); the two exports of the Flora of Tropical East Africa count as one flora.
A pair of floras is dropped from the size comparison when more than 20% of its shared species x trait ranges are identical to
the digit (one copies the other). Stage- and state-qualified statements are left out.
Outputs: tables/cross_pairs.tsv (per pair of floras), tables/cross_cat.tsv, tables/cross_num.tsv (per trait),
tables/cross_generic.tsv (per part x kind of quality).
"""
import itertools, numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, re
pa.set_cpu_count(1)
rng = np.random.default_rng(2)
DROP = {"wfo", "powo-kew", "eflora-other", "plazi", "phytokeys", "fdac-genera", "eflora-mfoc", "powo-cate", "powo-grassbase", "powo-ildis"}
MERGE = {"powo-ftea": "ftea", "kew-african": "ftea"}
REGION = {"eflora-fna": "N America", "nybg-naf": "N America", "illinois-wildflowers": "N America", "usda-plants": "N America", "feis-plants": "N America",
          "silvics-na": "N America", "eflora-foc": "Asia", "eflora-fop": "Asia", "plants-tibet": "Asia", "flora-malesiana": "Asia", "ftea": "Africa",
          "powo-fz": "Africa", "flora-zimbabwe": "Africa", "fdac": "Africa", "flora-gabon": "Africa", "powo-fwta": "Africa", "africa-tree-db": "Africa",
          "korup-flora": "Africa", "powo-fsom": "Africa", "flora-guianas": "Neotropics", "powo-neotropical": "Neotropics", "smithsonian-botany": "Neotropics",
          "powo-cayman": "Neotropics", "powo-tong": "Neotropics", "eflora-andes": "Neotropics", "eflora-fom": "N America", "ncvc": "Arabia", "collenette": "Arabia", "powo-fiq": "Arabia"}


def prep(d):
    d = d[~d.source.isin(DROP)].copy()
    d["flora"] = d.source.map(lambda s: MERGE.get(s, s))
    return d


def boot_ci(x, f=np.mean, n=1000):
    x = np.asarray(x, float)
    if len(x) < 5:
        return (np.nan, np.nan)
    b = [f(x[rng.integers(0, len(x), len(x))]) for _ in range(n)]
    return tuple(np.percentile(b, [2.5, 97.5]))


# ---------- sizes
n = prep(pd.read_parquet("slim/numst.parquet"))
n = n[(n.stage_label == "") & (n.bearer_state_label == "")]
n["hi"] = n.high_m.fillna(n.low_m); n["lo"] = n.low_m
n = n[n.hi > 0]
g = n.groupby(["species", "trait", "flora"]).agg(lo=("lo", "min"), hi=("hi", "max"), k=("hi", "size")).reset_index()
P = g.merge(g, on=["species", "trait"], suffixes=("_a", "_b")); P = P[P.flora_a < P.flora_b]
P["identical"] = (np.isclose(P.hi_a, P.hi_b, rtol=1e-6)) & (np.isclose(P.lo_a.fillna(-1), P.lo_b.fillna(-1), rtol=1e-6))
pair = P.groupby(["flora_a", "flora_b"]).agg(shared=("identical", "size"), identical=("identical", "mean")).reset_index()
pair["copy"] = (pair.identical > 0.20) & (pair.shared >= 30)
pair["same_region"] = pair.flora_a.map(REGION) == pair.flora_b.map(REGION)
pair.sort_values("shared", ascending=False).to_csv("tables/cross_pairs.tsv", sep="\t", index=False, float_format="%.3f")
print(pair.sort_values("shared", ascending=False).head(25).to_string())
copies = set(map(tuple, pair[pair["copy"]][["flora_a", "flora_b"]].values))
P = P[[(a, b) not in copies for a, b in zip(P.flora_a, P.flora_b)]].copy()
P["same_region"] = P.flora_a.map(REGION) == P.flora_b.map(REGION)
P["ratio_max"] = np.abs(np.log10(P.hi_a / P.hi_b))
two = P.lo_a.notna() & P.lo_b.notna() & (P.lo_a > 0) & (P.lo_b > 0)
P["overlap"] = np.where(two, (P.lo_a <= P.hi_b * (1 + 1e-9)) & (P.lo_b <= P.hi_a * (1 + 1e-9)), np.nan)
la, ha, lb, hb = (np.log10(P[c].where(two)) for c in ("lo_a", "hi_a", "lo_b", "hi_b"))
inter = (np.minimum(ha, hb) - np.maximum(la, lb)).clip(lower=0); union = np.maximum(ha, hb) - np.minimum(la, lb)
P["jaccard"] = np.where(union > 0, inter / union, np.where(two, 1.0, np.nan))
P["mid_ratio"] = np.abs((la + ha) / 2 - (lb + hb) / 2)
P.to_parquet("tmp/cross_num_pairs.parquet", index=False)
rows = []
for tr, d in P.groupby("trait"):
    for name, s in (("all", d), ("same region", d[d.same_region]), ("different regions", d[~d.same_region]), ("not identical", d[~d.identical])):
        if len(s) < 20:
            continue
        o = s.overlap.dropna()
        lo, hi = boot_ci(o)
        rows.append({"trait": tr, "pairs": name, "species_pairs": len(s), "species": s.species.nunique(), "identical": s.identical.mean(),
                     "ranges_overlap": o.mean(), "overlap_lo": lo, "overlap_hi": hi, "median_jaccard": s.jaccard.median(),
                     "max_within_factor_1.25": (s.ratio_max <= np.log10(1.25) + 1e-9).mean(), "max_within_factor_2": (s.ratio_max <= np.log10(2) + 1e-9).mean(),
                     "median_factor_between_maxima": 10 ** s.ratio_max.median(), "median_factor_between_midpoints": 10 ** s.mid_ratio.median(),
                     "spearman_max": s[["hi_a", "hi_b"]].corr(method="spearman").iloc[0, 1]})
N = pd.DataFrame(rows); N.to_csv("tables/cross_num.tsv", sep="\t", index=False, float_format="%.3f")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(N.to_string())

# ---------- categories
c = prep(pd.read_parquet("slim/catst.parquet"))
c = c[(c.stage == "") & (c.bearer_state == "") & ~c.frequency.isin(["rarely", "sometimes", "occasionally"]) & (c.trait != "woody_word")]
S = c.groupby(["species", "trait", "flora"])["values"].agg(lambda v: frozenset(x for s in v for x in s.split("|"))).reset_index()
C = S.merge(S, on=["species", "trait"], suffixes=("_a", "_b")); C = C[C.flora_a < C.flora_b].copy()
C = C[[(a, b) not in copies for a, b in zip(C.flora_a, C.flora_b)]]
C["compatible"] = [bool(a & b) for a, b in zip(C.values_a, C.values_b)]
C["identical"] = C.values_a == C.values_b
C["same_region"] = C.flora_a.map(REGION) == C.flora_b.map(REGION)
C.assign(values_a=C.values_a.map("|".join), values_b=C.values_b.map("|".join)).to_parquet("tmp/cross_cat_pairs.parquet", index=False)
rows = []
for tr, d in C.groupby("trait"):
    # chance: the same flora pairs with species shuffled
    ch = []
    for _ in range(20):
        sh = d.groupby(["flora_a", "flora_b"]).values_b.transform(lambda v: rng.permutation(v.values))
        ch.append(np.mean([bool(a & b) for a, b in zip(d.values_a, sh)]))
    chance = float(np.mean(ch))
    for name, s in (("all", d), ("same region", d[d.same_region]), ("different regions", d[~d.same_region]),
                    ("both single-valued", d[(d.values_a.map(len) == 1) & (d.values_b.map(len) == 1)])):
        if len(s) < 20:
            continue
        lo, hi = boot_ci(s.compatible)
        rows.append({"trait": tr, "pairs": name, "species_pairs": len(s), "species": s.species.nunique(), "compatible": s.compatible.mean(),
                     "lo": lo, "hi": hi, "identical": s.identical.mean(), "chance": chance, "kappa": (s.compatible.mean() - chance) / (1 - chance)})
    conf = d[~d.compatible].assign(a=d.values_a.map("|".join), b=d.values_b.map("|".join))
    top = conf.apply(lambda r: " / ".join(sorted([r.a, r.b])), axis=1).value_counts().head(3)
    rows[-1]["top_conflicts"] = "; ".join(f"{k} ({v})" for k, v in top.items())
K = pd.DataFrame(rows); K.to_csv("tables/cross_cat.tsv", sep="\t", index=False, float_format="%.3f"); print(K.to_string())

# ---------- generic: every part x kind of quality
f = pq.ParquetFile("slim/all.parquet")
parts = []
BIN = re.compile(r"^([A-Z][a-z-]+) (?:[×x] )?([a-z][a-z-]+)")
for b in f.iter_batches(batch_size=500000, columns=["source", "taxon_name", "status", "negated", "entity_label", "quality_id", "trait_group", "low", "high",
                                                    "stage_label", "bearer_state_label", "frequency", "unit_symbol"], use_threads=False):
    d = b.to_pandas()
    d = d[(d.status.astype(str) != "blocked") & ~d.negated & d.low.isna() & d.high.isna() & (d.stage_label.astype(str) == "") & (d.bearer_state_label.astype(str) == "")
          & ~d.frequency.astype(str).isin(["rarely", "sometimes", "occasionally"]) & ~d.source.astype(str).isin(DROP)]
    d = d[~d.trait_group.astype(str).isin(["trait-size", "trait-presence"])]
    sp = d.taxon_name.str.extract(BIN)
    d = d.assign(species=(sp[0] + " " + sp[1]).str.lower(), flora=d.source.astype(str).map(lambda s: MERGE.get(s, s)))
    parts.append(d.dropna(subset=["species"])[["species", "flora", "entity_label", "trait_group", "quality_id"]].astype(str))
d = pd.concat(parts)
S = d.groupby(["species", "entity_label", "trait_group", "flora"]).quality_id.agg(lambda v: frozenset(x for s in v for x in s.split("|"))).reset_index()
multi = S.groupby(["species", "entity_label", "trait_group"]).flora.transform("nunique") > 1
S = S[multi]
G = S.merge(S, on=["species", "entity_label", "trait_group"], suffixes=("_a", "_b")); G = G[G.flora_a < G.flora_b]
G = G[[(a, b) not in copies for a, b in zip(G.flora_a, G.flora_b)]]
G["compatible"] = [bool(a & b) for a, b in zip(G.quality_id_a, G.quality_id_b)]
G["jacc"] = [len(a & b) / len(a | b) for a, b in zip(G.quality_id_a, G.quality_id_b)]
X = G.groupby(["entity_label", "trait_group"]).agg(species_pairs=("compatible", "size"), species=("species", "nunique"), share_a_value=("compatible", "mean"),
                                                   mean_jaccard=("jacc", "mean")).reset_index()
X = X[X.species_pairs >= 300].sort_values("share_a_value")
X.to_csv("tables/cross_generic.tsv", sep="\t", index=False, float_format="%.3f")
print(X.head(25).to_string()); print(X.tail(15).to_string())
print(G.groupby("trait_group").agg(n=("compatible", "size"), share=("compatible", "mean"), jacc=("jacc", "mean")))
