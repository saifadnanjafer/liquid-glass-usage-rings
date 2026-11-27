# Real liquid-glass lens: grabs what is behind the circle (our window is excluded from capture),
# bends it like a thick glass drop (magnified centre, compressed refracting rim, chromatic edge),
# then adds tint, rim light and specular. Returns an RGBA tile.
import math, numpy as np
from PIL import Image, ImageGrab, ImageFilter, ImageEnhance, ImageDraw, ImageFont
_maps = {}
def _lens_map(D, strength=0.0, rim=0.20):
    key = (D, strength, rim)
    if key in _maps: return _maps[key]
    c = (D - 1) / 2; yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
    dx, dy = xx - c, yy - c; r = np.sqrt(dx * dx + dy * dy) / (D / 2)
    rr = np.clip(r, 0, 1)
    # centre magnifies (sample nearer the middle), rim bends light strongly outward like a meniscus
    edge = np.clip((rr - (1 - rim)) / rim, 0, 1)
    # bezel refraction: pull samples inward near the edge (convex lip), centre untouched
    f = 1 - 0.62 * edge ** 2.2
    out = {}
    for ch, k in (('r', 1.018), ('g', 1.0), ('b', 0.982)):  # chromatic aberration at the edge
        ff = f * (1 + (k - 1) * edge)
        out[ch] = (np.clip(c + dy * ff, 0, D - 1.001), np.clip(c + dx * ff, 0, D - 1.001))
    out['mask'] = (r <= 1).astype(np.float32); out['rad'] = r; out['edge'] = edge
    _maps[key] = out; return out

def _font(px, bold=True):
    for f in (('seguisb.ttf' if bold else 'segoeui.ttf'), 'arial.ttf'):
        try: return ImageFont.truetype(f, int(px))
        except Exception: pass
    return ImageFont.load_default()

MODE = 'clear'
def tile(bbox, d, frac, color, big=False, top='', sub='', tfrac=None):
    """bbox = screen box (x0,y0,x1,y1) of the tile area; d = circle diameter px."""
    W = bbox[2] - bbox[0]
    try: bg = ImageGrab.grab(bbox=bbox, all_screens=True).convert('RGB')
    except Exception: bg = Image.new('RGB', (W, W), (128, 128, 128))
    pad = (W - d) // 2
    src = bg.crop((pad, pad, pad + d, pad + d))
    if MODE == 'frost':
        src = src.filter(ImageFilter.GaussianBlur(max(1.5, d / 14)))
        src = ImageEnhance.Color(src).enhance(1.3); src = ImageEnhance.Brightness(src).enhance(1.08)
    a = np.asarray(src, dtype=np.float32); m = _lens_map(d)
    def samp(ch, k):
        y, x = m[k]; y0 = np.floor(y).astype(np.int32); x0 = np.floor(x).astype(np.int32); fy = (y - y0)[..., None][..., 0]; fx = (x - x0)
        A = a[..., ch]
        return (A[y0, x0] * (1 - fx) * (1 - fy) + A[y0, x0 + 1] * fx * (1 - fy) + A[y0 + 1, x0] * (1 - fx) * fy + A[y0 + 1, x0 + 1] * fx * fy)
    lens = np.dstack([samp(0, 'r'), samp(1, 'g'), samp(2, 'b')])
    # glass tint: cool white veil, stronger at the rim
    vk = (0.06 + 0.10 * m['edge'] ** 2) if MODE == 'frost' else (0.10 * m['edge'] ** 3)
    lens = lens * (1 - vk[..., None]) + 255 * vk[..., None]
    alpha = (m['mask'] * 255).astype(np.uint8)
    # antialias the circle edge
    rr = m['rad']; alpha = (np.clip((1 - rr) * d / 1.2, 0, 1) * 255).astype(np.uint8)
    glass = Image.fromarray(np.dstack([np.clip(lens, 0, 255).astype(np.uint8), alpha]), 'RGBA')
    SS = 4; D = W * SS; c = D / 2; R = d * SS / 2
    out = Image.new('RGBA', (D, D), (0, 0, 0, 0))
    sh = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((c - R, c - R + R * .14, c + R, c + R + R * .14), fill=(0, 0, 0, 80))
    if MODE == 'frost': out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(R * .16)))
    out.alpha_composite(glass.resize((d * SS, d * SS), Image.LANCZOS), (int(c - R), int(c - R)))
    dr = ImageDraw.Draw(out)
    # progress ring inside the glass
    w = max(2, d * .10) * SS; r2 = R - w * 1.05
    dr.ellipse((c - r2, c - r2, c + r2, c + r2), outline=(255, 255, 255, 60), width=int(w))
    if frac and frac > .003:
        ext = 360 * min(frac, 1)
        dr.arc((c - r2, c - r2, c + r2, c + r2), start=-90, end=-90 + ext, fill=color + (240,), width=int(w))
        for ang in (-90, -90 + ext):
            t = math.radians(ang); x = c + (r2 - w / 2) * math.cos(t); y = c + (r2 - w / 2) * math.sin(t)
            dr.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=color + (240,))
    # thin inner ring = time left until the weekly reset (white)
    if tfrac is not None:
        w2 = max(1.2, d * .035) * SS; r3 = r2 - w * .5 - w2 * 1.6
        dr.ellipse((c - r3, c - r3, c + r3, c + r3), outline=(255, 255, 255, 40), width=int(w2))
        if tfrac > .003:
            ext2 = 360 * min(tfrac, 1)
            dr.arc((c - r3, c - r3, c + r3, c + r3), start=-90, end=-90 + ext2, fill=(255, 255, 255, 215), width=int(w2))
            for ang in (-90, -90 + ext2):
                q = math.radians(ang); x = c + (r3 - w2 / 2) * math.cos(q); y = c + (r3 - w2 / 2) * math.sin(q)
                dr.ellipse((x - w2 / 2, y - w2 / 2, x + w2 / 2, y + w2 / 2), fill=(255, 255, 255, 215))
    # depth: soft inner light band (top-left) + soft inner shade (bottom-right), no hard outline
    yy, xx = np.mgrid[0:D, 0:D].astype(np.float32); rr = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / R
    band = np.clip(1 - np.abs(rr - .95) / .07, 0, 1) * (rr <= 1)
    dirv = ((c - xx) * .55 + (c - yy)) / (R * 1.6)  # +1 top-left .. -1 bottom-right
    light = np.clip(dirv, 0, 1) * band * 150
    shade = np.clip(-dirv, 0, 1) * band * 90
    Lm = Image.fromarray(light.astype(np.uint8)).filter(ImageFilter.GaussianBlur(SS * 1.2))
    Sm = Image.fromarray(shade.astype(np.uint8)).filter(ImageFilter.GaussianBlur(SS * 1.8))
    out.alpha_composite(Image.merge('RGBA', [Image.new('L', (D, D), 0)] * 3 + [Sm]))
    out.alpha_composite(Image.merge('RGBA', [Image.new('L', (D, D), 255)] * 3 + [Lm]))
    # whisper-thin edge so the drop reads as an object, very faint
    eg = Image.new('L', (D, D), 0); ImageDraw.Draw(eg).ellipse((c - R + SS, c - R + SS, c + R - SS, c + R - SS), outline=40, width=SS)
    out.alpha_composite(Image.merge('RGBA', [Image.new('L', (D, D), 255)] * 3 + [eg.filter(ImageFilter.GaussianBlur(SS * .6))]))
    # contact shadow under the drop for depth
    cs = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(cs).ellipse((c - R * .8, c + R * .82, c + R * .8, c + R * 1.02), fill=(0, 0, 0, 70))
    out.alpha_composite(cs.filter(ImageFilter.GaussianBlur(R * .08)))
    if big and MODE == 'clear':
        hz = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(hz).ellipse((c - R * .55, c - R * .42, c + R * .55, c + R * .48), fill=(0, 0, 0, 70))
        out.alpha_composite(hz.filter(ImageFilter.GaussianBlur(R * .22)))
    if big:
        td = ImageDraw.Draw(out); f1, f2 = _font(d * .155 * SS), _font(d * .095 * SS, False)
        for txt, f, y, col in ((top, f1, c - R * .10, (255, 255, 255, 255)), (sub, f2, c + R * .26, (245, 245, 245, 235))):
            td.text((c, y + SS * 1.5), txt, font=f, fill=(0, 0, 0, 140), anchor='mm'); td.text((c, y), txt, font=f, fill=col, anchor='mm')
    return out.resize((W, W), Image.LANCZOS)
