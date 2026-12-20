"""Organ and phenology heads (deploy/atlas/vision/organ-heads/*.pt) -> numpy arrays, so the field test runs without torch."""
import torch, numpy as np
H = '/mnt/data2/leechuck/flopoontology/deploy/atlas/vision/organ-heads/'
out = {}
for n in ('organ', 'phenology'):
    sd = torch.load(H + n + '-head.pt', map_location='cpu')
    for k, v in sd.items(): out[n + '.' + k] = v.numpy()
np.savez('data/organ-heads.npz', **out); print({k: v.shape for k, v in out.items()})
