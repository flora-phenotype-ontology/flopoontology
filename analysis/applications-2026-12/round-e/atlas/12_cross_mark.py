#!/usr/bin/env python3
"""Task 3, separation of extraction error from disagreement between floras: agreement of two floras on a species when each
flora has exactly one statement of the trait, by the model-agreement mark of the two statements.
If floras disagreed only through extraction errors, pairs of statements that both models found would rarely disagree.
Output: tables/cross_by_mark.tsv
"""
import glob, gzip, csv, numpy as np, pandas as pd
exec(open("07_crossflora.py").read().split("# ---------- sizes")[0].split('"""', 2)[2])   # DROP, MERGE, REGION, prep, boot_ci
mark = {}
for p in sorted(glob.glob("ext/*.rec.tsv.gz")):
    if p.endswith("wfo.rec.tsv.gz"):
        continue
    with gzip.open(p, "rt") as f:
        r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE); next(r)
        for row in r:
            mark[row[0]] = row[5]
pairs = pd.read_csv("tables/cross_pairs.tsv", sep="\t"); copies = set(map(tuple, pairs[pairs["copy"]][["flora_a", "flora_b"]].values))
rows = []
c = prep(pd.read_parquet("slim/catst.parquet"))
c = c[(c.stage == "") & (c.bearer_state == "") & ~c.frequency.isin(["rarely", "sometimes", "occasionally"]) & (c.trait != "woody_word")]
c = c[c.groupby(["species", "trait", "flora"]).record.transform("size") == 1].assign(mark=lambda d: d.record.map(mark).fillna(""))
C = c.merge(c, on=["species", "trait"], suffixes=("_a", "_b")); C = C[C.flora_a < C.flora_b]
C = C[[(a, b) not in copies for a, b in zip(C.flora_a, C.flora_b)]]
C["ok"] = [bool(set(a.split("|")) & set(b.split("|"))) for a, b in zip(C.values_a, C.values_b)]
C["cls"] = np.where((C.mark_a == "both") & (C.mark_b == "both"), "both statements found by both models",
                    np.where((C.mark_a == "qwen_only") | (C.mark_b == "qwen_only"), "one or both found by Qwen only", "not marked"))
for (tr, k), s in list(C.groupby(["trait", "cls"])) + [(("all categorical traits", k), s) for k, s in C.groupby("cls")]:
    if len(s) >= 30:
        lo, hi = boot_ci(s.ok); rows.append({"trait": tr, "marks": k, "species_pairs": len(s), "agree": s.ok.mean(), "lo": lo, "hi": hi})
n = prep(pd.read_parquet("slim/numst.parquet")); n = n[(n.stage_label == "") & (n.bearer_state_label == "")]
n["hi"] = n.high_m.fillna(n.low_m); n = n[n.hi > 0]
n = n[n.groupby(["species", "trait", "flora"]).record.transform("size") == 1].assign(mark=lambda d: d.record.map(mark).fillna(""))
N = n.merge(n, on=["species", "trait"], suffixes=("_a", "_b")); N = N[N.flora_a < N.flora_b]
N = N[[(a, b) not in copies for a, b in zip(N.flora_a, N.flora_b)]]
N["ok"] = np.abs(np.log10(N.hi_a / N.hi_b)) <= np.log10(2) + 1e-9
N["cls"] = np.where((N.mark_a == "both") & (N.mark_b == "both"), "both statements found by both models",
                    np.where((N.mark_a == "qwen_only") | (N.mark_b == "qwen_only"), "one or both found by Qwen only", "not marked"))
for (tr, k), s in list(N.groupby(["trait", "cls"])) + [(("all sizes (maxima within a factor of 2)", k), s) for k, s in N.groupby("cls")]:
    if len(s) >= 30:
        lo, hi = boot_ci(s.ok); rows.append({"trait": tr, "marks": k, "species_pairs": len(s), "agree": s.ok.mean(), "lo": lo, "hi": hi})
T = pd.DataFrame(rows); T.to_csv("tables/cross_by_mark.tsv", sep="\t", index=False, float_format="%.4f")
pd.set_option("display.width", 200); print(T.to_string())
