"""Download the photographs of one batch into tar shards (standalone, standard library; resumable).

    python bulk_download.py MANIFEST OUTDIR [--threads 64] [--shard 10000]

Images are the "medium" size (longest side 500 px) of the iNaturalist Open Data bucket. OUTDIR/shard-NNNNN.tar holds up to
--shard images named <photo_id>.<extension>; OUTDIR/shard-NNNNN.tsv lists every photo id of the shard with ok or the error.
A shard that has its .tsv is complete and is skipped on a second run.
"""
import argparse, csv, io, tarfile, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BUCKET = 'https://inaturalist-open-data.s3.amazonaws.com/photos'


def fetch(job):
    photo_id, ext = job
    err = ''
    for attempt in range(4):
        try:
            req = urllib.request.Request(f'{BUCKET}/{photo_id}/medium.{ext}', headers={'User-Agent': 'research-client/1.0'})
            return photo_id, ext, urllib.request.urlopen(req, timeout=60).read(), 'ok'
        except urllib.error.HTTPError as e:
            err = f'http {e.code}'
            if e.code in (403, 404):
                break
        except Exception as e:
            err = type(e).__name__
        time.sleep(2 * (attempt + 1))
    return photo_id, ext, None, err


def main():
    a = argparse.ArgumentParser()
    a.add_argument('manifest'); a.add_argument('outdir', type=Path); a.add_argument('--threads', type=int, default=64); a.add_argument('--shard', type=int, default=10000)
    a = a.parse_args(); a.outdir.mkdir(parents=True, exist_ok=True)
    jobs = [(r['photo_id'], r['extension']) for r in csv.DictReader(open(a.manifest), delimiter='\t')]
    t0, done, bad = time.time(), 0, 0
    with ThreadPoolExecutor(a.threads) as pool:
        for k in range(0, len(jobs), a.shard):
            stem = a.outdir / f'shard-{k // a.shard:05d}'
            if stem.with_suffix('.tsv').exists():
                continue
            tmp = stem.with_suffix('.tar.part'); status = []
            with tarfile.open(tmp, 'w') as tar:
                for photo_id, ext, data, state in pool.map(fetch, jobs[k:k + a.shard]):
                    status.append(f'{photo_id}\t{state}')
                    if data is None:
                        bad += 1; continue
                    info = tarfile.TarInfo(f'{photo_id}.{ext}'); info.size = len(data); tar.addfile(info, io.BytesIO(data)); done += 1
            tmp.rename(stem.with_suffix('.tar')); stem.with_suffix('.tsv').write_text('\n'.join(status) + '\n')
            print(f'{stem.name} total ok {done} failed {bad} {done / (time.time() - t0):.0f}/s', flush=True)
    print('done', done, 'failed', bad, flush=True)


if __name__ == '__main__':
    main()
