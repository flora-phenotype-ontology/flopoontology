#!/usr/bin/env python3
"""Task 4: what the ontology form answers that a trait matrix or a string match does not.

Records: slim/all.parquet (not blocked). Hierarchy: rdfs:subClassOf between PO, PATO and FLOPO classes as served by the atlas
SPARQL endpoint (tmp/subclass.tsv, fetched by sparql.sh; 38,346 edges). A "string match" looks for the query word in the label of
the stated quality (what a value column of a matrix holds). Outputs: tables/onto_recall.tsv, onto_queries.tsv, onto_absent.tsv.
"""
import collections, re, numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq
pa.set_cpu_count(1)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)
kids = collections.defaultdict(set)
for line in open("tmp/subclass.tsv").read().splitlines()[1:]:
    c, s = (x.strip("<>").rsplit("/", 1)[-1].replace("_", ":") for x in line.split("\t"))
    kids[s].add(c)


def desc(root):
    out, todo = set(), [root]
    while todo:
        x = todo.pop()
        if x not in out:
            out.add(x); todo.extend(kids.get(x, ()))
    return out


d = pq.read_table("slim/all.parquet", columns=["taxon", "source", "status", "negated", "entity_id", "entity_label", "quality_id", "quality_label", "organ_group",
                                               "pattern", "frequency", "stage_label", "bearer_state_label", "low_m", "high_m", "unit_symbol", "low", "high"], use_threads=False).to_pandas()
d = d[d.status != "blocked"]
for c in ("entity_id", "entity_label", "quality_id", "quality_label", "organ_group", "pattern", "frequency", "stage_label", "bearer_state_label", "source", "unit_symbol"):
    d[c] = d[c].astype(str)
pos = d[~d.negated]
print("records", len(d), "taxa", d.taxon.nunique())
# quality ids per record can be A|B: explode once for the value records
val = pos[pos.low.isna() & pos.high.isna()][["taxon", "entity_id", "entity_label", "organ_group", "quality_id", "quality_label", "bearer_state_label"]]
ql = val.assign(q=val.quality_id.str.split("|"), l=val.quality_label.str.split("|"))
ql = ql[ql.q.map(len) == ql.l.map(len)].explode(["q", "l"])
print("value statements", len(val), "value mentions", len(ql))

QUERIES = [  # name, organ filter (None, organ group or set of entity ids), root class, query words for the string match
    ("leaf with hairs (any kind)", "organ-leaf", "PATO:0000454", ["hairy"]),
    ("leaf with hairs (any kind); word 'pubescent'", "organ-leaf", "PATO:0000454", ["pubescent"]),
    ("abaxial leaf surface with hairs", {"PO:0000049", "PO:0006019"}, "PATO:0000454", ["hairy"]),
    ("flower part yellow", "organ-flower", "FLOPO:0988004", ["yellow"]),
    ("fruit red", "organ-fruit", "FLOPO:0988001", ["red"]),
    ("leaf lobed", "organ-leaf", "PATO:0001979", ["lobed"]),
    ("leaf margin serrated (any kind of teeth)", "organ-leaf", "PATO:0001206", ["serrat"]),
    ("leaf pinnate (any degree)", "organ-leaf", "PATO:0000410", ["pinnate"]),
]
rows = []
for name, organ, root, words in QUERIES:
    s = ql[ql.organ_group == organ] if isinstance(organ, str) else ql[ql.entity_id.isin(organ)]
    D = desc(root)
    h = s[s.q.isin(D)]
    rx = re.compile("|".join(words))
    m = s[s.l.map(lambda x: bool(rx.search(x)))]
    exact = s[s.q == root]
    H, M, E = set(h.taxon), set(m.taxon), set(exact.taxon)
    labs = h.groupby("l").taxon.nunique().sort_values(ascending=False)
    extra = m[~m.q.isin(D)].groupby("l").taxon.nunique().sort_values(ascending=False)
    rows.append({"query": name, "root": root, "classes_below_root_used": h.q.nunique(), "taxa_hierarchy": len(H), "taxa_exact_class": len(E), "taxa_string": len(M),
                 "string_recall_of_hierarchy": len(H & M) / len(H), "exact_class_recall": len(E) / len(H), "string_only_taxa": len(M - H),
                 "gain_factor_over_string": len(H) / max(1, len(H & M)),
                 "top_values_found": "; ".join(f"{k} {v}" for k, v in labs.head(6).items()),
                 "string_matches_outside_class": "; ".join(f"{k} {v}" for k, v in extra.head(4).items())})
Rr = pd.DataFrame(rows); Rr.to_csv("tables/onto_recall.tsv", sep="\t", index=False, float_format="%.4f"); print(Rr.to_string())
# hair words that are not below 'hairy' in the hierarchy (gap of the hierarchy itself)
pil = desc("PATO:0000066") - desc("PATO:0000454") - {"PATO:0000453", "PATO:0000066"}
g = ql[(ql.organ_group == "organ-leaf") & ql.q.isin(pil)]
print("leaf pilosity values not below 'hairy':", g.groupby("l").taxon.nunique().sort_values(ascending=False).head(12).to_dict(), "taxa", g.taxon.nunique(),
      "taxa added to the 'hairy' answer", len(set(g.taxon) - set(ql[(ql.organ_group == "organ-leaf") & ql.q.isin(desc("PATO:0000454"))].taxon)))

out = []
# bearer hierarchy: glabrous phyllome (leaf, bract, sepal, petal ...)
ph = desc("PO:0006001")
g = val[val.entity_id.isin(ph) & val.quality_id.str.contains("PATO:0000453")]
out.append(("taxa with a glabrous phyllome (PO class 'phyllome' and its %d subclasses in use)" % g.entity_id.nunique(), g.taxon.nunique(),
            "; ".join(f"{k} {v}" for k, v in g.groupby("entity_label").taxon.nunique().sort_values(ascending=False).head(6).items())))
out.append(("  of these, the bearer label contains 'leaf'", g[g.entity_label.str.contains("leaf")].taxon.nunique(), ""))
# absence
ab = d[d.pattern.str.startswith("15")]
out.append(("records that state a part absent", len(ab), "")); out.append(("taxa with a part stated absent", ab.taxon.nunique(), ""))
A = ab.groupby("entity_label").taxon.nunique().sort_values(ascending=False)
A.head(40).to_csv("tables/onto_absent.tsv", sep="\t", header=["taxa"])
out.append(("most frequent absent parts", "", "; ".join(f"{k} {v}" for k, v in A.head(10).items())))
per = desc("PO:0025395") | {"PO:0009032", "PO:0009031", "PO:0009059", "PO:0009060", "PO:0009058"}
out.append(("taxa with petals, corolla or perianth stated absent", ab[ab.entity_label.str.fullmatch("petal|corolla|perianth|tepal")].taxon.nunique(), ""))
# absent part that also has a measurement, count or quality in the same flora / in another flora
key = ab[["taxon", "entity_id", "source"]].drop_duplicates()
desc_ = pos[pos.entity_id.isin(set(key.entity_id)) & ~pos.pattern.str.startswith("23")][["taxon", "entity_id", "source", "low", "frequency", "bearer_state_label", "stage_label"]]
j = key.merge(desc_, on=["taxon", "entity_id"], suffixes=("_abs", "_desc"))
same = j[j.source_abs == j.source_desc]
out.append(("taxa where a part is stated absent and the same flora describes that part (rule; candidates for contradiction)", same.taxon.nunique(), ""))
out.append(("  with a measurement or count of the absent part", same[same.low.notna()].taxon.nunique(), ""))
out.append(("  where neither statement is qualified (frequency, stage, state)", same[(same.frequency == "") & (same.bearer_state_label == "") & (same.stage_label == "")].taxon.nunique(), ""))
out.append(("taxa where one flora states a part absent and another flora describes it", j[j.source_abs != j.source_desc].taxon.nunique(), ""))
# ranges inside ranges
n = pos[(pos.entity_id.isin(["PO:0020039", "PO:0025034"])) & (pos.quality_id == "PATO:0000122") & pos.low_m.notna() & pos.high_m.notna() & (pos.bearer_state_label == "") & (pos.stage_label == "")]
r = n.groupby("taxon").agg(lo=("low_m", "min"), hi=("high_m", "max"))
out.append(("taxa with a leaf length range (both bounds)", len(r), ""))
out.append(("  range wholly within 2-5 cm (OWL: length some decimal[>=0.02, <=0.05] subsumes the class)", int(((r.lo >= 0.02 - 1e-12) & (r.hi <= 0.05 + 1e-12)).sum()), ""))
out.append(("  maximum <= 5 cm (what a matrix of maxima answers)", int((r.hi <= 0.05 + 1e-12).sum()), ""))
out.append(("  range overlaps 2-5 cm", int(((r.lo <= 0.05) & (r.hi >= 0.02)).sum()), ""))
# congeners: species whose leaf-length range lies wholly inside that of another species of the genus
tn = pq.read_table("slim/all.parquet", columns=["taxon", "taxon_name"], use_threads=False).to_pandas().drop_duplicates("taxon").set_index("taxon").taxon_name
r["genus"] = tn.reindex(r.index).str.split().str[0].values
inside = 0; tot = 0
for gname, s in r.groupby("genus"):
    if len(s) < 2 or len(s) > 400:
        continue
    lo, hi = s.lo.values, s.hi.values
    c = (lo[:, None] >= lo[None, :]) & (hi[:, None] <= hi[None, :]) & ((lo[:, None] > lo[None, :]) | (hi[:, None] < hi[None, :]))
    inside += int(c.any(1).sum()); tot += len(s)
out.append(("species (genera with 2-400 species with ranges) whose leaf length range lies strictly within that of a congener", inside, f"of {tot}"))
# qualified statements
for lab, mask in (("statements qualified 'rarely', 'sometimes' or 'occasionally'", d.frequency.isin(["rarely", "sometimes", "occasionally"])),
                  ("statements qualified 'usually' or 'often'", d.frequency.isin(["usually", "often"])),
                  ("statements tied to a developmental stage", d.stage_label != ""),
                  ("statements tied to a state of the part (young, basal, mature ...)", d.bearer_state_label != ""),
                  ("statements about young or juvenile parts", d.bearer_state_label.str.contains("young|juvenile|immature"))):
    out.append((lab, int(mask.sum()), f"{d[mask].taxon.nunique()} taxa"))
hairy = desc("PATO:0000454")
y = pos[(pos.organ_group == "organ-leaf") & pos.bearer_state_label.str.contains("young|juvenile|immature") & pos.quality_id.map(lambda s: any(q in hairy for q in s.split("|")))]
gl = pos[(pos.organ_group == "organ-leaf") & pos.bearer_state_label.str.contains("mature|old|adult") & ~pos.bearer_state_label.str.contains("immature") & pos.quality_id.str.contains("PATO:0000453")]
out.append(("taxa whose young leaves are hairy", y.taxon.nunique(), "")); out.append(("  and whose mature or old leaves are stated glabrous", len(set(y.taxon) & set(gl.taxon)), ""))
allgl = pos[(pos.organ_group == "organ-leaf") & (pos.bearer_state_label == "") & pos.quality_id.str.contains("PATO:0000453")]
out.append(("  young leaves hairy and leaves (unqualified) glabrous: consistent only because the state is kept", len(set(y.taxon) & set(allgl.taxon)), ""))
Q = pd.DataFrame(out, columns=["query", "answer", "detail"]); Q.to_csv("tables/onto_queries.tsv", sep="\t", index=False); print(Q.to_string())
