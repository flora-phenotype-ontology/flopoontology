#!/usr/bin/env python3
"""Task 6 (pending statements) and statements per description by flora (part of task 5).

Input: ext/*.pend.tsv.gz and ext/*.desc.tsv.gz (01_extract.py). A missing term is the transcribed quality word of a statement
pending for "no ontology term for quality", or the transcribed part word of one pending for "missing or unsupported bearer".
Outputs: tables/pending_reasons.tsv, pending_curve.tsv, pending_top_terms.tsv, desc_by_flora.tsv, desc_by_language.tsv
"""
import glob, numpy as np, pandas as pd
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
P = pd.concat([pd.read_csv(f, sep="\t", quoting=3, dtype=str, keep_default_na=False).assign(flora=f.split("/")[-1][:-12]) for f in sorted(glob.glob("ext/*.pend.tsv.gz"))])
P["n"] = P.n.astype(int)
P["reason0"] = P.reason.str.split(":").str[0]
tot = P.n.sum()
R = P.groupby("reason0").n.sum().sort_values(ascending=False).rename("statements").to_frame(); R["share"] = R.statements / tot
R.to_csv("tables/pending_reasons.tsv", sep="\t", float_format="%.4f"); print("pending statements", tot, "floras", P.flora.nunique()); print(R.head(14))
UNIT = {"mm", "cm", "m", "dm", "x", "µm", "um", "per node", "%", "times", "×", ""}
q = P[P.reason0 == "no_ontology_term_for_quality"].groupby("quality").agg(n=("n", "sum"), floras=("flora", "nunique")).sort_values("n", ascending=False)
b = P[P.reason0 == "missing_or_unsupported_bearer"].groupby("part").agg(n=("n", "sum"), floras=("flora", "nunique")).sort_values("n", ascending=False)
art = b[b.index.isin(UNIT)].n.sum()
print("missing-part statements whose 'part' is a unit or empty (artefact of transcription):", art, art / b.n.sum())
b2 = b[~b.index.isin(UNIT)]
q["kind"] = "quality"; b2 = b2.assign(kind="part")
both = pd.concat([q.rename_axis("term").reset_index(), b2.rename_axis("term").reset_index()]).sort_values("n", ascending=False).reset_index(drop=True)
both.head(200).to_csv("tables/pending_top_terms.tsv", sep="\t", index=False)
print(both.head(50).to_string())
rows = []
for k in (1, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000):
    rows.append({"top_terms": k, "quality_terms_share_of_missing_quality": q.n.head(k).sum() / q.n.sum(), "part_terms_share_of_missing_part": b2.n.head(k).sum() / b2.n.sum(),
                 "both_share_of_term_gaps": both.n.head(k).sum() / both.n.sum(), "both_share_of_all_pending": both.n.head(k).sum() / tot,
                 "statements": int(both.n.head(k).sum())})
C = pd.DataFrame(rows); C.to_csv("tables/pending_curve.tsv", sep="\t", index=False, float_format="%.4f"); print(C.to_string())
print("distinct missing quality words", len(q), "used once", (q.n == 1).sum(), "statements in words used once", q.n[q.n == 1].sum() / q.n.sum(),
      "; distinct missing part words", len(b2), "used once", (b2.n == 1).sum(), b2.n[b2.n == 1].sum() / b2.n.sum())
for name, t in (("quality", q), ("part", b2)):
    need = np.searchsorted(np.cumsum(t.n.values) / t.n.sum(), [0.5, 0.8, 0.9]) + 1
    print(name, "terms needed for 50/80/90% of the statements:", need.tolist())
# compound words: "ovate-lanceolate", "3-sided", "5-merous": hyphenated or numeric
hy = q[q.index.str.contains(r"-|\d")].n.sum() / q.n.sum(); print("missing quality statements whose word is hyphenated or contains a number:", round(hy, 3))

D = pd.concat([pd.read_csv(f, sep="\t", quoting=3, dtype=str, keep_default_na=False) for f in sorted(glob.glob("ext/*.desc.tsv.gz"))])
for c in ("chars", "accepted", "review", "blocked", "pending", "statements"):
    D[c] = D[c].astype(int)
D["ann"] = D.accepted + D.review
D = D[D.chars > 0]


def summ(g):
    return pd.Series({"descriptions": len(g), "median_characters": g.chars.median(), "median_annotations": g.ann.median(), "mean_annotations": g.ann.mean(),
                      "annotations_per_1000_characters": 1000 * g.ann.sum() / g.chars.sum(), "pending_share": g.pending.sum() / max(1, (g.pending.sum() + g.ann.sum() + g.blocked.sum())),
                      "descriptions_without_annotation": (g.ann == 0).mean()})


F = D.groupby("flora").apply(summ).sort_values("descriptions", ascending=False); F.to_csv("tables/desc_by_flora.tsv", sep="\t", float_format="%.3f"); print(F.to_string())
L = D.groupby("language").apply(summ).sort_values("descriptions", ascending=False); L.to_csv("tables/desc_by_language.tsv", sep="\t", float_format="%.3f"); print(L.to_string())
print("all", summ(D).to_dict())
