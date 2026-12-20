import pandas as pd, sys
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 80); pd.set_option('display.max_rows', 200)
for t in sys.argv[1:]:
    g = pd.read_csv(f'g_results_{t}.tsv', sep='\t'); c = lambda a: g[a].round(2).astype(str) + ' (' + g[a + '_lo'].round(2).astype(str) + ', ' + g[a + '_hi'].round(2).astype(str) + ')'
    g['mean_ci'] = c('mean'); g['tau_ci'] = c('tau') if 'tau_lo' in g else ''; g['share>2 or <-2'] = c('share_abs_gt2'); g['share>2'] = c('share_gt2'); g['share<-2'] = c('share_lt_m2')
    print(g[['group', 'level', 'y', 'n', 'n_clusters', 'se_calibration', 'mean_ci', 'tau_ci', 'share>2 or <-2', 'share>2', 'share<-2', 'null_share_abs_gt2', 'raw_share_abs_gt2']].to_string(index=False))
