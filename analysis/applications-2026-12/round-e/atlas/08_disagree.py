#!/usr/bin/env python3
"""Task 1: anatomy of the disagreements between atlas statements and GIFT, TRY and AusTraits.

Unit: one atlas statement about a species and trait that has a value the reference can express, for a species the reference
covers. A statement agrees when one of its values is one of the reference values. Every disagreeing statement gets one class
by the first rule that applies (function explain). Marks (found by both models / by Qwen only) come from ext/*.rec.tsv.gz.
Outputs in tables/: dis_by_*.tsv, dis_classes.tsv, dis_mark.tsv, dis_mark_sizes.tsv, dis_logit.txt, dis_statements.parquet
"""
import glob, gzip, csv, re, sys
import numpy as np, pandas as pd, pyarrow as pa
pa.set_cpu_count(1)
rng = np.random.default_rng(3)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 300)

# ---- marks and language per record
mark, lang = {}, {}
have = []
for p in sorted(glob.glob("ext/*.rec.tsv.gz")):
    fl = p.split("/")[-1][:-11]
    try:
        with gzip.open(p, "rt") as f:
            r = csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
            next(r)
            for row in r:
                mark[row[0]] = row[5]; lang[row[0]] = row[3]
        have.append(fl)
    except EOFError:
        print("incomplete:", fl)
print("marks for", len(have), "floras,", len(mark), "records")

c = pd.read_parquet("slim/catst.parquet")
c["mark"] = c.record.map(mark).fillna("no table").replace("", "not compared")
c["language"] = c.record.map(lang).fillna("")
c.loc[c.source == "eflora-foc", "language"] = "en (translated from Chinese)"
num = pd.read_parquet("slim/numst.parquet")
hmax = num[num.trait == "height"].assign(hi=lambda d: d.high_m.fillna(d.low_m)).groupby("species").hi.max()

ref = pd.read_csv("refs/cat.tsv", sep="\t")
REF = {(r, t): d.set_index("species")["values"].map(lambda s: frozenset(s.split("|"))).to_dict() for (r, t), d in ref.groupby(["ref", "trait"])}

# atlas statement -> trait and values in the vocabulary of each reference
def variants(row_trait, vals):
    """yield (trait, values) for the comparison traits one statement supports"""
    v = set(vals)
    if row_trait == "habit":
        yield "habit", v
        w = ({"non-woody"} if "herb" in v else set()) | ({"woody"} if v & {"shrub", "tree"} else set())
        if w:
            yield "woodiness", w
        if "climber" in v:
            yield "climber", {"climber"}
    elif row_trait == "woody_word":
        yield "woodiness", {"woody"}
    else:
        yield row_trait, v


VOCAB = {("gift", "habit"): {"herb", "shrub", "tree"}, ("try", "habit"): {"herb", "shrub", "tree"},
         ("austraits", "habit"): {"herb", "shrub", "tree", "climber"}}
rows = []
for r in c.itertuples(index=False):
    vals = r.values.split("|")
    for trait, v in variants(r.trait, vals):
        for refname in ("gift", "try", "austraits"):
            R = REF.get((refname, trait))
            if R is None or r.species not in R:
                continue
            vv = set(v)
            if trait == "habit" and refname == "austraits" and "subshrub" in vv:
                vv = (vv - {"subshrub"}) | {"shrub"}
            voc = VOCAB.get((refname, trait))
            use = vv & voc if voc else vv
            if not use:
                continue
            rv = R[r.species]
            rows.append((r.record, refname, trait, r.species, r.family, r.source, r.language, r.mark, r.pattern, r.status, r.n_values, r.frequency,
                         r.stage, r.bearer_state, "|".join(sorted(vv)), "|".join(sorted(rv)), bool(use & rv), r.text))
S = pd.DataFrame(rows, columns=["record", "ref", "trait", "species", "family", "flora", "language", "mark", "pattern", "status", "n_values", "frequency",
                                "stage", "bearer_state", "atlas", "reference", "agree", "text"])
S["multi"] = S.n_values > 1
S["dis"] = ~S.agree
print(len(S), "statement x reference comparisons;", S.record.nunique(), "statements;", S.species.nunique(), "species")

# species-level agreement (any statement agrees), to compare with the published table
sp = S.groupby(["ref", "trait", "species"]).agree.any().groupby(["ref", "trait"]).agg(["size", "mean"])
st = S.groupby(["ref", "trait"]).agree.agg(["size", "mean"])
sp.columns = ["species", "species_agree"]; st.columns = ["statements", "statements_agree"]
sp.join(st).to_csv("tables/dis_by_trait.tsv", sep="\t", float_format="%.4f"); print(sp.join(st))

# ---- classification of the disagreements
any_agree = S.groupby(["ref", "trait", "species"]).agree.transform("any")
flora_agree = S.groupby(["ref", "trait", "species", "flora"]).agree.transform("any")
sub = set(c[(c.trait == "habit") & c["values"].str.contains("subshrub")].species) | set(c[c.trait == "woody_word"].species)
habits = c[c.trait == "habit"].groupby("species")["values"].agg(lambda v: set(x for s in v for x in s.split("|")))
DRY_INDEH = {"achene", "nut", "utricle", "caryopsis", "samara", "schizocarp"}; DRY_DEH = {"capsule", "follicle", "legume", "silique"}; FLESHY = {"berry", "drupe"}


def explain(r, anyag, flag):
    a, b, t = set(r.atlas.split("|")), set(r.reference.split("|")), r.trait
    txt = r.text.lower()
    if flag:
        return "A same flora also states the reference value"
    if anyag:
        return "B another flora states the reference value"
    if r.frequency in ("rarely", "sometimes", "occasionally") or r.stage or r.bearer_state:
        return "C statement is qualified (rarely, stage, part state)"
    h = hmax.get(r.species, np.nan)
    if t in ("habit", "woodiness"):
        if (a | b) <= {"tree", "shrub"}:
            if 2 <= h <= 10:
                return "D tree/shrub, atlas height 2-10 m"
            return "D tree/shrub, height outside 2-10 m" if h == h else "D tree/shrub, no atlas height"
        if (a | b) <= {"herb", "shrub", "woody", "non-woody", "subshrub"}:
            if r.species in sub or re.search(r"suffrut|subshrub|sub-shrub|woody at (the )?base|woody base|base woody|ligneous at base|sous-arbrisseau|suffrutex|shrublet|undershrub", txt):
                return "E herb/shrub, atlas also says subshrub or woody base"
            if h == h and h <= 1.0:
                return "E herb/shrub, atlas height <= 1 m"
            return "F herb/shrub or woody/non-woody, unexplained"
        if "climber" in a | b:
            return "G climber against self-supporting"
        return "H herb against tree"
    if t == "climber":
        if habits.get(r.species, set()) & {"herb", "shrub", "tree", "subshrub"} or re.search(r"scandent|scrambl|straggl|trailing|twining|sometimes|or |semi|sarmenteux|\bvine|liana|liane", txt):
            return "G climber: atlas also gives a self-supporting habit or a scrambling word"
        return "G climber, unexplained"
    if t == "life_span":
        if "biennial" in a | b:
            return "I adjacent life spans (biennial)"
        return "J annual against perennial"
    if t == "fruit_type":
        for grp, name in ((DRY_INDEH, "dry indehiscent"), (DRY_DEH, "dry dehiscent"), (FLESHY, "fleshy")):
            if a <= grp and b & grp:
                return "K fruit types of one group (%s)" % name
        return "L fruit types of different groups"
    if t == "leaf_persistence":
        return "M semi-evergreen wording" if re.search(r"semi|sub|tard|brief|late|persist", txt) else "N deciduous against evergreen"
    if t == "leaf_complexity":
        return "O 'pinnate' or 'simple' said of lobes, veins or other parts" if re.search(r"lob|pinnatifid|pinnatisect|dissect|divid|cleft|parted|foliolate|vein|nerv|hair", txt) else "P simple against compound"
    return "Q other"


D = S[S.dis].copy()
D["cls"] = [explain(r, a, f) for r, a, f in zip(D.itertuples(index=False), any_agree[S.dis], flora_agree[S.dis])]
S["cls"] = ""; S.loc[D.index, "cls"] = D.cls
S.to_parquet("tables/dis_statements.parquet", index=False)
GROUP = {"A": "flora gives several values", "B": "floras differ", "C": "qualified statement", "D": "definition (boundary)", "E": "definition (boundary)",
         "G": "definition (boundary)", "I": "definition (boundary)", "K": "definition (boundary)", "M": "definition (boundary)",
         "F": "unexplained contradiction", "H": "unexplained contradiction", "J": "unexplained contradiction", "L": "unexplained contradiction",
         "N": "unexplained contradiction", "P": "unexplained contradiction", "O": "grounding (word applied to another part)", "Q": "unexplained contradiction"}
D["group"] = D.cls.str[0].map(GROUP)
D.loc[D.cls.isin(["D tree/shrub, height outside 2-10 m", "D tree/shrub, no atlas height", "G climber, unexplained"]), "group"] = "unexplained contradiction"
t1 = D.groupby(["ref", "trait", "cls"]).size().rename("statements").reset_index()
t1["share_of_disagreements"] = t1.statements / t1.groupby(["ref", "trait"]).statements.transform("sum")
t1.to_csv("tables/dis_classes.tsv", sep="\t", index=False, float_format="%.4f")
t2 = D.groupby(["ref", "group"]).size().unstack(0).fillna(0).astype(int)
t2.loc["all disagreeing statements"] = t2.sum(); t2.loc["all compared statements"] = S.groupby("ref").size()
t2.to_csv("tables/dis_groups.tsv", sep="\t"); print(t2); print((t2 / t2.loc["all disagreeing statements"]).round(3))
# unique statements (a statement can meet three references): class by priority unexplained > others
print(D.drop_duplicates("record").group.value_counts(normalize=True).round(3))
# height of the tree/shrub conflicts against agreeing trees and shrubs
hs = S[(S.trait == "habit") & S.atlas.isin(["tree", "shrub"])].assign(h=lambda d: d.species.map(hmax))
hh = hs.groupby(["atlas", "agree"]).h.describe(percentiles=[.1, .25, .5, .75, .9]); hh.to_csv("tables/dis_height_boundary.tsv", sep="\t", float_format="%.2f"); print(hh)


# ---- strata
def strat(col, minn=200, extra=()):
    g = S.groupby(list(extra) + [col]).agg(statements=("dis", "size"), disagree=("dis", "mean"), species=("species", "nunique"))
    g = g[g.statements >= minn].reset_index()
    se = np.sqrt(g.disagree * (1 - g.disagree) / g.statements); g["lo"] = (g.disagree - 1.96 * se).clip(lower=0); g["hi"] = g.disagree + 1.96 * se
    g.to_csv(f"tables/dis_by_{col}{'_' + '_'.join(extra) if extra else ''}.tsv", sep="\t", index=False, float_format="%.4f")
    return g


for col in ("flora", "language", "family", "multi", "pattern", "status", "mark", "frequency"):
    g = strat(col); print(g.sort_values("disagree", ascending=False).head(45).to_string())
strat("mark", 50, ("ref",)); m = strat("mark", 50, ("ref", "trait")); print(m.to_string())
strat("multi", 50, ("ref", "trait"))
# the mark, with the unexplained contradictions only as the outcome
S["unexplained"] = False; S.loc[D.index[D.group == "unexplained contradiction"], "unexplained"] = True
S["hard"] = False; S.loc[D.index[~D.group.isin(["flora gives several values", "floras differ"])], "hard"] = True
mm = S[S.mark.isin(["both", "qwen_only"])]
u = mm.drop_duplicates(["record", "trait"]).groupby("mark").agg(statements=("dis", "size"), disagree=("dis", "mean"), unexplained=("unexplained", "mean"),
                                                                 not_stated_by_any_flora=("hard", "mean"))
u.to_csv("tables/dis_mark.tsv", sep="\t", float_format="%.4f"); print(u)
try:
    import statsmodels.formula.api as smf
    x = mm.assign(y=mm.dis.astype(int), q=(mm.mark == "qwen_only").astype(int), m2=mm.multi.astype(int))
    top = x.flora.value_counts(); x["fl"] = x.flora.where(x.flora.map(top) >= 500, "other")
    with open("tables/dis_logit.txt", "w") as f:
        x["tr"] = x.ref + ":" + x.trait; tc = x.tr.value_counts(); x["tr"] = x.tr.where(x.tr.map(tc) >= 300, "other")
        for name, form in (("mark only", "y ~ q"), ("mark + trait-by-reference + flora + several values", "y ~ q + C(tr) + C(fl) + m2")):
            fit = smf.logit(form, x).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": x.species.astype("category").cat.codes})
            ci = fit.conf_int().loc["q"]
            line = f"{name}: odds ratio of disagreement, Qwen-only against both = {np.exp(fit.params['q']):.2f} ({np.exp(ci[0]):.2f}-{np.exp(ci[1]):.2f}); n = {len(x)}, species = {x.species.nunique()}"
            print(line); f.write(line + "\n")
        x2 = x.assign(y=mm.unexplained.astype(int))
        fit = smf.logit("y ~ q + C(tr) + C(fl) + m2", x2).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": x2.species.astype("category").cat.codes})
        ci = fit.conf_int().loc["q"]
        line = f"outcome unexplained contradiction, same covariates: OR = {np.exp(fit.params['q']):.2f} ({np.exp(ci[0]):.2f}-{np.exp(ci[1]):.2f})"
        print(line); f.write(line + "\n")
except Exception as e:
    print("logit failed", e)

# ---- sizes by mark: the statement's upper bound against the reference maximum (GIFT max; TRY largest single, non-derived datasets)
num["mark"] = num.record.map(mark).fillna("no table").replace("", "not compared")
num["hi"] = num.high_m.fillna(num.low_m)
m = pd.read_csv("refs/meas.tsv", sep="\t", dtype=str, keep_default_na=False); m["value_m"] = m.value_m.astype(float)
refmax = {"gift": m[(m.ref == "gift") & (m.kind == "max")].groupby(["species", "trait"]).value_m.max(),
          "try": m[(m.ref == "try") & (m.basis == "") & m.kind.isin(["Single", "Maximum"])].groupby(["species", "trait"]).value_m.max(),
          "austraits": m[(m.ref == "austraits") & (m.kind == "maximum")].groupby(["species", "trait"]).value_m.max()}
rows = []
q = num[(num.stage_label == "") & (num.bearer_state_label == "") & (num.hi > 0)]
for rn, rm in refmax.items():
    j = q.join(rm.rename("refv"), on=["species", "trait"], how="inner")
    j["err"] = np.abs(np.log10(j.hi / j.refv)); j["out2"] = j.err > np.log10(2) + 1e-9; j["out10"] = j.err > 1 - 1e-9
    j["unit_slip"] = np.isclose(j.err, 1, atol=0.02) | np.isclose(j.err, 2, atol=0.02) | np.isclose(j.err, 3, atol=0.02)
    for (tr, mk), s in j.groupby(["trait", "mark"]):
        if len(s) >= 50:
            rows.append({"ref": rn, "trait": tr, "mark": mk, "statements": len(s), "species": s.species.nunique(), "beyond_factor_2": s.out2.mean(),
                         "beyond_factor_10": s.out10.mean(), "factor_10_100_1000": s.unit_slip.mean(), "median_factor": 10 ** s.err.median()})
    for mk, s in j.groupby("mark"):
        rows.append({"ref": rn, "trait": "all sizes", "mark": mk, "statements": len(s), "species": s.species.nunique(), "beyond_factor_2": s.out2.mean(),
                     "beyond_factor_10": s.out10.mean(), "factor_10_100_1000": s.unit_slip.mean(), "median_factor": 10 ** s.err.median()})
Z = pd.DataFrame(rows); Z.to_csv("tables/dis_mark_sizes.tsv", sep="\t", index=False, float_format="%.4f"); print(Z[Z.trait == "all sizes"].to_string()); print(Z[Z.ref == "gift"].to_string())
