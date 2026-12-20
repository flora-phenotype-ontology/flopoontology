"""LaTeX table bodies for the Supplementary Note, from the result tables."""
import pandas as pd
nice = lambda t: t.replace('_', ' ').capitalize()
L = pd.read_csv('results/lineage-image.tsv', sep='\t'); P = pd.read_csv('results/pair-test.tsv', sep='\t')
d = L[(L.set == 'flora') & (L.model == 'photo')]; pg = P[(P.model == 'photo') & (P.level == 'genus')].set_index('trait')
rows = []
for _, r in pd.concat([d[d.trait != 'MEAN'].sort_values('model_ba', ascending=False), d[d.trait == 'MEAN']]).iterrows():
    name = 'Mean of 26 traits' if r.trait == 'MEAN' else nice(r.trait)
    g = pg.loc[r.trait]
    if r.trait == 'MEAN': rows.append('\\midrule')
    rows.append(f"{name} & {int(r.species):,} & {r.chance:.2f} & {r.family_ba:.3f} & {r.model_ba:.3f} & {r.image_gain:.3f} ({r.gain_lo:.3f} to {r.gain_hi:.3f}) & "
                f"{100 * r.lineage_share:.0f} & {g.score:.3f} ({g.lo:.3f} to {g.hi:.3f}) \\\\")
open('tmp/tab-lineage.tex', 'w').write('\n'.join(rows).replace('(-', '($-$'))
W = pd.read_csv('results/where.tsv', sep='\t')
out = []
def blk(title, v, levels, names=None):
    out.append(f"\\multicolumn{{5}}{{l}}{{{title}}} \\\\")
    for i, l in enumerate(levels):
        cells = []
        for m in ('photo', 'sheet'):
            r = W[(W.set == 'flora') & (W.model == m) & (W.variable == v) & (W.level == l)]
            if len(r):
                r = r.iloc[0]; cells += [f"{int(r.species):,}", f"{r.ba:.3f} ({r.lo:.3f} to {r.hi:.3f})"]
            else: cells += ['', '']
        out.append(f"\\quad {(names or levels)[i]} & " + ' & '.join(cells) + ' \\\\')
blk('Climate of the native range', 'trop', ['not tropical', 'tropical'], ['Temperate, subtropical or dry', 'Tropical'])
blk('Share of the native range covered by a regional flora', 'coverage', ['>50%', '15-50%', 'flora coverage <15%'], ['More than 50\\%', '15 to 50\\%', 'Less than 15\\%'])
blk('Continent with most of the native range', 'continent', ['NORTHERN AMERICA', 'EUROPE', 'AFRICA', 'ASIA-TEMPERATE', 'ASIA-TROPICAL', 'SOUTHERN AMERICA'],
    ['Northern America', 'Europe', 'Africa', 'Temperate Asia', 'Tropical Asia', 'Southern America'])
blk('Clade', 'clade', ['dicots', 'monocots', 'gymnosperms', 'ferns and lycophytes'], ['Dicots', 'Monocots', 'Gymnosperms', 'Ferns and lycophytes'])
blk('Native range, botanical countries', 'range', ['10+', '4-9', '2-3', '1 area'], ['Ten or more', 'Four to nine', 'Two or three', 'One'])
blk('Photographs of the species', 'photos', ['1000+', '100-999', '30-99', '10-29', '3-9', '1-2'], ['1,000 or more', '100 to 999', '30 to 99', '10 to 29', '3 to 9', '1 or 2'])
open('tmp/tab-where.tex', 'w').write('\n'.join(out))
print('\n'.join(rows)); print('\n'.join(out))
