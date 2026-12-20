#!/usr/bin/env python3
"""Panels for the atlas part: (a) individual measurements against the flora range, (b) classes of disagreement with curated
databases, (c) disagreement by model-agreement mark. Two files: fig/ranges_panel (89 mm wide) and fig/disagreement_panels (183 mm wide); 7 pt sans serif. Reads tables/.
"""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 7, "font.family": "sans-serif", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, GREEN, GREY, VERM, PURPLE, YELLOW = "#0072B2", "#E69F00", "#009E73", "#999999", "#D55E00", "#CC79A7", "#F0E442"   # Okabe-Ito
fig, a0 = plt.subplots(figsize=(89 / 25.4, 62 / 25.4)); ax = [a0, None, None]

# (a)
T = pd.read_csv("tables/ranges_inside.tsv", sep="\t")
t = T[(T.measurements == "TRY single") & (~T.replicated_only) & (T.range == "pooled")].set_index("trait")
s = T[(T.measurements == "TRY single") & (~T.replicated_only) & (T.range == "single")].set_index("trait")
order = [x for x in ["height", "leaf_length", "leaf_width", "seed_length", "fruit_length", "fruit_width"] if x in t.index][::-1]
names = {"height": "Plant height", "leaf_length": "Leaf length", "leaf_width": "Leaf width", "seed_length": "Seed length", "fruit_length": "Fruit length", "fruit_width": "Fruit width"}
y = np.arange(len(order)); a = ax[0]
b = t.loc[order, "below"].values; i = t.loc[order, "inside"].values; u = t.loc[order, "above"].values
a.barh(y, b, color=ORANGE, height=0.62, label="below the range"); a.barh(y, i, left=b, color=BLUE, height=0.62, label="inside")
a.barh(y, u, left=b + i, color=VERM, height=0.62, label="above")
a.errorbar(b + i, y, xerr=[t.loc[order, "inside"].values - t.loc[order, "inside_lo"].values, t.loc[order, "inside_hi"].values - t.loc[order, "inside"].values],
           fmt="none", ecolor="black", elinewidth=0.6, capsize=1.5)
a.set_yticks(y); a.set_yticklabels([f"{names[o]}\n{int(t.loc[o, 'species_two_bounds']):,} species" for o in order])
a.set_xlim(0, 1); a.set_xlabel("Share of single field measurements (TRY)\nagainst the range the floras state")
a.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(-0.02, 1.0), handlelength=1, columnspacing=1)

fig.subplots_adjust(left=0.27, right=0.97, bottom=0.24, top=0.88)
fig.savefig("fig/ranges_panel.pdf"); fig.savefig("fig/ranges_panel.png", dpi=300)

fig, (a1, a2) = plt.subplots(1, 2, figsize=(183 / 25.4, 62 / 25.4), gridspec_kw={"width_ratios": [1, 1]}); ax = [None, a1, a2]
# (b)
G = pd.read_csv("tables/dis_groups.tsv", sep="\t", index_col=0)
cls = ["flora gives several values", "floras differ", "definition (boundary)", "qualified statement", "grounding (word applied to another part)", "unexplained contradiction"]
lab = ["same flora also states\nthe database value", "another flora states it", "boundary of a definition", "qualified statement", "word applied to\nanother part", "unexplained"]
col = [BLUE, GREEN, ORANGE, YELLOW, PURPLE, VERM]
refs = ["gift", "try", "austraits"]; rn = {"gift": "GIFT", "try": "TRY", "austraits": "AusTraits"}
a = ax[1]; bottom = np.zeros(3)
tot = G.loc["all disagreeing statements", refs].values.astype(float); allst = G.loc["all compared statements", refs].values.astype(float)
for c, l, k in zip(cls, lab, col):
    v = G.loc[c, refs].values / tot if c in G.index else np.zeros(3)
    a.bar(range(3), v, bottom=bottom, color=k, width=0.62, label=l); bottom += v
a.set_xticks(range(3)); a.set_xticklabels([f"{rn[r]}\n{int(t_):,} of\n{int(n):,}" for r, t_, n in zip(refs, tot, allst)])
a.set_ylabel("Share of disagreeing statements"); a.set_ylim(0, 1)
a.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.0, 1.02), handlelength=1, labelspacing=0.6)
a.text(-0.22, 1.05, "a", transform=a.transAxes, fontweight="bold", fontsize=8)

# (c)
M = pd.read_csv("tables/dis_by_mark_ref.tsv", sep="\t")
a = ax[2]; w = 0.36
for j, (mk, k, l) in enumerate((("both", BLUE, "found by both models"), ("qwen_only", VERM, "found by one model"))):
    m = M[M.mark == mk].set_index("ref").reindex(refs)
    a.bar(np.arange(3) + (j - 0.5) * w, m.disagree, width=w, color=k, label=l)
    a.errorbar(np.arange(3) + (j - 0.5) * w, m.disagree, yerr=[m.disagree - m.lo, m.hi - m.disagree], fmt="none", ecolor="black", elinewidth=0.6, capsize=1.5)
a.set_xticks(range(3)); a.set_xticklabels([rn[r] for r in refs]); a.set_ylabel("Statements that disagree\nwith the database (share)")
a.legend(frameon=False, loc="upper left", bbox_to_anchor=(1.0, 0.9), handlelength=1)
a.text(-0.3, 1.05, "b", transform=a.transAxes, fontweight="bold", fontsize=8)
fig.subplots_adjust(left=0.07, right=0.80, bottom=0.24, top=0.92, wspace=1.35)
fig.savefig("fig/disagreement_panels.pdf"); fig.savefig("fig/disagreement_panels.png", dpi=300)
