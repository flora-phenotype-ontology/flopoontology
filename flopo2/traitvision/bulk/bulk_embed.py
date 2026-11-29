"""BioCLIP 2 image embeddings of the tar shards of one batch (standalone; one GPU; resumable per shard).

    python bulk_embed.py IMAGES_DIR EMB_DIR --model DIR [--batch 256] [--workers 6] [--hours 6.5]

A worker: it goes through the downloaded batches (IMAGES_DIR/batch-NNNN with a DONE file), claims one shard at a time
and writes EMB_DIR/batch-NNNN/shard-NNNNN.npy (float16, L2-normalised, one row per readable image) and .ids (photo ids,
same order). Any number of workers can run at the same time on any GPU: a shard is claimed by creating a lock directory,
which is atomic; a lock older than two hours belongs to a worker that died and is taken over. A worker stops before
--hours so that it does not leave a half-done shard. Pascal cards (GTX 1080 Ti, P100) compute in float32, because their
float16 is slow; newer cards use float16.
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
                    img = Image.open(io.BytesIO(tar.extractfile(m).read())).convert('RGB')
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
        for bdir in sorted(images.glob('batch-*')):
            if not (bdir / 'DONE').exists():
                continue
            odir = out / bdir.name
            if (odir / 'DONE').exists():
                continue
            odir.mkdir(parents=True, exist_ok=True)
            todo = [f for f in sorted(bdir.glob('shard-*.tar')) if not (odir / (f.stem + '.ids')).exists()]
            if not todo:
                (odir / 'DONE').touch(); continue
            for f in todo:
                lock = odir / (f.stem + '.lock')
                try:
                    lock.mkdir()
                except FileExistsError:
                    if time.time() - lock.stat().st_mtime < 7200:
                        continue
                (lock / me).touch(); claimed = (f, odir, lock); break
            if claimed:
                break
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
        print(f'{odir.name}/{f.stem} {len(ids)}; {done / (time.time() - t0):.0f}/s', flush=True)
        if time.time() - t0 > a.hours * 3600:
            print('time is up', flush=True); break


if __name__ == '__main__':
    main()
