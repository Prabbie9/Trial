"""Compare a render with the reference image at 480x270. args: render.png reference.jpg"""
import sys
import numpy as np
from PIL import Image
f = lambda p: np.asarray(Image.open(p).convert('RGB').resize((480, 270), Image.BOX)).astype(float)
a, b = f(sys.argv[1]), f(sys.argv[2]); d = np.abs(a - b).mean(2)
print(f'COMPARE mean difference {d.mean():.2f} of 255, worst 0.1% of pixels {np.quantile(d, .999):.1f}, brightness {a.mean():.1f} vs {b.mean():.1f}')
