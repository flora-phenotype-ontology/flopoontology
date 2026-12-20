"""Download USA-NPN individual-phenometric summaries (open API, no login) for fruit phenophases, per species, 2009-2025.
Same call as ~/tmp/paper-d/flowering/09_npn_fetch.py; phenophases: Fruits (516), Ripe fruits (390, 202), First fruit (124),
First fruit ripe (60, 73), Ripe seeds (227). Species: those with a non-empty open-flower file from the earlier fetch."""
import json, subprocess, os, concurrent.futures as cf
SRC = os.path.expanduser('~/tmp/paper-d/flowering/npn'); D = '/mnt/data1/leechuck/paper-e/fruit/npn'
KEEP = [516, 390, 202, 124, 60, 73, 227]
def get(sid):
    out = f"{D}/by_species/{sid}.json"
    if os.path.exists(out): return sid, 'cached'
    a = ['curl', '-s', '-m', '300', '-A', 'research-client/1.0', '-G', 'https://services.usanpn.org/npn_portal/observations/getSummarizedData.json', '--data-urlencode', 'request_src=research-client',
         '--data-urlencode', 'start_date=2009-01-01', '--data-urlencode', 'end_date=2025-12-31', '--data-urlencode', f"species_id[0]={sid}", '-o', out + '.tmp']
    for i, p in enumerate(KEEP): a += ['--data-urlencode', f'phenophase_id[{i}]={p}']
    r = subprocess.run(a, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out + '.tmp'): return sid, 'fail'
    os.rename(out + '.tmp', out); return sid, os.path.getsize(out)
if __name__ == '__main__':
    todo = [int(f[:-5]) for f in os.listdir(SRC + '/by_species') if f.endswith('.json') and os.path.getsize(f'{SRC}/by_species/{f}') > 10]
    print(len(todo), flush=True)
    with cf.ThreadPoolExecutor(3) as ex:
        for r in ex.map(get, todo): print(r, flush=True)
