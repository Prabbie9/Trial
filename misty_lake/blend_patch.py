"""Feather re-rendered regions into the merged frame (no feather along the frame edge).
args: base.png out.png feather patch.png:x:y [patch.png:x:y ...]"""
import sys
import numpy as np
from PIL import Image
base, out, f, *ps = sys.argv[1:]; f = int(f)
a = np.asarray(Image.open(base).convert('RGB')).astype(np.float64); H, W = a.shape[:2]
ramp = lambda n, lo, hi: np.minimum(1 if lo else np.clip((np.arange(n) + .5) / f, 0, 1), 1 if hi else np.clip((n - np.arange(n) - .5) / f, 0, 1)) * np.ones(n)
for p in ps:
    fn, x, y = p.rsplit(':', 2); x, y = int(x), int(y); b = np.asarray(Image.open(fn).convert('RGB')).astype(np.float64); h, w = b.shape[:2]
    assert x >= 0 and y >= 0 and x + w <= W and y + h <= H
    m = ramp(h, y == 0, y + h == H)[:, None] * ramp(w, x == 0, x + w == W)[None]; m = (m * m * (3 - 2 * m))[..., None]
    old = a[y:y + h, x:x + w]; e = (m[..., 0] < .5) & (m[..., 0] > 0)
    print(fn, 'mean level in the feather zone, base vs patch (0-255):', old[e].mean().round(2), b[e].mean().round(2))
    a[y:y + h, x:x + w] = old * (1 - m) + b * m
Image.fromarray(np.clip(np.rint(a), 0, 255).astype(np.uint8)).save(out); print('WROTE', out, (W, H))
