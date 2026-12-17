"""BioCLIP 2 embeddings of herbarium sheets with labels blanked: the whole sheet and a grid of tiles.

    python embed_tiles.py SHARD_DIR BOX_DIR EMB_DIR --model DIR [--nx 3 --ny 4] [--batch 24] [--workers 6] [--hours 1.8] [--keep-labels]

SHARD_DIR: tar files of fetch_sheets.py (sheets-NNNNN.tar, members gbifID.jpg, long side 2,000 pixels).  BOX_DIR: the
boxes of detect_components.py (sheets-NNNNN.tsv; a tar without its box file is left for later).  Every detected
component (labels, stamps, barcode numbers, colour charts, scale bars, tags, handwriting) is painted over with the
sheet's paper colour (median of a thumbnail), so text and institution marks cannot be read; --keep-labels skips this.
Views per sheet: the whole sheet padded to a square, and nx x ny square tiles that cover the sheet with overlap (for a
landscape sheet ny x nx), each reduced to the model's input size.  Output per tar: EMB_DIR/sheets-NNNNN.npy (n, 768;
whole sheet), tiles-NNNNN.npy (n, nx*ny, 768), both float16 and L2-normalised, with sheets-NNNNN.ids and
tiles-NNNNN.ids (gbifID, same order).  Workers share the tars through lock directories.
"""
import argparse, io, json, math, os, socket, tarfile, time
from pathlib import Path
import numpy as np
import torch
from PIL import Image, ImageDraw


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


def read_boxes(path):
    boxes = {}
    for line in open(path):
        p = line.rstrip('\n').split('\t')
        g = int(p[0]); boxes.setdefault(g, [])
        if len(p) >= 9 and p[3] != 'none':
            boxes[g].append(tuple(float(x) for x in p[5:9]))
    return boxes


class Shard(torch.utils.data.IterableDataset):
    def __init__(self, path, boxes, transform, nx, ny, blank):
        self.path, self.boxes, self.transform, self.nx, self.ny, self.blank = path, boxes, transform, nx, ny, blank

    def __iter__(self):
        info = torch.utils.data.get_worker_info()
        w, nw = (0, 1) if info is None else (info.id, info.num_workers)
        with tarfile.open(self.path) as tar:
            for k, m in enumerate(_members(tar)):
                if k % nw != w:
                    continue
                try:
                    g = int(m.name.split('.')[0])
                    if g not in self.boxes:
                        continue
                    img = Image.open(io.BytesIO(tar.extractfile(m).read())).convert('RGB')
                    w0, h0 = img.size
                    th = np.asarray(img.resize((64, 64), Image.BILINEAR)).reshape(-1, 3)
                    paper = tuple(int(x) for x in np.median(th, 0))
                    if self.blank and self.boxes[g]:
                        d = ImageDraw.Draw(img)
                        for x1, y1, x2, y2 in self.boxes[g]:
                            d.rectangle([max(0, (x1 - 0.01) * w0), max(0, (y1 - 0.01) * h0), min(w0, (x2 + 0.01) * w0), min(h0, (y2 + 0.01) * h0)], fill=paper)
                    side = max(w0, h0)
                    sq = Image.new('RGB', (side, side), paper)
                    sq.paste(img, ((side - w0) // 2, (side - h0) // 2))
                    views = [self.transform(sq)]
                    nx, ny = (self.nx, self.ny) if h0 >= w0 else (self.ny, self.nx)
                    s = min(max(math.ceil(w0 / nx), math.ceil(h0 / ny)), w0, h0)
                    for yy in np.linspace(0, h0 - s, ny):
                        for xx in np.linspace(0, w0 - s, nx):
                            views.append(self.transform(img.crop((int(xx), int(yy), int(xx) + s, int(yy) + s))))
                    yield g, torch.stack(views)
                except Exception:
                    continue


def bioclip2(a):
    import open_clip
    cfg = json.loads((a.model / 'open_clip_config.json').read_text())['preprocess_cfg']
    model, _, transform = open_clip.create_model_and_transforms('ViT-L-14', pretrained=str(a.model / 'open_clip_model.safetensors'),
                                                                device='cuda', image_mean=cfg['mean'], image_std=cfg['std'])
    model.eval()
    return model.encode_image, transform, 768


def dinov3(a):
    """DINOv3 ViT-L/16 with the embedding of the photograph model (bulk_embed_dino.py): CLS token of the last four blocks and
    the mean patch token of the last block, each L2-normalised, concatenated and reduced to 1024 dimensions by the same PCA."""
    import timm
    from torchvision import transforms as T
    net = timm.create_model('vit_large_patch16_dinov3', pretrained=True, num_classes=0,
                            pretrained_cfg_overlay={'file': str(a.model / 'model.safetensors'), 'num_classes': 0}).cuda().eval()
    z = np.load(a.pca or a.model / 'pca-l256.npz')
    pmean, pcomp = torch.from_numpy(z['mean']).cuda().float(), torch.from_numpy(z['comp']).cuda().float()
    transform = T.Compose([T.Resize((a.size, a.size), interpolation=T.InterpolationMode.BICUBIC), T.ToTensor(),
                           T.Normalize((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))])

    def embed(x):
        res = net.forward_intermediates(x, indices=4, return_prefix_tokens=True, norm=True, output_fmt='NLC', intermediates_only=True)
        F = torch.nn.functional
        parts = [F.normalize(pre[:, 0].float(), dim=-1) for _, pre in res] + [F.normalize(res[-1][0].float().mean(1), dim=-1)]
        return (torch.cat(parts, 1) - pmean) @ pcomp.T
    return embed, transform, int(pcomp.shape[0])


def main():
    a = argparse.ArgumentParser()
    a.add_argument('shards', type=Path); a.add_argument('boxes', type=Path); a.add_argument('out', type=Path); a.add_argument('--model', type=Path, required=True)
    a.add_argument('--nx', type=int, default=3); a.add_argument('--ny', type=int, default=4)
    a.add_argument('--batch', type=int, default=24); a.add_argument('--workers', type=int, default=6); a.add_argument('--hours', type=float, default=1.8)
    a.add_argument('--keep-labels', action='store_true'); a.add_argument('--limit', type=int, default=0, help='stop after this many tars (test)')
    a.add_argument('--encoder', choices=['bioclip2', 'dinov3'], default='bioclip2')
    a.add_argument('--pca', type=Path, help='dinov3: the PCA of the photograph embedding (5 x 1024 -> 1024)'); a.add_argument('--size', type=int, default=256)
    a = a.parse_args()
    if a.encoder == 'dinov3':
        model, transform, dim = dinov3(a)
    else:
        model, transform, dim = bioclip2(a)
    t0 = time.time()
    half = torch.cuda.get_device_capability()[0] >= 7
    print(torch.cuda.get_device_name(), 'float16' if half else 'float32', flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    me = f"{socket.gethostname()}-{os.getpid()}"
    done = tars = 0
    V = 1 + a.nx * a.ny
    while True:
        claimed = None
        for f in sorted(a.shards.glob('sheets-*.tar')):
            if (a.out / (f.stem + '.ids')).exists() or not (a.boxes / (f.stem + '.tsv')).exists() or time.time() - f.stat().st_mtime < 1200:
                continue
            lock = a.out / (f.stem + '.lock')
            try:
                lock.mkdir()
            except FileExistsError:
                if time.time() - lock.stat().st_mtime < 7200:
                    continue
            (lock / me).touch(); claimed = (f, lock); break
        if claimed is None:
            print('nothing left to claim', flush=True); break
        f, lock = claimed
        ds = Shard(f, read_boxes(a.boxes / (f.stem + '.tsv')), transform, a.nx, a.ny, not a.keep_labels)
        loader = torch.utils.data.DataLoader(ds, batch_size=a.batch, num_workers=a.workers, pin_memory=True)
        embs, ids = [], []
        with torch.no_grad(), torch.autocast('cuda', dtype=torch.float16, enabled=half):
            for i, x in loader:
                z = model(x.flatten(0, 1).cuda(non_blocking=True)).float()
                z = torch.nn.functional.normalize(z, dim=-1).view(len(i), V, -1)
                embs.append(z.half().cpu().numpy()); ids += i.tolist()
        e = np.concatenate(embs) if embs else np.zeros((0, V, dim), np.float16)
        np.save(a.out / (f.stem + '.npy'), e[:, 0]); np.save(a.out / (f.stem.replace('sheets', 'tiles') + '.npy'), e[:, 1:])
        txt = '\n'.join(map(str, ids)) + '\n'
        (a.out / (f.stem.replace('sheets', 'tiles') + '.ids')).write_text(txt); (a.out / (f.stem + '.ids')).write_text(txt)
        for x in lock.iterdir():
            x.unlink()
        lock.rmdir()
        done += len(ids); tars += 1
        print(f'{f.stem} {len(ids)}; {done / (time.time() - t0):.1f} sheets/s', flush=True)
        if time.time() - t0 > a.hours * 3600 or (a.limit and tars >= a.limit):
            print('time is up', flush=True); break


if __name__ == '__main__':
    main()
