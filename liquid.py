# Real liquid-glass lens: grabs what is behind the circle (our window is excluded from capture),
# bends it like a thick glass drop (magnified centre, compressed refracting rim, chromatic edge),
# then adds tint, rim light and specular. Returns an RGBA tile.
import math, numpy as np
from PIL import Image, ImageGrab, ImageFilter, ImageEnhance, ImageDraw, ImageFont
_maps = {}
def _lens_map(D, strength=0.0, rim=0.20):
    key = (D, strength, rim)
    if key in _maps: return _maps[key]
    if len(_maps) > 48: _maps.clear()  # 20/12 perf: hover easing walks d through many sizes; keep memory bounded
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

import functools
@functools.lru_cache(maxsize=64)  # 20/12 perf: loading a TrueType file on every draw was a few ms each time
def _font(px, bold=True):
    px = int(px)
    for f in (('seguisb.ttf' if bold else 'segoeui.ttf'), 'arial.ttf', ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')):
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

# ---------------------------------------------------------------------------------------------
# 11/12 v2: layered rings. One glass drop per service, several concentric arcs inside it:
# layer 0 = main limit (thick, outer), next layers thinner (5-hour, per-model, API budget ...),
# innermost thin white = time left of the main window. A small notch on the main track marks
# "where you should be" (time left); arc is fuller than the notch = quota to spare.
# 20/12 perf: PIL's ImageGrab on Windows copies the WHOLE virtual desktop and then crops (~50 ms per drop).
# grab() copies only the asked rectangle with one BitBlt (same SRCCOPY as PIL's default, so our own windows,
# excluded from capture, still never show in the glass). Falls back to PIL if GDI fails.
import ctypes
from ctypes import wintypes as _W
try:
    _u32, _gdi = ctypes.windll.user32, ctypes.windll.gdi32
    _u32.GetDC.restype = _W.HDC; _u32.GetDC.argtypes = [_W.HWND]; _u32.ReleaseDC.argtypes = [_W.HWND, _W.HDC]
    _gdi.CreateCompatibleDC.argtypes = [_W.HDC]; _gdi.CreateCompatibleDC.restype = _W.HDC
    _gdi.CreateDIBSection.argtypes = [_W.HDC, ctypes.c_void_p, _W.UINT, ctypes.c_void_p, _W.HANDLE, _W.DWORD]; _gdi.CreateDIBSection.restype = _W.HBITMAP
    _gdi.SelectObject.argtypes = [_W.HDC, _W.HGDIOBJ]; _gdi.SelectObject.restype = _W.HGDIOBJ
    _gdi.BitBlt.argtypes = [_W.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, _W.HDC, ctypes.c_int, ctypes.c_int, _W.DWORD]
    _gdi.DeleteObject.argtypes = [_W.HGDIOBJ]; _gdi.DeleteDC.argtypes = [_W.HDC]
except Exception: _u32 = None

def grab(bbox):
    """RGB image of the screen rectangle bbox=(x0,y0,x1,y1) in physical pixels."""
    x0, y0, x1, y1 = map(int, bbox); w, h = x1 - x0, y1 - y0
    if _u32 is not None:
        sdc = _u32.GetDC(None); mdc = _gdi.CreateCompatibleDC(sdc)
        try:
            hdr = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)  # BITMAPINFOHEADER, top-down 32bpp
            bits = ctypes.c_void_p(); hb = _gdi.CreateDIBSection(mdc, ctypes.byref(hdr), 0, ctypes.byref(bits), None, 0)
            if hb:
                old = _gdi.SelectObject(mdc, hb)
                ok = _gdi.BitBlt(mdc, 0, 0, w, h, sdc, x0, y0, 0x00CC0020)  # SRCCOPY
                data = ctypes.string_at(bits, w * h * 4) if ok else None
                _gdi.SelectObject(mdc, old); _gdi.DeleteObject(hb)
                if data: return Image.frombuffer('RGBX', (w, h), data, 'raw', 'BGRX', 0, 1).convert('RGB')
        except Exception: pass
        finally: _gdi.DeleteDC(mdc); _u32.ReleaseDC(None, sdc)
    try: return ImageGrab.grab(bbox=bbox, all_screens=True).convert('RGB')
    except Exception: return Image.new('RGB', (w, h), (128, 128, 128))

def _glass(bbox, d, bg=None):
    W = bbox[2] - bbox[0]
    if bg is None: bg = grab(bbox)
    pad = (W - d) // 2
    src = bg.crop((pad, pad, pad + d, pad + d))
    if MODE == 'frost':
        src = src.filter(ImageFilter.GaussianBlur(max(1.5, d / 14)))
        src = ImageEnhance.Color(src).enhance(1.3); src = ImageEnhance.Brightness(src).enhance(1.08)
    a = np.asarray(src, dtype=np.float32); m = _lens_map(d)
    def samp(ch, k):
        y, x = m[k]; y0 = np.floor(y).astype(np.int32); x0 = np.floor(x).astype(np.int32); fy = y - y0; fx = x - x0
        A = a[..., ch]
        return (A[y0, x0] * (1 - fx) * (1 - fy) + A[y0, x0 + 1] * fx * (1 - fy) + A[y0 + 1, x0] * (1 - fx) * fy + A[y0 + 1, x0 + 1] * fx * fy)
    lens = np.dstack([samp(0, 'r'), samp(1, 'g'), samp(2, 'b')])
    vk = (0.06 + 0.10 * m['edge'] ** 2) if MODE == 'frost' else (0.10 * m['edge'] ** 3)
    lens = lens * (1 - vk[..., None]) + 255 * vk[..., None]
    lens = lens * (1 - DIM) + 14 * DIM  # darker glass = numbers stay readable on any wallpaper
    alpha = (np.clip((1 - m['rad']) * d / 1.2, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(np.dstack([np.clip(lens, 0, 255).astype(np.uint8), alpha]), 'RGBA')

DIM = 0.38
# 20/12 Saif: each ring is a gradient of its service colour, lighter where it starts (12 o'clock) and full
# colour where it ends. Angle map cached per size, so a gradient costs one numpy blend per ring.
GRAD_START = 0.42   # how far toward white the start of each arc is
_angs = {}
def _angle_map(D):
    if D not in _angs:
        c = D / 2; yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
        _angs[D] = (np.degrees(np.arctan2(yy + .5 - c, xx + .5 - c)) + 90.0) % 360.0  # 0 at top, clockwise
    return _angs[D]

def _grad_arc(out, c, r, w, frac, col, alpha=240):
    if frac is None or frac <= .003: return
    D = out.size[0]; ext = 360 * min(frac, 1)
    # work only inside the ring's own square, and colour through a 256-step lookup (uint8, no float RGB)
    x0 = max(0, int(c - r - w)); x1 = min(D, int(math.ceil(c + r + w)) + 1); S = x1 - x0; cc = c - x0
    m = Image.new('L', (S, S), 0); md = ImageDraw.Draw(m)
    md.arc((cc - r, cc - r, cc + r, cc + r), start=-90, end=-90 + ext, fill=alpha, width=int(w))
    for ang in (-90, -90 + ext):
        t = math.radians(ang); x = cc + (r - w / 2) * math.cos(t); y = cc + (r - w / 2) * math.sin(t)
        md.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=alpha)
    a = _angle_map(D)[x0:x1, x0:x1]
    if ext >= 359.99: idx = (a * (255.0 / 360.0)).astype(np.uint8)
    else:  # pixels past the sweep are cap pixels: give each the colour of the end it belongs to
        idx = np.where(a <= ext, a * (255.0 / ext), np.where((360.0 - a) < (a - ext), 0.0, 255.0)).astype(np.uint8)
    ramp = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    chans = [Image.fromarray(np.round((v + (255 - v) * GRAD_START) + (v - (v + (255 - v) * GRAD_START)) * ramp).clip(0, 255).astype(np.uint8)[idx], 'L')
             for v in col]
    out.alpha_composite(Image.merge('RGBA', (*chans, m)), (x0, x0))

# 20/12 perf: shadow/glow (under the glass) and depth bands + rim (over the rings) depend only on the size,
# so they are built once per size instead of on every draw (they were most of the ~110 ms per drop).
_under, _over = {}, {}
def _under_layer(D, R, hot, col):
    key = (D, R, hot, col if hot else None)
    if key not in _under:
        c = D / 2; out = Image.new('RGBA', (D, D), (0, 0, 0, 0))
        if hot:
            gl = Image.new('RGBA', (D, D), (0, 0, 0, 0))
            ImageDraw.Draw(gl).ellipse((c - R * 1.08, c - R * 1.08, c + R * 1.08, c + R * 1.08), fill=col + (110,))
            out.alpha_composite(gl.filter(ImageFilter.GaussianBlur(R * .12)))
        sh = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((c - R, c - R + R * .12, c + R, c + R + R * .12), fill=(0, 0, 0, 90))
        out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(R * .12)))
        if len(_under) > 64: _under.clear()  # hover easing walks the same sizes every time -> they stay cached
        _under[key] = out
    return _under[key]

def _over_layer(D, R, SS):
    key = (D, R)
    if key not in _over:
        c = D / 2; out = Image.new('RGBA', (D, D), (0, 0, 0, 0))
        yy, xx = np.mgrid[0:D, 0:D].astype(np.float32); rr = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / R
        band = np.clip(1 - np.abs(rr - .95) / .07, 0, 1) * (rr <= 1)
        dirv = ((c - xx) * .55 + (c - yy)) / (R * 1.6)
        Lm = Image.fromarray((np.clip(dirv, 0, 1) * band * 150).astype(np.uint8)).filter(ImageFilter.GaussianBlur(SS * 1.2))
        Sm = Image.fromarray((np.clip(-dirv, 0, 1) * band * 90).astype(np.uint8)).filter(ImageFilter.GaussianBlur(SS * 1.8))
        out.alpha_composite(Image.merge('RGBA', [Image.new('L', (D, D), 0)] * 3 + [Sm]))
        out.alpha_composite(Image.merge('RGBA', [Image.new('L', (D, D), 255)] * 3 + [Lm]))
        eg = Image.new('L', (D, D), 0); ImageDraw.Draw(eg).ellipse((c - R + SS, c - R + SS, c + R - SS, c + R - SS), outline=55, width=SS)
        out.alpha_composite(Image.merge('RGBA', [Image.new('L', (D, D), 255)] * 3 + [eg.filter(ImageFilter.GaussianBlur(SS * .6))]))
        if len(_over) > 40: _over.clear()
        _over[key] = out
    return _over[key]

def _arc(dr, c, r, w, frac, col, alpha=240, caps=True):
    if frac is None or frac <= .003: return
    ext = 360 * min(frac, 1)
    dr.arc((c - r, c - r, c + r, c + r), start=-90, end=-90 + ext, fill=col + (alpha,), width=int(w))
    if caps:
        for ang in (-90, -90 + ext):
            t = math.radians(ang); x = c + (r - w / 2) * math.cos(t); y = c + (r - w / 2) * math.sin(t)
            dr.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=col + (alpha,))

def rings_tile(bbox, d, layers, tfrac=None, center='', sub='', hot=False, grey=False, badge=False, bg=None):
    """layers = [(frac 0..1|None, (r,g,b)), ...] outer -> inner. Returns RGBA tile of bbox size."""
    W = bbox[2] - bbox[0]; SS = 4; D = W * SS; c = D / 2; R = d * SS / 2
    col0 = tuple(layers[0][1]) if layers else (255, 255, 255)
    out = _under_layer(D, R, hot, col0).copy()
    out.alpha_composite(_glass(bbox, d, bg).resize((d * SS, d * SS), Image.LANCZOS), (int(c - R), int(c - R)))
    dr = ImageDraw.Draw(out)
    n = max(1, len(layers))
    w0 = max(2.2, d * (.105 if n <= 2 else .09)) * SS        # main ring
    wi = max(1.6, d * (.06 if n <= 3 else .05)) * SS         # inner layers
    r = R - w0 * .95
    for i, (frac, col) in enumerate(layers or [(None, (200, 200, 200))]):
        w = w0 if i == 0 else wi
        if grey: col = tuple(int(v * .35 + 150 * .65) for v in col)
        if i: r -= (w0 if i == 1 else wi) / 2 + w / 2 + SS * 1.2
        dr.ellipse((c - r, c - r, c + r, c + r), outline=(255, 255, 255, 38), width=int(w))  # track
        _grad_arc(out, c, r, w, frac, col)
        if i == 0 and tfrac is not None:  # pace notch on the main track
            t = math.radians(-90 + 360 * tfrac); nl = w * .9
            x1, y1 = c + (r + nl * .55) * math.cos(t), c + (r + nl * .55) * math.sin(t)
            x2, y2 = c + (r - w - nl * .35) * math.cos(t), c + (r - w - nl * .35) * math.sin(t)
            dr.line((x1, y1, x2, y2), fill=(255, 255, 255, 235), width=max(2, int(SS * 1.3)))
    if tfrac is not None:  # innermost hairline = time left in the main window
        w2 = max(1.1, d * .028) * SS; r -= wi / 2 + w2 / 2 + SS * 1.6
        if r > R * .25:
            dr.ellipse((c - r, c - r, c + r, c + r), outline=(255, 255, 255, 30), width=int(w2))
            _arc(dr, c, r, w2, tfrac, (255, 255, 255), 200)
    out.alpha_composite(_over_layer(D, R, SS))  # depth light/shade + rim, cached per size
    if center:
        td = ImageDraw.Draw(out)
        f1 = _font(d * (.25 if len(center) <= 3 else .2) * SS); f2 = _font(d * .105 * SS, False)
        y = c - (R * .07 if sub else 0)
        td.text((c, y + SS * 1.5), center, font=f1, fill=(0, 0, 0, 170), anchor='mm')
        td.text((c, y), center, font=f1, fill=(255, 255, 255, 255), anchor='mm')
        if sub and d >= 50:
            td.text((c, c + R * .27), sub, font=f2, fill=(235, 235, 235, 220), anchor='mm')
    if badge:  # this service has the most spare quota -> use it more (Saif's balance rule)
        bx, by, br = c + R * .74, c - R * .74, R * .17
        dr = ImageDraw.Draw(out); dr.ellipse((bx - br, by - br, bx + br, by + br), fill=(70, 220, 120, 255), outline=(255, 255, 255, 230), width=SS)
        dr.polygon([(bx, by - br * .55), (bx - br * .5, by + br * .35), (bx + br * .5, by + br * .35)], fill=(255, 255, 255, 255))
    return out.resize((W, W), Image.LANCZOS)
