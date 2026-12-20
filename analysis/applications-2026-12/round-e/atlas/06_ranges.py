#!/usr/bin/env python3
"""Task 2: do individual measurements fall inside the range a flora states?

Atlas: size statements of a species (slim/numst.parquet; accepted and review, not negated), without statements tied to a
stage or a state of the bearer (juvenile, basal, ...). Three ranges per species and trait:
  pooled      [smallest lower bound, largest upper bound] over all floras, typical values only
  pooled_ext  the same with the bracketed extremes "(1-)2-5(-8)"
  single      species with exactly one statement that gives both bounds (one flora, one sentence): that range
Measurements: TRY 7 records of value kind "Single" from datasets that do not copy flora values (35 datasets left out),
ErrorRisk <= 4, no duplicates; AusTraits 7.0.0 value_type raw, basis field, entity individual.
A strict set keeps species x dataset groups with at least 5 single records (replicated measurements, not compiled values).
Output: tables/ranges_*.tsv; intervals are 95% bootstrap intervals over species (1,000 samples).
"""
import numpy as np, pandas as pd, pyarrow as pa, json
pa.set_cpu_count(1)
rng = np.random.default_rng(1)
TR = ["height", "leaf_length", "leaf_width", "seed_length", "fruit_length", "fruit_width", "petal_length"]
EPS = 1e-9

n = pd.read_parquet("slim/numst.parquet")
n = n[(n.stage_label == "") & (n.bearer_state_label == "")]
n["lo"] = n.low_m; n["hi"] = n.high_m.fillna(n.low_m)
n["lo_x"] = n[["low_m", "min_ext_m"]].min(axis=1); n["hi_x"] = n[["hi", "max_ext_m"]].max(axis=1)
n = n[(n.hi > 0)]
g = n.groupby(["species", "trait"])
A = pd.DataFrame({"lo": g.lo.min(), "hi": g.hi.max(), "lo_x": g.lo_x.min(), "hi_x": g.hi_x.max(), "n_st": g.size(),
                  "n_src": g.source.nunique(), "any_lo": g.lo.apply(lambda s: s.notna().all())}).reset_index()
print("atlas species per trait", A.groupby("trait").size().to_dict())

m = pd.read_csv("refs/meas.tsv", sep="\t", dtype={"dataset": str, "basis": str, "kind": str}, keep_default_na=False)
m["value_m"] = m.value_m.astype(float)
t = m[(m.ref == "try") & (m.kind == "Single") & (m.basis == "")].copy(); t["set"] = "TRY single"
a = m[(m.ref == "austraits") & (m.kind == "raw") & m.basis.str.startswith("field|") & m.basis.str.contains(r"\|individual\|")].copy(); a["set"] = "AusTraits raw field"
M = pd.concat([t, a]); M = M[M.trait.isin(TR)]
cnt = M.groupby(["set", "species", "trait", "dataset"]).value_m.transform("size")
M["strict"] = cnt >= 5
M.to_parquet("tmp/meas_single.parquet", index=False)
print("measurements", M.groupby(["set", "trait"]).size().to_dict())


def boot(df, cols):
    """share of measurements per class with a species-cluster bootstrap"""
    sp = df.species.values; u, inv = np.unique(sp, return_inverse=True)
    X = np.stack([np.bincount(inv, weights=df[c].values.astype(float), minlength=len(u)) for c in cols] + [np.bincount(inv, minlength=len(u))])
    est = X[:-1].sum(1) / X[-1].sum()
    idx = rng.integers(0, len(u), (1000, len(u)))
    b = X[:, idx].sum(2); b = b[:-1] / b[-1]
    return est, np.percentile(b, 2.5, axis=1), np.percentile(b, 97.5, axis=1)


rows = []
J = M.merge(A, on=["species", "trait"])
J.to_parquet("tmp/meas_joined.parquet", index=False)
for setname in ["TRY single", "AusTraits raw field"]:
    for strict in (False, True):
        for kind in ("pooled", "pooled_ext", "single"):
            for tr in TR:
                d = J[(J.set == setname) & (J.trait == tr)]
                if strict:
                    d = d[d.strict]
                if kind == "single":
                    d = d[(d.n_st == 1)]
                lo, hi = (d.lo_x, d.hi_x) if kind == "pooled_ext" else (d.lo, d.hi)
                d = d.assign(above=(d.value_m > hi * (1 + EPS)), below=(lo.notna() & (d.value_m < lo * (1 - EPS))), nolow=lo.isna())
                d["inside"] = ~d.above & ~d.below & ~d.nolow
                d["under_max"] = ~d.above
                two = d[~d.nolow]
                if len(d) < 30:
                    continue
                r = {"measurements": setname, "replicated_only": strict, "range": kind, "trait": tr, "species": d.species.nunique(), "n": len(d),
                     "species_two_bounds": two.species.nunique(), "n_two_bounds": len(two)}
                e, l, h = boot(d, ["under_max"]); r.update(under_max=e[0], under_max_lo=l[0], under_max_hi=h[0])
                if len(two) >= 30:
                    e, l, h = boot(two, ["inside", "below", "above"])
                    for k, c in enumerate(["inside", "below", "above"]):
                        r.update({c: e[k], c + "_lo": l[k], c + "_hi": h[k]})
                    # per species: share inside for species with >= 5 measurements
                    ps = two.groupby("species").agg(k=("inside", "size"), s=("inside", "mean"))
                    ps = ps[ps.k >= 5]
                    r.update(species_5plus=len(ps), median_species_share_inside=ps.s.median() if len(ps) else np.nan,
                             species_all_inside=(ps.s == 1).mean() if len(ps) else np.nan,
                             species_mean_inside=((np.log(two.groupby("species").value_m.mean()) >= np.log(two.groupby("species").lo.first()) - EPS) &
                                                  (np.log(two.groupby("species").value_m.mean()) <= np.log(two.groupby("species").hi.first()) + EPS)).mean())
                    # how far outside: median factor beyond the bound
                    ab = two[two.above]; be = two[two.below]
                    hi_ = (ab.hi_x if kind == "pooled_ext" else ab.hi); lo_ = (be.lo_x if kind == "pooled_ext" else be.lo)
                    r.update(median_factor_above=(ab.value_m / hi_).median(), median_factor_below=(lo_ / be.value_m).median(),
                             within_25pct=((two.value_m <= (two.hi_x if kind == "pooled_ext" else two.hi) * 1.25) &
                                           (two.value_m >= (two.lo_x if kind == "pooled_ext" else two.lo) / 1.25)).mean())
                rows.append(r)
T = pd.DataFrame(rows); T.to_csv("tables/ranges_inside.tsv", sep="\t", index=False, float_format="%.4f")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(T[(T.range != "x")][["measurements", "replicated_only", "range", "trait", "species_two_bounds", "n_two_bounds", "inside", "inside_lo", "inside_hi", "below", "above", "under_max", "median_species_share_inside", "species_mean_inside", "within_25pct"]].to_string())

# width of the flora range against the spread of measurements (species with >= 20 replicated measurements)
rows = []
d = J[(J.set == "TRY single") & J.lo.notna() & (J.lo > 0)]
for tr in TR:
    s = d[d.trait == tr].groupby("species").agg(k=("value_m", "size"), p5=("value_m", lambda v: np.percentile(v, 5)), p95=("value_m", lambda v: np.percentile(v, 95)),
                                                lo=("lo", "first"), hi=("hi", "first"), med=("value_m", "median"))
    s = s[(s.k >= 20) & (s.p5 > 0)]
    if len(s) < 10:
        continue
    fw = np.log10(s.hi / s.lo); mw = np.log10(s.p95 / s.p5)
    rows.append({"trait": tr, "species": len(s), "median_flora_range_factor": 10 ** fw.median(), "median_measured_p5_p95_factor": 10 ** mw.median(),
                 "spearman_widths": pd.Series(fw).corr(pd.Series(mw), method="spearman"),
                 "share_flora_range_wider": (fw > mw).mean(), "share_median_inside": ((s.med >= s.lo) & (s.med <= s.hi)).mean()})
W = pd.DataFrame(rows); W.to_csv("tables/ranges_width.tsv", sep="\t", index=False, float_format="%.3f"); print(W.to_string())
