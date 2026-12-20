"""Validation against open ground series. Builds, per ground species, the circular mean month of flowering and its concentration, and
compares with the photographs of the same species in the 2-degree cells within two cells of the site (5 x 5 cells).
Ground data (all downloaded from Zenodo without login, 20 Dec 2026): see report. Writes results/ground_species.tsv, results/ground.tsv."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, 'pylib')
G = 'ground/'; ang = (np.arange(12) + 0.5) * 2 * np.pi / 12
def vec(m):                                   # m: 12 monthly values -> phase (months, 0.5 = mid January), concentration
    m = np.asarray(m, float); s = (m * np.sin(ang)).sum(); c = (m * np.cos(ang)).sum(); return (np.arctan2(s, c) * 12 / (2 * np.pi)) % 12, np.hypot(s, c) / max(m.sum(), 1e-9)
rows = []
def monthly(df, site, lat, lon, minrec=60):    # df: species, month (1-12), fl (0/1) per tree-visit -> share of visits with flowers per month
    for sp, g in df.groupby('species'):
        if len(g) < minrec: continue
        m = g.groupby('month').fl.mean().reindex(range(1, 13), fill_value=0).values
        if m.sum() <= 0: continue
        p, r = vec(m); rows.append(dict(site=site, lat=lat, lon=lon, species=sp, g_phase=p, g_conc=r, g_n=len(g), g_flshare=g.fl.mean()))
# 1 Wet Tropics, Queensland (Vogado, Engert & Liddell; 10.5281/zenodo.21812672): published mean angle and r per species
w = pd.read_excel(G + 'wettropics/PhenoCalendar.xlsx', header=None).iloc[2:]
for _, r in w.iterrows():
    a = str(r[9]).split('(')
    try: rows.append(dict(site='Wet Tropics, Queensland', lat=-16.8, lon=145.6, species=str(r[0]).strip(), g_phase=float(a[0]) / 30.0, g_conc=float(a[1].split(')')[0]), g_n=np.nan, g_flshare=np.nan))
    except Exception: pass
# 2 Cerrado, Itirapina, SE Brazil (Martins & Morellato; 10.5281/zenodo.15530152): month of flowering peak per individual and year
c = pd.read_excel(G + 'cerrado/cerrado.xlsx', sheet_name='flowering_fruiting_start_peak'); c.columns = ['species', 'ind', 'month', 'year', 'variable']; print(c.variable.value_counts().to_dict())
sw = c.month > 12; c.loc[sw, ['month', 'year']] = c.loc[sw, ['year', 'month']].values   # the two columns are swapped in part of the sheet
c = c[(c.variable == 'flowering_peak_IBP') & c.month.between(1, 12)]
for sp, g in c.groupby('species'):
    if len(g) >= 10: p, r = vec(np.bincount(g.month.astype(int).values, minlength=13)[1:]); rows.append(dict(site='Cerrado, Itirapina', lat=-22.2, lon=-47.9, species=sp.strip(), g_phase=p, g_conc=r, g_n=len(g), g_flshare=np.nan))
# 3 Ngogo, Kibale, Uganda (Potts et al.; 10.5061/dryad.gf1vhhmk8)
n = pd.read_csv(G + 'ngogo/ngogo.csv', low_memory=False); n['month'] = pd.to_datetime(n.Date, errors='coerce').dt.month; n = n.dropna(subset=['month']); n['fl'] = (pd.to_numeric(n.FL, errors='coerce').fillna(0) > 0).astype(int); n['species'] = n.Species.str.strip()
monthly(n, 'Ngogo, Kibale', 0.5, 30.4)
# 4 Bwindi, Uganda (Ssali & Sheil; 10.5061/dryad.m0cfxpp7z)
b = pd.read_csv(G + 'bwindi/bwindi.csv'); ab = dict(Alang='Alangium chinense', Allop='Allophylus abyssinicus', Crot='Croton macrostachyus', Domb='Dombeya torrida', Fau='Faurea saligna', Mack='Macaranga capensis', Maes='Maesa lanceolata', Neob='Neoboutonia macrocalyx', Nux='Nuxia congesta', Olin='Olinia rochetiana', Pitto='Pittosporum viridiflorum', Podo='Podocarpus latifolius', Prun='Prunus africana', Psym='Psychotria mahonii', Strom='Strombosia scheffleri', Syzy='Syzygium guineense', Tec='Vepris nobilis')
b['species'] = b.SpeciesID.str.strip().map(ab); b['month'] = pd.to_datetime(b.Month.str.strip() + ' 2001', format='%B %Y', errors='coerce').dt.month; b['fl'] = (pd.to_numeric(b['Open flowers'], errors='coerce').fillna(0) > 0).astype(int); monthly(b.dropna(subset=['species', 'month']), 'Bwindi', -1.05, 29.75)
# 5 Pakke, Arunachal Pradesh (Banerjee & Datta; 10.5281/zenodo.18336409) - subtropical belt
p = pd.read_csv(G + 'pakke/pakke.csv', low_memory=False, encoding='latin-1'); p['species'] = p['Scientific.name'].str.strip(); p['month'] = pd.to_datetime(p.Month.str.strip() + ' 2001', format='%b %Y', errors='coerce').dt.month; p['fl'] = (pd.to_numeric(p.Fl, errors='coerce').fillna(0) > 0).astype(int); monthly(p.dropna(subset=['month']), 'Pakke', 27.0, 92.9)
# 6 Lambir Hills, Sarawak (Sakai et al.; 10.5281/zenodo.13892251)
L = G + 'lambir/Data_S1/Lambir_FFR/'; ph = pd.read_csv(L + 'Lambir_FFR_phenology.csv', low_memory=False); pl = pd.read_csv(L + 'Lambir_FFR_plantlist.csv'); sp = pd.read_csv(L + 'Lambir_FFR_species.csv')
sp['species'] = sp.genus.str.strip() + ' ' + sp.species.astype(str).str.strip(); ph = ph.merge(pl[['idno', 'spc']].drop_duplicates('idno'), on='idno').merge(sp[['spc', 'species']], on='spc'); ph = ph[~ph.species.str.contains(r'sp\.|nan')]
ph['month'] = pd.to_datetime(ph.date, errors='coerce').dt.month; ph['fl'] = ph.flw.notna() & (ph.flw.astype(str).str.strip() != ''); print('lambir flw codes', ph.flw.astype(str).value_counts().head(6).to_dict()); ph['fl'] = ph.fl.astype(int); monthly(ph.dropna(subset=['month']), 'Lambir Hills', 4.2, 114.03, 200)
Gd = pd.DataFrame(rows); print(Gd.groupby('site').agg(n=('species', 'size'), conc=('g_conc', 'median')))
# photographs: species in the 5 x 5 cells around the site
T = pd.read_csv('/home/leechuck/tmp/paper-d/flowering/data/obs-taxa.tsv', sep='\t').rename(columns={'species_taxon_id': 'sp', 'taxon': 'species'}); Gd = Gd.merge(T, on='species', how='left'); print('matched to a photographed taxon', Gd.sp.notna().groupby(Gd.site).mean().round(2).to_dict())
C = pd.read_parquet('data/counts.parquet'); E = pd.read_parquet('data/effort_cell_month_year.parquet'); out = []
for site, g in Gd.dropna(subset=['sp']).groupby('site'):
    cy0 = int(np.floor(g.lat.iloc[0] / 2)); cx0 = int(np.floor(g.lon.iloc[0] / 2))
    c = C[(C.cy >= cy0 - 2) & (C.cy <= cy0 + 2) & (C.cx >= cx0 - 2) & (C.cx <= cx0 + 2) & C.sp.isin(g.sp)]; e = E[(E.cy >= cy0 - 2) & (E.cy <= cy0 + 2) & (E.cx >= cx0 - 2) & (E.cx <= cx0 + 2)].groupby('month').N.sum().reindex(range(1, 13), fill_value=0).values
    for s, k in c.groupby('sp'):
        m = k.groupby('month')[['A', 'F']].sum().reindex(range(1, 13), fill_value=0); F = m.F.values; A = m.A.values
        if F.sum() < 15 or e.min() < 20: continue
        pr, rr = vec(F / e); pdte, rd = vec(F); ok = A >= 3; ps, rs = vec(np.where(ok, F / np.maximum(A, 1), 0)) if ok.sum() >= 10 else (np.nan, np.nan)
        out.append(dict(site=site, sp=s, nF=F.sum(), nA=A.sum(), p_rate=pr, c_rate=rr, p_dates=pdte, c_dates=rd, p_share=ps, c_share=rs))
M = Gd.merge(pd.DataFrame(out), on=['site', 'sp']); M.to_csv('results/ground_species.tsv', sep='\t', index=False)
def wrap(d): return ((d + 6) % 12) - 6
def ccor(a, b):                               # circular correlation (Jammalamadaka & SenGupta), months
    a = a * 2 * np.pi / 12; b = b * 2 * np.pi / 12; am = np.arctan2(np.sin(a).mean(), np.cos(a).mean()); bm = np.arctan2(np.sin(b).mean(), np.cos(b).mean())
    return (np.sin(a - am) * np.sin(b - bm)).sum() / np.sqrt((np.sin(a - am) ** 2).sum() * (np.sin(b - bm) ** 2).sum())
rng = np.random.default_rng(3); R = []
def summ(tag, Z, col):
    Z = Z.dropna(subset=[col]);
    if len(Z) < 8: return
    d = wrap(Z[col].values - Z.g_phase.values); obs = np.abs(d).mean(); null = np.array([np.abs(wrap(rng.permutation(Z[col].values) - Z.g_phase.values)).mean() for _ in range(2000)])
    bs = [np.abs(d[rng.integers(0, len(d), len(d))]).mean() for _ in range(2000)]; cc = ccor(Z[col].values, Z.g_phase.values)
    R.append(dict(set=tag, photo_phase=col, species=len(Z), mean_abs_diff_months=obs, lo=np.quantile(bs, .025), hi=np.quantile(bs, .975), within_1_month=(np.abs(d) <= 1).mean(), within_2_months=(np.abs(d) <= 2).mean(), mean_signed_diff=np.arctan2(np.sin(d * np.pi / 6).mean(), np.cos(d * np.pi / 6).mean()) * 6 / np.pi,
                  circ_corr=cc, null_abs_diff=null.mean(), p_perm=(np.sum(null <= obs) + 1) / 2001, chance_abs_diff=3.0))
for col in ['p_rate', 'p_dates', 'p_share']:
    summ('all sites', M, col); summ('all sites, ground concentration >= 0.5', M[M.g_conc >= .5], col); summ('all sites, ground concentration < 0.5', M[M.g_conc < .5], col); summ('all, >= 50 flowering photographs', M[M.nF >= 50], col)
    for s, g in M.groupby('site'): summ(s, g, col)
R = pd.DataFrame(R); R.to_csv('results/ground.tsv', sep='\t', index=False); pd.set_option('display.width', 250); print(R.round(2).to_string())
from scipy.stats import spearmanr
for col in ['c_rate', 'c_dates', 'c_share']:
    z = M.dropna(subset=[col]); print('concentration, ground against photographs', col, len(z), spearmanr(z.g_conc, z[col]))
