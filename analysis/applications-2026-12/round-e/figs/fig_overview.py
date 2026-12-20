"""Figure 1 (overview). 183 mm wide, 7 pt sans serif, Okabe-Ito colours. Vector PDF and 300 dpi PNG.
Run: TMPDIR=$PWD/tmp MPLCONFIGDIR=$PWD/tmp ~/tmp/paper-d/flowering/venv/bin/python fig_overview.py

Panel a shows real records of release 20261216-1441 (Allium humile, printed as Allium govanianum, Flora of Pakistan;
records flora-assertion/9e04f2261ffd62e3ee4b0db0aeb9 and .../20acd57d8c71e9f02c4f15804654; rows in example-rows.json; the class
expressions and the provenance fields were read from https://flopo.phenomebrowser.net/sparql on 19 Dec 2026).
Panel c uses the species counts of the main text (main.tex, subsection "Four layers of trait data")."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch, Circle

plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Liberation Sans', 'Arial', 'Helvetica', 'DejaVu Sans'],
                     'font.size': 7, 'pdf.fonttype': 42, 'svg.fonttype': 'none'})
MM = 1 / 25.4
W, H = 183.0, 178.0
# Okabe-Ito
BLUE, ORANGE, GREEN, VERM, SKY, YELLOW, PURPLE, GREY = '#0072B2', '#E69F00', '#009E73', '#D55E00', '#56B4E9', '#F0E442', '#CC79A7', '#666666'
INK, LINE, PALE = '#1a1a1a', '#9a9a9a', '#f4f4f1'
tint = lambda c, a=0.22: matplotlib.colors.to_rgba(c, a)

fig = plt.figure(figsize=(W * MM, H * MM))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis('off')
R = fig.canvas.get_renderer()


def T(x, y, s, size=7, color=INK, weight='normal', ha='left', va='baseline', style='normal', **kw):
    return ax.text(x, y, s, fontsize=size, color=color, fontweight=weight, ha=ha, va=va, fontstyle=style, **kw)


def width(t):
    bb = t.get_window_extent(R); inv = ax.transData.inverted()
    return inv.transform((bb.x1, 0))[0] - inv.transform((bb.x0, 0))[0]


def runs(x, y, parts, size=7):
    """Text in pieces on one line; a piece with a colour gets a tinted background."""
    for s, c in parts:
        t = T(x, y, s, size=size)
        w = width(t)
        if c:
            ax.add_patch(Rectangle((x - 0.3, y - 1.0), w + 0.6, 3.6, fc=tint(c, 0.30), ec='none', zorder=0.5))
        x += w
    return x


def box(x, y, w, h, fc='white', ec=LINE, lw=0.6, r=1.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f'round,pad=0,rounding_size={r}', fc=fc, ec=ec, lw=lw, zorder=0.2))


def arrow(x0, y0, x1, y1, color=GREY, lw=0.8, style='-|>', ls='-'):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=6, lw=lw, color=color, ls=ls, shrinkA=0, shrinkB=0, zorder=3))


def panel(x, y, letter):
    T(x, y, letter, size=8, weight='bold', va='top')

# ------------------------------------------------------------------------------------------------------------------ a
panel(1, H - 1, 'a')
top = H - 3
# 1 sentence
box(6, top - 31, 52, 29)
T(8, top - 6, 'Flora description', weight='bold')
T(8, top - 10, 'Allium humile, Flora of Pakistan', size=6, color=GREY, style='italic')
x = runs(8, top - 16.5, [('Leaves 4-6', BLUE), (', ', None), ('linear', GREEN), (', ', None), ('1-5 mm broad', ORANGE), (',', None)])
runs(8, top - 21.5, [('not fistular', VERM), (', ', None), ('apex obtuse', PURPLE), ('.', None)])
T(8, top - 28, 'one description at a time', size=6, color=GREY)
# 2 rows of the model
box(63, top - 31, 56, 29)
T(65, top - 6, 'Language model proposes rows', weight='bold')
cols = [65, 78, 92, 104]
for cx, h_ in zip(cols, ['part', 'quality', 'value', 'words read']):
    T(cx, top - 10, h_, size=6, color=GREY)
ax.plot([65, 117], [top - 11, top - 11], color=LINE, lw=0.4)
rows = [('leaf', 'amount', '4 to 6', 'Leaves 4-6', BLUE), ('leaf', 'linear', '', 'linear', GREEN), ('leaf', 'width', '1 to 5 mm', '1-5 mm broad', ORANGE),
        ('leaf', 'fistular', 'negated', 'not fistular', VERM), ('leaf apex', 'obtuse', '', 'apex obtuse', PURPLE)]
for i, (p, q, v, wds, c) in enumerate(rows):
    yy = top - 14.6 - i * 3.6
    ax.add_patch(Rectangle((64.2, yy - 0.2), 1.0, 2.2, fc=c, ec='none'))
    for cx, s in zip(cols, (p, q, v, wds)):
        T(cx + (1.2 if cx == 65 else 0), yy, s, size=6.5)
# 3 rules
box(124, top - 31, 57, 29, fc=PALE)
T(126, top - 6, 'Rules decide', weight='bold')
checks = [('Anchored', 'words and numbers occur in the sentence', 'characters 129 to 141'),
          ('Grounded', 'part in PO, quality in PATO or FLOPO', 'fistular: tubular (PATO:0002299)'),
          ('Allowed', 'part and quality may be combined', 'leaf with width: known')]
for i, (a, b, c) in enumerate(checks):
    yy = top - 11.5 - i * 7.0
    ax.add_patch(Circle((127.6, yy + 0.9), 1.5, fc=GREEN, ec='none'))
    ax.plot([126.9, 127.4, 128.4], [yy + 0.9, yy + 0.3, yy + 1.6], color='white', lw=0.9, solid_capstyle='round')
    T(130.2, yy, a, weight='bold'); T(144.5, yy, c, size=6, color=GREY)
    T(130.2, yy - 3.0, b, size=6)
arrow(58.6, top - 16.5, 62.4, top - 16.5); arrow(119.6, top - 16.5, 123.4, top - 16.5)
# outcomes
y2 = top - 36
T(147.5, y2 + 0.6, 'fails: asked again with the reason, then kept as a pending statement', size=6, color=GREY, ha='right')
T(152, y2 + 0.6, 'passes', size=6, color=GREEN)
# 4 class and record
yb = top - 66
box(6, yb, 106, 26, ec=BLUE, lw=0.8)
T(8, yb + 21.5, 'Annotation: an OWL class', weight='bold', color=BLUE)
T(9.6, yb + 17.2, "'flora phenotype' and 'phenotype of' some ('has part' some (leaf and", size=6.5)
T(12.6, yb + 13.7, "'has characteristic' some (width and 'has magnitude' some xsd:decimal[≥ 1, ≤ 5]", size=6.5)
T(12.6, yb + 10.2, "and 'has value unit' some millimeter)))", size=6.5)
ax.add_patch(Rectangle((7.4, yb + 9.6), 0.9, 10.0, fc=ORANGE, ec='none'))
T(9.6, yb + 5.6, "'flora phenotype' and 'phenotype of' some ('has part' some (leaf and", size=6.5)
T(12.6, yb + 2.1, "not ('has characteristic' some tubular)))", size=6.5)
ax.add_patch(Rectangle((7.4, yb + 1.5), 0.9, 6.5, fc=VERM, ec='none'))
box(117, yb, 64, 26, ec=BLUE, lw=0.8)
T(119, yb + 21.5, 'Provenance record', weight='bold', color=BLUE)
rec = [('taxon', 'Allium humile (IPNI 528173-1)'), ('source', 'Flora of Pakistan; characters 129 to 141'), ('words', '1-5 mm broad'),
       ('qualifiers', 'frequency unspecified; value exact'), ('evidence', 'ECO:0007319, author statement'), ('status', 'accepted')]
for i, (k, v) in enumerate(rec):
    T(119, yb + 17.5 - i * 3.2, k, size=6, color=GREY); T(133, yb + 17.5 - i * 3.2, v, size=6.5)
arrow(150, top - 31.6, 150, yb + 26.6)
ax.plot([112.4, 116.6], [yb + 13, yb + 13], color=BLUE, lw=0.8)
# count line
T(6, yb - 4.2, '220,215 descriptions in 40 floras', size=6.5, color=GREY)
T(63, yb - 4.2, '7.37 million statements', size=6.5, color=GREY)
T(117, yb - 4.2, '6.17 million annotations of 138,062 taxa', size=6.5, color=GREY)

# ------------------------------------------------------------------------------------------------------------------ b
yb0 = yb - 9
ax.plot([0, W], [yb0, yb0], color='#dddddd', lw=0.5)
panel(1, yb0 - 1.5, 'b')
bt = yb0 - 4
# species value sets
box(6, bt - 27, 34, 25, ec=BLUE, lw=0.8)
T(8, bt - 6, 'Flora values of a species', weight='bold', color=BLUE)
T(8, bt - 10.5, 'leaf shape', size=6, color=GREY); T(22, bt - 10.5, '{linear}', size=6.5)
T(8, bt - 14, 'flower colour', size=6, color=GREY); T(22, bt - 14, '{white, pink}', size=6.5)
T(8, bt - 17.5, 'petals', size=6, color=GREY); T(22, bt - 17.5, '{present}', size=6.5)
T(8, bt - 21, 'height', size=6, color=GREY); T(22, bt - 21, '0.3 m', size=6.5)
T(8, bt - 25, 'no label on any image', size=6, color=GREY, style='italic')
# photographs
px = 6
T(px, bt - 33.5, 'Photographs or sheets of the species', weight='bold')
for i in range(4):
    x0 = px + i * 8.6
    ax.add_patch(Rectangle((x0, bt - 43.5), 7.2, 7.2, fc=tint([GREEN, SKY, ORANGE, GREEN][i], 0.35), ec=LINE, lw=0.5))
    T(x0 + 3.6, bt - 40.6, ['leaf', 'flower', 'fruit', 'habit'][i], size=5.5, ha='center', color=GREY)
T(px, bt - 47.5, 'up to 64 per species', size=6, color=GREY)
# encoder
ex = 47
box(ex, bt - 44, 21, 9, fc=tint(SKY, 0.25), ec=SKY, lw=0.8)
T(ex + 10.5, bt - 38.6, 'Image encoder', ha='center', weight='bold'); T(ex + 10.5, bt - 42, 'frozen', ha='center', size=6, color=GREY)
arrow(41, bt - 39.5, ex - 0.6, bt - 39.5)
# heads
hx = 74
box(hx, bt - 47.5, 31, 16, ec=ORANGE, lw=0.8)
T(hx + 2, bt - 35.5, 'Head per trait', weight='bold', color='#a66f00')
T(hx + 2, bt - 39.5, 'class probabilities', size=6.5)
T(hx + 2, bt - 43, 'weight from visible organs', size=6.5)
T(hx + 2, bt - 46.3, 'for each photograph', size=6, color=GREY)
arrow(ex + 21.6, bt - 39.5, hx - 0.6, bt - 39.5)
# pooling
gx = 111
box(gx, bt - 47.5, 30, 16, ec=GREEN, lw=0.8)
T(gx + 2, bt - 35.5, 'Species level', weight='bold', color=GREEN)
T(gx + 2, bt - 39.5, 'weighted mean over', size=6.5)
T(gx + 2, bt - 43, 'the photographs', size=6.5)
arrow(hx + 31.6, bt - 39.5, gx - 0.6, bt - 39.5)
# loss
lx = 74
box(lx, bt - 23, 67, 15, fc=PALE)
T(lx + 2, bt - 12.5, 'Training', weight='bold')
T(lx + 2, bt - 16.5, 'reward the probability of the set of values the floras allow', size=6.5)
T(lx + 2, bt - 20.3, 'sizes and counts: a second network', size=6, color=GREY)
arrow(40.6, bt - 15.5, lx - 0.6, bt - 15.5, color=BLUE)
arrow(gx + 15, bt - 30.9, gx + 15, bt - 23.6, color=GREEN)
# folds
fx = 148
T(fx, bt - 6, 'Genera held out', weight='bold')
for i in range(5):
    for j in range(5):
        held = (i == j)
        ax.add_patch(Rectangle((fx + j * 6.2, bt - 12.5 - i * 4.2), 5.6, 3.2, fc=VERM if held else tint(GREY, 0.25), ec='none'))
T(fx, bt - 33.5, 'five folds: every prediction', size=6, color=GREY)
T(fx, bt - 36.7, 'for a genus comes from a head', size=6, color=GREY)
T(fx, bt - 39.9, 'that never saw it', size=6, color=GREY)
ax.add_patch(Rectangle((fx, bt - 45.2), 3.2, 2.4, fc=VERM, ec='none')); T(fx + 4.4, bt - 45, 'tested', size=6)
ax.add_patch(Rectangle((fx + 15, bt - 45.2), 3.2, 2.4, fc=tint(GREY, 0.25), ec='none')); T(fx + 19.4, bt - 45, 'trained', size=6)

# ------------------------------------------------------------------------------------------------------------------ c
yc0 = bt - 51
ax.plot([0, W], [yc0, yc0], color='#dddddd', lw=0.5)
panel(1, yc0 - 1.5, 'c')
ct = yc0 - 4
TOTAL = 365810
layers = [('Curated databases', 'GIFT, TRY, AusTraits', 260274, None, '', GREY),
          ('Flora values', 'FLOPO Trait Atlas', 115836, None, '', BLUE),
          ('Photograph predictions', 'FLOPOVision-Photo', 144451, 79843, 'without a flora value', ORANGE),
          ('Sheet predictions', 'FLOPOVision-Sheet', 101035, 40443, 'without a photograph', GREEN)]
x0, x1 = 50, 150
sc = (x1 - x0) / TOTAL
T(x0, ct - 2.5, 'Accepted species (WCVP) with a value of at least one trait', size=6.5, color=GREY)
for i, (name, sub, n, extra, lab, c) in enumerate(layers):
    yy = ct - 9.5 - i * 7.6
    T(6, yy + 1.9, name, weight='bold'); T(6, yy - 1.3, sub, size=6, color=GREY)
    ax.add_patch(Rectangle((x0, yy - 1.4), (x1 - x0), 5.0, fc='#eeeeee', ec='none'))
    ax.add_patch(Rectangle((x0, yy - 1.4), n * sc, 5.0, fc=tint(c, 0.45) if extra else c, ec='none'))
    if extra:
        ax.add_patch(Rectangle((x0 + (n - extra) * sc, yy - 1.4), extra * sc, 5.0, fc=c, ec='none'))
        ax.plot([x0 + (n - extra) * sc] * 2, [yy - 1.4, yy + 3.6], color='white', lw=0.8)
    T(x0 + n * sc + 1.2, yy + 0.3, f'{n:,}', weight='bold')
    if extra:
        T(x0 + n * sc + 12.5, yy + 0.3, f'{extra:,} {lab}', size=6.5, color=GREY)
ax.plot([x1, x1], [ct - 34.5, ct - 5], color=INK, lw=0.5, ls=(0, (2, 2)))
T(x1, ct - 36.6, '365,810 accepted species (WCVP)', size=6.5, ha='right')
ax.plot([x0, x0], [ct - 34.5, ct - 5], color=INK, lw=0.5)
T(x0, ct - 36.6, '0', size=6.5, ha='center')

fig.savefig('fig-overview.pdf'); fig.savefig('fig-overview.png', dpi=300)
print('written', W, 'x', H, 'mm')
