"""Is the collapse of the effort-weighted estimate in ~/tmp/paper-d/flowering/07_effort.py numerical? flowlib.groups holds the
weights in single precision and takes one running sum over all 30 million records; the weighted median of a unit is read from
differences of that sum. Here the same function is run as it is and with double-precision weights."""
import json, sys, os, numpy as np, pandas as pd
sys.path.insert(0, '/home/leechuck/tmp/paper-d/flowering'); os.chdir('/home/leechuck/tmp/paper-d/flowering')
import flowlib as F
df = pd.read_parquet('data/obs.parquet', columns=['sp', 'year', 'doy', 'lat', 'lon', 'flower']); d8 = df[(df.year >= 2008) & (df.year <= 2025)]; del df
Tm = F.load_cru(); out = {}
G32 = F.groups(d8, 0.5)
_bin = np.bincount
def bincount64(*a, **k): return _bin(*a, **k).astype(np.float64)
class NP64:                                   # numpy stand-in whose float32 is float64, for the one function
    def __getattr__(self, name): return np.float64 if name == 'float32' else getattr(np, name)
F.np = NP64(); G64 = F.groups(d8, 0.5); F.np = np
m = G32.merge(G64, on=['sp', 'cell', 'year'], suffixes=('_32', '_64'))
out['units'] = int(len(m)); out['same_weighted_median'] = float((m.wmed_32 == m.wmed_64).mean()); out['mean_abs_difference_days'] = float((m.wmed_32 - m.wmed_64).abs().mean())
out['same_unweighted_median'] = float((m.med_32 == m.med_64).mean())
for tag, G in (('single', G32), ('double', G64)):
    for on in ('med', 'wmed', 'wmed10'):
        g = G[G.n >= 10]; g = F.add_temperature(g, Tm, onset=on); lat = F.cell_center(g.cell.values)[0]; g = g[(lat >= 30) & (lat < 65)]
        g = g[g.groupby(['sp', 'cell']).year.transform('count') >= 5]
        for name, X in [('anom_only', [g.anom.values]), ('controls', [g.anom.values, g.year.values - 2016.5, np.log(g.n.values), g.logeff.values])]:
            b, se = F.fe_fit(g[on].values, np.column_stack(X), g.sp.astype(np.int64) * 16200 + g.cell, g.sp)
            out[f'{tag}_{on}_{name}'] = dict(slope=float(b[0]), lo=float(b[0] - 1.96 * se[0]), hi=float(b[0] + 1.96 * se[0]), units=int(len(g)), species=int(g.sp.nunique()),
                                             sd_within=float(g.groupby(['sp', 'cell'])[on].std().mean()))
            print(tag, on, name, out[f'{tag}_{on}_{name}'], flush=True)
print({k: v for k, v in out.items() if not isinstance(v, dict)})
json.dump(out, open('/mnt/data1/leechuck/paper-e/sens/r4/effort_verify.json', 'w'), indent=1)
