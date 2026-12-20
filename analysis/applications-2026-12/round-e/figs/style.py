"""Shared style of the main figures 2 to 4: 183 mm wide, 7 pt sans serif, Okabe-Ito colours as in fig_overview.py.
Colour grammar: curated or ground records grey, flora values blue, photographs (and plant timing read from them) orange,
herbarium sheets green, insects purple, birds sky blue."""
import os
E = '/mnt/data1/leechuck/paper-e'
os.environ.setdefault('MPLCONFIGDIR', E + '/figs/tmp'); os.environ.setdefault('TMPDIR', E + '/figs/tmp')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Liberation Sans', 'Arial', 'Helvetica', 'DejaVu Sans'], 'font.size': 7,
                     'axes.labelsize': 7, 'xtick.labelsize': 6.5, 'ytick.labelsize': 6.5, 'pdf.fonttype': 42, 'svg.fonttype': 'none',
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': 0.5, 'axes.edgecolor': '#666666',
                     'xtick.major.width': 0.5, 'ytick.major.width': 0.5, 'xtick.major.size': 2, 'ytick.major.size': 2,
                     'xtick.color': '#444444', 'ytick.color': '#1a1a1a', 'axes.labelcolor': '#1a1a1a', 'mathtext.default': 'regular'})
BLUE, ORANGE, GREEN, VERM, SKY, YELLOW, PURPLE, GREY = '#0072B2', '#E69F00', '#009E73', '#D55E00', '#56B4E9', '#F0E442', '#CC79A7', '#666666'
INK, LINE, ZERO = '#1a1a1a', '#9a9a9a', '#bbbbbb'
CURATED, FLORA, PHOTO, SHEET, PLANT, INSECT, BIRD, GROUND = GREY, BLUE, ORANGE, GREEN, ORANGE, PURPLE, SKY, GREY
MM = 1 / 25.4
W = 183.0


def figure(h):
    return plt.figure(figsize=(W * MM, h * MM))


def axmm(fig, left, top, width, height):
    """Axes placed in millimetres from the top left corner of the figure."""
    H = fig.get_figheight() / MM
    return fig.add_axes([left / W, (H - top - height) / H, width / W, height / H])


def letter(fig, x, top, s):
    H = fig.get_figheight() / MM
    fig.text(x / W, (H - top) / H, s, fontsize=8, fontweight='bold', va='top', ha='left', color=INK)


def pt(ax, x, y, lo, hi, color, marker='o', ms=3.6, filled=True, horizontal=True, z=3):
    """A point with its interval as a thin line."""
    if horizontal: ax.plot([lo, hi], [y, y], color=color, lw=0.7, solid_capstyle='butt', zorder=z)
    else: ax.plot([x, x], [lo, hi], color=color, lw=0.7, solid_capstyle='butt', zorder=z)
    ax.plot([x], [y], marker, ms=ms, mfc=color if filled else 'white', mec=color, mew=0.8, zorder=z + 1, ls='none')


def save(fig, name):
    fig.savefig(f'{E}/figs/{name}.pdf'); fig.savefig(f'{E}/figs/{name}.png', dpi=300); plt.close(fig)
