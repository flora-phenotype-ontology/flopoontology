"""DINOv3 image embeddings of the tar shards of every batch (standalone; one GPU; resumable per shard).

    python bulk_embed_dino.py IMAGES_DIR EMB_DIR --weights model.safetensors --pca pca.npz [--arch vit_large_patch16_dinov3 --size 256]

The same worker scheme as ``bulk_embed.py`` (lock directory per shard, any number of workers on any GPU type), and the same
embedding as ``embed_dino.py`` on ORIX: the photograph is decoded to a 448 x 448 square (short side to 448, centre crop), resized
to --size on the GPU, and the CLS token of the last four blocks and the mean patch token of the last block (after the final norm,
each L2-normalised) are projected to 1024 dimensions with the PCA of the pilot embeddings (``pilot-v1/emb-d3-l256/pca.npz``), so
that heads fitted on the pilot embeddings read these rows. Writes EMB_DIR/batch-NNNN/shard-NNNNN.npy (float16, one row per
readable image) and .ids. Pascal cards (GTX 1080 Ti, P100) compute in float32, newer cards in float16.
"""
import argparse, io, json, tarfile
from pathlib import Path
import numpy as np
import torch
from PIL import Image

SIDE = 448
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


class Shard(torch.utils.data.IterableDataset):
    """The images of one tar file, split over the data-loader workers by position."""
    def __init__(self, path):
        self.path = path

    def __iter__(self):
        info = torch.utils.data.get_worker_info()
        w, nw = (0, 1) if info is None else (info.id, info.num_workers)
        with tarfile.open(self.path) as tar:
            for k, m in enumerate(tar):
                if k % nw != w:
                    continue
                try:
                    im = Image.open(io.BytesIO(tar.extractfile(m).read()))
                    im.draft('RGB', (SIDE, SIDE))
                    im = im.convert('RGB')
                    iw, ih = im.size
                    s = SIDE / min(iw, ih)
                    im = im.resize((max(SIDE, round(iw * s)), max(SIDE, round(ih * s))), Image.BICUBIC)
                    iw, ih = im.size
                    l, t = (iw - SIDE) // 2, (ih - SIDE) // 2
                    yield int(m.name.split('.')[0]), torch.from_numpy(np.asarray(im.crop((l, t, l + SIDE, t + SIDE))).copy()).permute(2, 0, 1)
                except Exception:
                    continue


def main():
    a = argparse.ArgumentParser()
    a.add_argument('shards', type=Path); a.add_argument('out'); a.add_argument('--weights', type=Path, required=True)
    a.add_argument('--pca', type=Path, required=True); a.add_argument('--arch', default='vit_large_patch16_dinov3'); a.add_argument('--size', type=int, default=256)
    a.add_argument('--batch', type=int, default=128); a.add_argument('--workers', type=int, default=6); a.add_argument('--hours', type=float, default=6.5)
    a.add_argument('--max-shards', type=int, default=0, help='test runs')
    a = a.parse_args()
    import timm
    import torch.nn.functional as F
    model = timm.create_model(a.arch, pretrained=True, num_classes=0, pretrained_cfg_overlay={'file': str(a.weights), 'num_classes': 0}).cuda().eval()
    z = np.load(a.pca)
    pmean, pcomp = torch.from_numpy(z['mean']).cuda(), torch.from_numpy(z['comp']).cuda()
    mean, std = torch.tensor(MEAN, device='cuda').view(1, 3, 1, 1), torch.tensor(STD, device='cuda').view(1, 3, 1, 1)

    def embed(x):
        x = x.float() / 255
        if a.size != SIDE:
            x = F.interpolate(x, size=(a.size, a.size), mode='bicubic', antialias=True, align_corners=False).clamp_(0, 1)
        res = model.forward_intermediates((x - mean) / std, indices=4, return_prefix_tokens=True, norm=True, output_fmt='NLC', intermediates_only=True)
        parts = [F.normalize(pre[:, 0].float(), dim=-1) for _, pre in res] + [F.normalize(res[-1][0].float().mean(1), dim=-1)]
        return (torch.cat(parts, 1) - pmean) @ pcomp.T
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
        loader = torch.utils.data.DataLoader(Shard(f), batch_size=a.batch, num_workers=a.workers, pin_memory=True)
        embs, ids = [], []
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.float16, enabled=half):
            for i, x in loader:
                z = embed(x.cuda(non_blocking=True))
                embs.append(z.half().cpu().numpy()); ids += i.tolist()
        assert len(ids) > 0.5 * sum(1 for _ in open(f.with_suffix('.tsv'))) - 1, f'{f}: only {len(ids)} images read'
        np.save(odir / (f.stem + '.npy'), np.concatenate(embs) if embs else np.zeros((0, 1024), np.float16))
        (odir / (f.stem + '.ids')).write_text('\n'.join(map(str, ids)) + '\n')
        for x in lock.iterdir():
            x.unlink()
        lock.rmdir()
        done += len(ids)
        print(f'{odir.name}/{f.stem} {len(ids)}; {done / (time.time() - t0):.0f}/s', flush=True)
        if a.max_shards and done >= a.max_shards * 9000:
            break
        if time.time() - t0 > a.hours * 3600:
            print('time is up', flush=True); break


if __name__ == '__main__':
    main()
