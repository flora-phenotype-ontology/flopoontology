"""Held-out AUC of the sheet detector (genera and institutions held out) against the photograph-trained organ and phenology
heads on the same sheets; thresholds; per-institution table; label classes."""
import numpy as np, pandas as pd, json
from sklearn.metrics import roc_auc_score, roc_curve
rng = np.random.default_rng(0)
o = pd.read_csv('detector/oof.tsv', sep='\t'); print('labelled sheets with embeddings', len(o))
ph = pd.read_csv('/home/leechuck/tmp/herb-gate/sheet-organs.tsv', sep='\t', usecols=['gbifID', 'view', 'flower', 'fruit', 'flowering', 'fruiting'])
ph = ph[ph.gbifID.isin(set(o.gbifID))].pivot_table(index='gbifID', columns='view', values=['flower', 'fruit', 'flowering', 'fruiting']); ph.columns = [f'photo_{a}_{b}' for a, b in ph.columns]; o = o.merge(ph.reset_index(), on='gbifID', how='left')
lab = pd.read_csv('pilot_labels.tsv', sep='\t'); o = o.merge(lab[['gbifID', 'cls']], on='gbifID', how='left')
def ci(y, p):
    y, p = np.asarray(y), np.asarray(p); a = roc_auc_score(y, p); b = []
    for _ in range(200):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() != y[i].max(): b.append(roc_auc_score(y[i], p[i]))
    return a, np.percentile(b, 2.5), np.percentile(b, 97.5)
rows = []
for tgt, yc, sfx, pcols in (('flower', 'y_flower', 'fl', ['photo_flowering_blanked', 'photo_flower_blanked', 'photo_flowering_whole', 'photo_flower_whole']), ('fruit', 'y_fruit', 'fr', ['photo_fruiting_blanked', 'photo_fruit_blanked', 'photo_fruiting_whole', 'photo_fruit_whole'])):
    for setting in ('GI', 'G'):
        for kind in ('whole', 'cat', 'sets'):
            c = f'{setting}_{kind}_{sfx}'; z = o[o[c].notna() & (o[yc] >= 0)]
            a, lo, hi = ci(z[yc], z[c]); rows.append(dict(target=tgt, held_out='genera and institutions' if setting == 'GI' else 'genera', model='sheet head: ' + kind, sheets=len(z), positives=int(z[yc].sum()), auc=a, lo=lo, hi=hi))
    z = o[o[f'GI_sets_{sfx}'].notna() & (o[yc] >= 0)]
    for c in pcols:
        zz = z[z[c].notna()]
        if len(zz) < 100: continue
        a, lo, hi = ci(zz[yc], zz[c]); a2, lo2, hi2 = ci(zz[yc], zz[f'GI_sets_{sfx}'])
        rows.append(dict(target=tgt, held_out='genera and institutions', model=c.replace('photo_', 'photograph head: ').replace('_', ', view '), sheets=len(zz), positives=int(zz[yc].sum()), auc=a, lo=lo, hi=hi, sheet_head_same_sheets=a2))
    # cleaner contrasts
    if tgt == 'flower':
        zz = z[z.cls.isin(['flower', 'sterile'])]; a, lo, hi = ci(zz[yc], zz[f'GI_sets_{sfx}']); rows.append(dict(target='flower-only against sterile', held_out='genera and institutions', model='sheet head: sets', sheets=len(zz), positives=int(zz[yc].sum()), auc=a, lo=lo, hi=hi))
        zz = z[z.cls.isin(['flower', 'fruit'])]; a, lo, hi = ci(zz[yc], zz[f'GI_sets_{sfx}']); rows.append(dict(target='flower-only against fruit-only', held_out='genera and institutions', model='sheet head: sets', sheets=len(zz), positives=int(zz[yc].sum()), auc=a, lo=lo, hi=hi))
        zz = z[z.cls.isin(['flower', 'sterile']) & z.photo_flowering_blanked.notna()]
        if len(zz) > 100: a, lo, hi = ci(zz[yc], zz.photo_flowering_blanked); rows.append(dict(target='flower-only against sterile', held_out='genera and institutions', model='photograph head: flowering, view blanked', sheets=len(zz), positives=int(zz[yc].sum()), auc=a, lo=lo, hi=hi))
    else:
        zz = z[z.cls.isin(['fruit', 'sterile'])]; a, lo, hi = ci(zz[yc], zz[f'GI_sets_{sfx}']); rows.append(dict(target='fruit-only against sterile', held_out='genera and institutions', model='sheet head: sets', sheets=len(zz), positives=int(zz[yc].sum()), auc=a, lo=lo, hi=hi))
r = pd.DataFrame(rows); r.to_csv('detector_auc.tsv', sep='\t', index=False); pd.set_option('display.width', 220); print(r.round(3).to_string(index=False))
# thresholds: equal sensitivity and specificity on the doubly held-out sheets
thr = {}
for tgt, yc, sfx in (('flower', 'y_flower', 'fl'), ('fruit', 'y_fruit', 'fr')):
    z = o[o[f'GI_sets_{sfx}'].notna() & (o[yc] >= 0)]; fpr, tpr, t = roc_curve(z[yc], z[f'GI_sets_{sfx}']); k = np.argmin(np.abs(tpr - (1 - fpr)))
    thr[tgt] = float(t[k]); thr[tgt + '_sensitivity'] = float(tpr[k]); thr[tgt + '_specificity'] = float(1 - fpr[k])
    for cut in (0.8, 0.9):
        s = z[f'GI_sets_{sfx}'] >= cut; thr[f'{tgt}_precision_at_{cut}'] = float(z[yc][s].mean()); thr[f'{tgt}_recall_at_{cut}'] = float(s[z[yc] == 1].mean())
    thr[tgt + '_prevalence_labelled'] = float(z[yc].mean())
json.dump(thr, open('detector/thresholds.json', 'w'), indent=1); print(json.dumps(thr, indent=1))
# per institution (held out), sets model
pi = []
for i, z in o[o.GI_sets_fl.notna()].groupby('institution'):
    d = dict(institution=i, sheets=len(z))
    for tgt, yc, c in (('flower', 'y_flower', 'GI_sets_fl'), ('fruit', 'y_fruit', 'GI_sets_fr')):
        q = z[z[yc] >= 0]; d[tgt + '_share'] = round(q[yc].mean(), 3) if len(q) else None
        d[tgt + '_auc'] = round(roc_auc_score(q[yc], q[c]), 3) if (q[yc] == 1).sum() >= 30 and (q[yc] == 0).sum() >= 30 else None
    pi.append(d)
pi = pd.DataFrame(pi).sort_values('sheets', ascending=False); pi.to_csv('detector_by_institution.tsv', sep='\t', index=False); print(pi.head(25).to_string(index=False))
print('institution-level share of flowering labels: sd', o.groupby('institution').y_flower.apply(lambda s: s[s >= 0].mean()).std())
