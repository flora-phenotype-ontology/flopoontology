"""Download the herbarium sheets of a pilot list, shrink them, and store them in tar shards.

    fetch_sheets.py PILOT.tsv OUTDIR [--long 2000] [--limit N] [--per-host N]

PILOT.tsv is written by dwca_manifest.py (columns ..., gbifID, ..., format, url).  Each image host has its own
queue and its own few worker threads, so no publisher sees more than a handful of parallel requests, and a slow
host does not hold up the others.  Images are decoded, reduced to --long pixels on the long side, and written as
JPEG into OUTDIR/shards/sheets-NNNNN.tar (member name gbifID.jpg).  OUTDIR/done.tsv has one line per sheet
(gbifID, status, shard, width, height, bytes, original width, original height); a restart skips what is there.
A host that refuses or never answers is left alone after 40 failures (status host-off); nothing is worked around.
"""
import argparse, collections, csv, hashlib, io, os, queue, signal, sys, tarfile, threading, time
from urllib.parse import urlsplit

import requests
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
SKIP_FORMATS = {"image/tiff", "image/dng", "dzi", "text/html", "tiff"}
AGENT = "herbarium-trait-research/0.1 (academic, non-commercial; python-requests)"
STOP = threading.Event()


def shrink(data, long_side):
    im = Image.open(io.BytesIO(data))
    ow, oh = im.size
    im.draft("RGB", (long_side, long_side))
    im = im.convert("RGB")
    if max(im.size) > long_side:
        s = long_side / max(im.size)
        im = im.resize((max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=88)
    return out.getvalue(), im.size[0], im.size[1], ow, oh


def host_worker(host, q, results, long_side, state):
    s = requests.Session()
    s.headers["User-Agent"] = AGENT
    while not STOP.is_set():
        try:
            gid, url = q.get_nowait()
        except queue.Empty:
            return
        if state["dead"]:
            results.put((gid, "host-off", None, 0, 0, 0, 0))
            continue
        status, payload = "fail", None
        for attempt in range(3):
            wait = state["wait"]
            if wait:
                time.sleep(wait)
            try:
                r = s.get(url, timeout=(20, 120))
                if r.status_code in (429, 503):
                    state["wait"] = min(60.0, max(2.0, state["wait"] * 2))
                    status = f"http-{r.status_code}"
                    continue
                if r.status_code != 200:
                    status = f"http-{r.status_code}"
                    if r.status_code in (403, 404, 410):
                        break
                    continue
                state["wait"] = max(0.0, state["wait"] / 2 - 0.1)
                payload = shrink(r.content, long_side)
                status = "ok"
                break
            except requests.RequestException as e:
                status = "net-" + type(e).__name__
                time.sleep(2 + 3 * attempt)
            except Exception as e:                      # not an image, or broken image
                status = "img-" + type(e).__name__
                break
        if status == "ok":
            state["bad"] = 0
            results.put((gid, "ok") + payload)
        else:
            state["bad"] += 1
            if state["bad"] >= state["limit"]:                        # 40 failures in a row:   # host refuses or is unreachable: stop asking
                state["dead"] = True
            results.put((gid, status, None, 0, 0, 0, 0))
        if status == "ok":
            state["ok"] += 1
        time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pilot")
    ap.add_argument("out")
    ap.add_argument("--long", type=int, default=2000)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--per-host", type=int, default=0, help="for a test: at most this many sheets per host")
    ap.add_argument("--shard", type=int, default=2000)
    ap.add_argument("--gbif-cache", metavar="DONE.tsv", help="fetch from GBIF's image cache (at most 1,200 pixels) "
                    "the sheets that DONE.tsv of a direct run lists as not delivered")
    ap.add_argument("--threads", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "shards"), exist_ok=True)
    done_path = os.path.join(a.out, "done.tsv")
    done = set()
    if os.path.exists(done_path):
        for line in open(done_path):
            p = line.split("\t")
            if len(p) > 1 and p[1] in ("ok", "skip-format", "http-404", "http-410"):
                done.add(p[0])
    hosts = collections.defaultdict(list)
    skipped = []
    want = None
    if a.gbif_cache:
        last = {}
        for line in open(a.gbif_cache):
            q = line.split("\t")
            if len(q) > 1:
                last[q[0]] = q[1]
        want = {g for g, st in last.items() if not st.startswith("ok") and st not in ("http-404", "http-410")}
    with open(a.pilot, newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            gid, url = row["gbifID"], row["url"]
            if gid in done:
                continue
            if want is not None:
                if gid in want and "mediaphoto.mnhn.fr" not in url:      # GBIF has no copies of the Paris images
                    m = hashlib.md5(url.encode()).hexdigest()
                    hosts["api.gbif.org"].append(
                        (gid, f"https://api.gbif.org/v1/image/cache/occurrence/{gid}/media/{m}"))
                continue
            if row["format"] in SKIP_FORMATS or not url.startswith("http"):
                skipped.append(gid)
                continue
            hosts[urlsplit(url).netloc].append((gid, url))
    for h in hosts:
        hosts[h].sort(key=lambda t: hashlib.md5(t[0].encode()).hexdigest())
        if a.per_host:
            hosts[h] = hosts[h][:a.per_host]
    total = sum(len(v) for v in hosts.values())
    if a.limit:
        total = min(total, a.limit)
    print(f"to fetch {total} sheets on {len(hosts)} hosts; done before {len(done)}; skipped formats {len(skipped)}", flush=True)

    signal.signal(signal.SIGTERM, lambda *_: STOP.set())
    signal.signal(signal.SIGINT, lambda *_: STOP.set())
    results = queue.Queue(maxsize=400)
    threads, left = [], a.limit or None
    for h, items in sorted(hosts.items(), key=lambda kv: -len(kv[1])):
        if left is not None:
            items = items[:left]
            left -= len(items)
        if not items:
            continue
        q = queue.Queue()
        for it in items:
            q.put(it)
        n = a.threads or (3 if len(items) > 10000 else 2)
        state = {"wait": 0.0, "bad": 0, "ok": 0, "dead": False, "limit": 3000 if a.gbif_cache else 40}
        for _ in range(n):
            t = threading.Thread(target=host_worker, args=(h, q, results, a.long, state), daemon=True)
            t.start()
            threads.append(t)

    log = open(done_path, "a")
    for gid in skipped:
        log.write(f"{gid}\tskip-format\t\t0\t0\t0\t0\t0\n")
    n_shard = len([x for x in os.listdir(os.path.join(a.out, "shards")) if x.endswith(".tar")])
    tar, in_tar, name = None, 0, ""
    got = bad = nbytes = 0
    t0 = time.time()
    fails = collections.Counter()
    while True:
        try:
            gid, status, data, w, h, ow, oh = results.get(timeout=5)
        except queue.Empty:
            if not any(t.is_alive() for t in threads):
                break
            continue
        if status == "ok":
            if tar is None or in_tar >= a.shard:
                if tar:
                    tar.close()
                name = f"sheets-{n_shard:05d}.tar"
                tar = tarfile.open(os.path.join(a.out, "shards", name), "w")
                n_shard += 1
                in_tar = 0
            ti = tarfile.TarInfo(gid + ".jpg")
            ti.size = len(data)
            ti.mtime = int(time.time())
            tar.addfile(ti, io.BytesIO(data))
            in_tar += 1
            got += 1
            nbytes += len(data)
            log.write(f"{gid}\tok\t{name}\t{w}\t{h}\t{len(data)}\t{ow}\t{oh}\n")
        else:
            bad += 1
            fails[status] += 1
            log.write(f"{gid}\t{status}\t\t0\t0\t0\t0\t0\n")
        if (got + bad) % 2000 == 0:
            log.flush()
            el = time.time() - t0
            print(f"{got} ok, {bad} failed, {nbytes / 1e9:.1f} GB, {got / el:.1f} sheets/s; failures {dict(fails.most_common(5))}", flush=True)
    if tar:
        tar.close()
    log.close()
    print(f"end: {got} ok, {bad} failed, {nbytes / 1e9:.2f} GB in {(time.time() - t0) / 3600:.2f} h; failures {dict(fails)}", flush=True)


if __name__ == "__main__":
    main()
