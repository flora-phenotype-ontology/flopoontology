"""Figure: categorical plant form combines almost freely, fills the same space in every climate zone, and follows lineage far more than climate.
-> fig_morphospace.pdf, fig_morphospace.png (183 mm wide, 7 pt sans serif, Okabe-Ito colours)"""
from lib import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.size': 7, 'font.family': 'sans-serif', 'font.sans-serif': ['DejaVu Sans', 'Arial', 'Helvetica'], 'axes.linewidth': 0.5, 'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'pdf.fonttype': 42,
                     'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False})
OI = {'blue': '#0072B2', 'orange': '#E69F00', 'green': '#009E73', 'verm': '#D55E00', 'sky': '#56B4E9', 'purple': '#CC79A7', 'grey': '#777777'}
rng = np.random.default_rng(0)
fig, ax = plt.subplots(2, 2, figsize=(183 / 25.4, 128 / 25.4), gridspec_kw=dict(wspace=0.42, hspace=0.62, left=0.085, right=0.93, bottom=0.11, top=0.95)); ax = ax.ravel()
# a: association between pairs of traits
V = pd.read_csv(D + '/out/pairs_V.tsv', sep='\t'); V = V[V.set == 'all']; A = pd.read_csv(D + '/out/aus_pairs.tsv', sep='\t'); S = pd.read_csv(D + '/out/calib_sizes.tsv', sep='\t'); S = S[S.bins == 4]
defin = {'fruit_type', 'fruit_fleshiness', 'fruit_dehiscence', 'dispersal_syndrome'}; A = A[~(A.t1.isin(defin) & A.t2.isin(defin))]
groups = [('Form, floras\n(%d trait pairs)' % len(V), V, OI['blue']), ('Form, AusTraits\n(%d trait pairs)' % len(A), A, OI['sky']), ('Sizes in quartiles\n(%d trait pairs)' % len(S), S, OI['orange'])]
a = ax[0]
for i, (nm, d, c) in enumerate(groups):
    for j, (lev, off, al) in enumerate((('V_all', -0.2, 1.0), ('V_family', 0.2, 0.45))):
        y = d[lev].values; x = i + off + rng.uniform(-0.12, 0.12, len(y)); a.scatter(x, y, s=2, color=c, alpha=0.35 * al + 0.15, linewidths=0, rasterized=True)
        a.plot([i + off - 0.16, i + off + 0.16], [np.median(y)] * 2, color='k', lw=1)
        a.text(i + off, -0.05, 'all\nspecies' if j == 0 else 'within\nfamily', ha='center', va='top', fontsize=6.5)
a.set_xticks(range(3)); a.set_xticklabels([g[0] for g in groups], fontsize=6.5); a.tick_params(axis='x', pad=19, length=0); a.set_ylim(-0.03, 0.55); a.set_ylabel("Association between two traits\n(Cramér's V)")
a.set_title('a', loc='left', fontweight='bold', fontsize=8)
# b: occupied forms against free combination
cm = pd.read_csv(D + '/out/calib_combos_matched.tsv', sep='\t'); cc = pd.read_csv(D + '/out/calib_combos.tsv', sep='\t')
fl = pd.concat([cm[cm.set.str.startswith('flora (state)')], cc[cc.set.str.startswith('categorical k') & ~cc.set.str.contains('height')]]); au = cm[cm.set.str.startswith('AusTraits')]; sz = cc[cc.set.str.startswith('sizes')]
b = ax[1]
for i, lev in enumerate(('all', 'family', 'genus')):
    for d, c, off, mk in ((fl, OI['blue'], -0.2, 'o'), (au, OI['sky'], 0.0, 's'), (sz, OI['orange'], 0.2, '^')):
        y = d['effective_forms_ratio_' + lev].values; b.scatter(np.full(len(y), i + off) + rng.uniform(-0.05, 0.05, len(y)), y, s=9, color=c, marker=mk, linewidths=0, alpha=0.85)
b.axhline(1, color='k', lw=0.5, ls=':'); b.set_xticks(range(3)); b.set_xticklabels(['all\nspecies', 'within\nfamily', 'within\ngenus'], fontsize=6.5); b.set_ylim(0.4, 1.05)
b.set_ylabel('Effective number of forms,\nobserved / free combination'); b.set_xlabel('Traits permuted among', labelpad=2)
for nm, c, mk, yy in (('form, floras', OI['blue'], 'o', 0.52), ('form, AusTraits', OI['sky'], 's', 0.47), ('sizes', OI['orange'], '^', 0.42)): b.scatter([1.45], [yy], s=9, color=c, marker=mk, linewidths=0); b.text(1.55, yy, nm, va='center', fontsize=6.5)
b.set_title('b', loc='left', fontweight='bold', fontsize=8)
# c: forms at equal numbers of species by climate zone, against species richness
Zt = pd.read_csv(D + '/out/pack_zone.tsv', sep='\t'); rich = pd.read_csv(D + '/out/wcvp_zone_richness.tsv', sep='\t').set_index('climate_description').species
order = ['wet tropical', 'seasonally dry tropical', 'subtropical', 'desert or dry shrubland', 'temperate', 'subalpine or subarctic']; short = ['wet\ntropical', 'dry\ntropical', 'sub-\ntropical', 'desert,\ndry shrub', 'tem-\nperate', 'subalpine,\nsubarctic']
c_ = ax[2]; c2 = c_.twinx(); c2.spines['right'].set_visible(True); c2.bar(range(6), [rich[z] / 1000 for z in order], color='#dddddd', width=0.7, zorder=0); c2.set_ylabel('Species in the zone (thousands)', color=OI['grey']); c2.tick_params(axis='y', colors=OI['grey'])
c_.set_zorder(c2.get_zorder() + 1); c_.patch.set_visible(False)
for kn, col, off in (('k4', OI['blue'], -0.15), ('k6', OI['verm'], 0.15)):
    d = Zt[(Zt.subset == 'all') & (Zt.traits == kn)].set_index('zone').reindex(order); ref = d.forms_rarefied.mean()
    c_.errorbar(np.arange(6) + off, d.forms_rarefied / ref, yerr=[(d.forms_rarefied - d.lo) / ref, (d.hi - d.forms_rarefied) / ref], fmt='o', ms=3, color=col, lw=0.8, capsize=1.5, label=f'{kn[1]} traits, {int(d.rarefied_to.iloc[0])} species')
c_.axhline(1, color='k', lw=0.5, ls=':'); c_.set_ylim(0, 1.6); c_.set_xticks(range(6)); c_.set_xticklabels(short, fontsize=6.5); c_.set_ylabel('Forms at equal numbers of species\n(relative to the mean of zones)'); c_.set_xlabel('Climate zone of the species (WCVP)'); c_.legend(fontsize=6.5, loc='upper right', handletextpad=0.2, borderaxespad=0)
c_.set_title('c', loc='left', fontweight='bold', fontsize=8)
# d: variance of a trait state explained
Vr = pd.read_csv(D + '/out/conv_variance.tsv', sep='\t'); Vr = Vr[Vr.set == 'all']; d_ = ax[3]
cols = [('R2_genus', 'genus', OI['green']), ('R2_family', 'family', OI['blue']), ('R2_zone', 'climate zone', OI['orange']), ('zone_after_family', 'climate zone,\nfamily known', OI['verm'])]
for i, (cn, nm, col) in enumerate(cols):
    y = Vr[cn].clip(lower=1e-4).values * 100; d_.scatter(i + rng.uniform(-0.18, 0.18, len(y)), y, s=2, color=col, alpha=0.5, linewidths=0, rasterized=True); d_.plot([i - 0.25, i + 0.25], [np.median(y)] * 2, color='k', lw=1)
d_.set_yscale('log'); d_.set_ylim(0.01, 100); d_.set_yticks([0.01, 0.1, 1, 10, 100]); d_.set_yticklabels(['0.01', '0.1', '1', '10', '100']); d_.set_xticks(range(4)); d_.set_xticklabels([c[1] for c in cols], fontsize=6.5)
d_.set_ylabel('Variance of a trait state\nexplained (%)'); d_.set_xlabel('Grouping of species'); d_.set_title('d', loc='left', fontweight='bold', fontsize=8)
fig.savefig(D + '/fig_morphospace.pdf', dpi=600); fig.savefig(D + '/fig_morphospace.png', dpi=300)
