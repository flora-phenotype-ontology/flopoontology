"""Sheet components (labels, stamps, barcodes, scale, colour chart) on herbarium sheets, with the Hespi detector.

    detect_components.py SHARD_DIR OUT_DIR --weights sheet-component.pt [--res 1280] [--batch 32] [--hours 1.8]

Detector: the YOLOv8 sheet-component model released with Hespi (Turnbull et al. 2024), used as released.  For each
tar of fetch_sheets.py one file OUT_DIR/sheets-NNNNN.tsv: gbifID, width, height, class, confidence and the box as
fractions of width and height (x1, y1, x2, y2); a sheet without boxes gets one line with class "none".  Workers share
the tars through lock directories; a tar touched in the last 20 minutes is still being written.
"""
import argparse, io, os, socket, tarfile, time
from pathlib import Path
from PIL import Image


def _members(tar):
    """Members of a tar; an archive cut short by a download restart ends early instead of raising."""
    it = iter(tar)
    while True:
        try:
            yield next(it)
        except StopIteration:
            return
        except tarfile.ReadError:
            return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("shards", type=Path); ap.add_argument("out", type=Path); ap.add_argument("--weights", required=True)
    ap.add_argument("--res", type=int, default=1280); ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--conf", type=float, default=0.25); ap.add_argument("--hours", type=float, default=1.8)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    from ultralytics import YOLO
    model = YOLO(a.weights)
    names = model.names
    print(names, flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    me = f"{socket.gethostname()}-{os.getpid()}"
    t0, done = time.time(), 0
    while time.time() - t0 < a.hours * 3600:
        claimed = None
        for f in sorted(a.shards.glob("sheets-*.tar")):
            if (a.out / (f.stem + ".tsv")).exists() or time.time() - f.stat().st_mtime < 1200:
                continue
            lock = a.out / (f.stem + ".lock")
            try:
                lock.mkdir()
            except FileExistsError:
                if time.time() - lock.stat().st_mtime < 7200:
                    continue
            (lock / me).touch(); claimed = (f, lock); break
        if claimed is None:
            print("nothing left to claim", flush=True); break
        f, lock = claimed
        lines = []

        def run(ids, ims):
            for g, im, r in zip(ids, ims, model.predict(ims, imgsz=a.res, conf=a.conf, verbose=False)):
                w, h = im.size
                b = r.boxes
                if len(b) == 0:
                    lines.append(f"{g}\t{w}\t{h}\tnone\t0\t0\t0\t0\t0")
                for c, p, xy in zip(b.cls.tolist(), b.conf.tolist(), b.xyxyn.tolist()):
                    lines.append(f"{g}\t{w}\t{h}\t{names[int(c)]}\t{p:.3f}\t" + "\t".join(f"{v:.4f}" for v in xy))

        ids, ims = [], []
        with tarfile.open(f) as tar:
            for m in _members(tar):
                try:
                    im = Image.open(io.BytesIO(tar.extractfile(m).read())).convert("RGB")
                except Exception:
                    continue
                ids.append(m.name.split(".")[0]); ims.append(im)
                if len(ims) == a.batch:
                    run(ids, ims); ids, ims = [], []
                if a.limit and len(lines) > a.limit:
                    break
        if ims:
            run(ids, ims)
        tmp = a.out / (f.stem + ".tmp")
        tmp.write_text("\n".join(lines) + "\n"); tmp.rename(a.out / (f.stem + ".tsv"))
        for x in lock.iterdir():
            x.unlink()
        lock.rmdir()
        done += len({l.split("\t")[0] for l in lines})
        print(f"{f.stem} sheets so far {done}; {done / (time.time() - t0):.1f}/s", flush=True)


if __name__ == "__main__":
    main()
