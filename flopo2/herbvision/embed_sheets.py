"""Whole-sheet BioCLIP 2 embeddings of herbarium sheets (baseline: one 224-pixel view of the whole sheet).

    python embed_sheets.py SHARD_DIR EMB_DIR --model DIR [--batch 256] [--workers 6] [--hours 6.5]

SHARD_DIR holds the tar files of fetch_sheets.py (sheets-NNNNN.tar, members gbifID.jpg).  The sheet is padded to a
square with its border colour and reduced to the model's input size, so nothing is cropped away.  Output per tar:
EMB_DIR/sheets-NNNNN.npy (float16, L2-normalised) and .ids (gbifID, same order).  Workers share the tars through lock
directories as in bulk_embed.py; a tar touched in the last 20 minutes is still being written and is left alone.
"""
import argparse, io, json, tarfile
from pathlib import Path
import numpy as np
import torch
from PIL import Image


class Shard(torch.utils.data.IterableDataset):
    """The images of one tar file, split over the data-loader workers by position."""
    def __init__(self, path, transform):
        self.path, self.transform = path, transform

    def __iter__(self):
        info = torch.utils.data.get_worker_info()
        w, nw = (0, 1) if info is None else (info.id, info.num_workers)
        with tarfile.open(self.path) as tar:
            for k, m in enumerate(tar):
                if k % nw != w:
                    continue
                try:
                    img = Image.open(io.BytesIO(tar.extractfile(m).read()))
                    img.draft('RGB', (448, 448))
                    img = img.convert('RGB')
                    w0, h0 = img.size
                    side = max(w0, h0)
                    sq = Image.new('RGB', (side, side), img.getpixel((3, 3)))
                    sq.paste(img, ((side - w0) // 2, (side - h0) // 2))
                    img = sq
                    yield int(m.name.split('.')[0]), self.transform(img)
                except Exception:
                    continue


def main():
    a = argparse.ArgumentParser()
    a.add_argument('shards', type=Path); a.add_argument('out'); a.add_argument('--model', type=Path, required=True)
    a.add_argument('--batch', type=int, default=256); a.add_argument('--workers', type=int, default=6); a.add_argument('--hours', type=float, default=6.5)
    a = a.parse_args()
    import open_clip
    cfg = json.loads((a.model / 'open_clip_config.json').read_text())['preprocess_cfg']
    model, _, transform = open_clip.create_model_and_transforms('ViT-L-14', pretrained=str(a.model / 'open_clip_model.safetensors'),
                                                                device='cuda', image_mean=cfg['mean'], image_std=cfg['std'])
    model.eval()
    import os, socket, time
    t0 = time.time()
    half = torch.cuda.get_device_capability()[0] >= 7
    print(torch.cuda.get_device_name(), 'float16' if half else 'float32', flush=True)
    images, out = a.shards, Path(a.out)
    me = f"{socket.gethostname()}-{os.getpid()}"
    done = 0
    while True:
        claimed = None
        odir = out
        odir.mkdir(parents=True, exist_ok=True)
        for f in sorted(images.glob('sheets-*.tar')):
            if (odir / (f.stem + '.ids')).exists() or time.time() - f.stat().st_mtime < 1200:
                continue
            lock = odir / (f.stem + '.lock')
            try:
                lock.mkdir()
            except FileExistsError:
                if time.time() - lock.stat().st_mtime < 7200:
                    continue
            (lock / me).touch(); claimed = (f, odir, lock); break
        if claimed is None:
            print('nothing left to claim', flush=True); break
        f, odir, lock = claimed
        loader = torch.utils.data.DataLoader(Shard(f, transform), batch_size=a.batch, num_workers=a.workers, pin_memory=True)
        embs, ids = [], []
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.float16, enabled=half):
            for i, x in loader:
                z = torch.nn.functional.normalize(model.encode_image(x.cuda(non_blocking=True)).float(), dim=-1)
                embs.append(z.half().cpu().numpy()); ids += i.tolist()
        np.save(odir / (f.stem + '.npy'), np.concatenate(embs) if embs else np.zeros((0, 768), np.float16))
        (odir / (f.stem + '.ids')).write_text('\n'.join(map(str, ids)) + '\n')
        for x in lock.iterdir():
            x.unlink()
        lock.rmdir()
        done += len(ids)
        print(f'{f.stem} {len(ids)}; {done / (time.time() - t0):.0f}/s', flush=True)
        if time.time() - t0 > a.hours * 3600:
            print('time is up', flush=True); break


if __name__ == '__main__':
    main()
