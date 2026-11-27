"""Regenerate demo.png on a neutral background (no screen capture)."""
import numpy as np
from PIL import Image
import liquid

H, W = 260, 460
yy, xx = np.mgrid[0:H, 0:W]
bg = np.dstack([(40 + 120 * xx / W), (60 + 80 * yy / H), (140 + 90 * (1 - xx / W))]).astype(np.uint8)
stripes = ((xx // 18) % 2 == 0)
bg[stripes] = (bg[stripes] * 0.8).astype(np.uint8)
src = Image.fromarray(bg).convert('RGBA')
liquid.ImageGrab.grab = lambda bbox=None, all_screens=True: src.crop(bbox)
out = src.copy()
for i, (f, tf, col, a, b) in enumerate(((0.7, 1.5 / 7, (255, 170, 110), '1d 12h', '70% left'),
                                         (0.98, 4.8 / 7, (100, 230, 195), '4d 20h', '98% left'))):
    box = (20 + i * 220, 15, 250 + i * 220, 245)
    out.alpha_composite(liquid.tile(box, 168, f, col, True, a, b, tfrac=tf), box[:2])
out.convert('RGB').save('demo.png')
print('demo.png written')
