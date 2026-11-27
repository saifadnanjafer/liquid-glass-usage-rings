# Liquid-glass usage rings, top-centre of the screen.
# Per-pixel alpha (UpdateLayeredWindow) => crisp, no box, fully click-through. Hover = grow + details.
# Orange = Claude Max (weekly left), green = Codex Pro (weekly left). Official usage, read locally.
import ctypes, threading, datetime as dt, tkinter as tk
from ctypes import wintypes
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import usage_gadget as g, claude_usage, codex_usage, liquid

try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try: ctypes.windll.user32.SetProcessDPIAware()
    except Exception: pass
u32, gdi = ctypes.windll.user32, ctypes.windll.gdi32
SCALE = max(1.0, u32.GetDpiForSystem() / 96.0) if hasattr(u32, 'GetDpiForSystem') else 1.0
COL = ((255, 170, 110), (100, 230, 195))
SS = 4  # supersampling

def font(px, bold=True):
    for f in (('seguisb.ttf' if bold else 'segoeui.ttf'), 'arial.ttf'):
        try: return ImageFont.truetype(f, int(px))
        except Exception: pass
    return ImageFont.load_default()

def glass_ring(d, frac, color, big, top, sub):
    """Render one liquid-glass ring of diameter d (px). Returns RGBA image (d+pad)."""
    pad = int(d * 0.18); D = (d + pad * 2) * SS; c = D / 2; R = d * SS / 2
    im = Image.new('RGBA', (D, D), (0, 0, 0, 0))
    # soft shadow
    sh = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((c - R, c - R + R * .12, c + R, c + R + R * .12), fill=(0, 0, 0, 70))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(R * .14)))
    # glass body: clear tint + vertical light gradient
    body = Image.new('RGBA', (D, D), (0, 0, 0, 0)); bd = ImageDraw.Draw(body)
    steps = 40
    for i in range(steps):
        t = i / steps; rr = R * (1 - t * .02)
        a = int(34 + 40 * (1 - t))
        bd.ellipse((c - rr, c - rr, c + rr, c + rr), fill=(255, 255, 255, 0))
    grad = Image.new('L', (1, D)); [grad.putpixel((0, y), int(90 - 70 * y / D)) for y in range(D)]
    grad = grad.resize((D, D)); mask = Image.new('L', (D, D), 0); ImageDraw.Draw(mask).ellipse((c - R, c - R, c + R, c + R), fill=255)
    tint = Image.new('RGBA', (D, D), (255, 255, 255, 0)); tint.putalpha(Image.composite(grad, Image.new('L', (D, D), 0), mask))
    dark = Image.new('RGBA', (D, D), (20, 20, 24, 0)); dark.putalpha(mask.point(lambda v: v * 55 // 255))
    im.alpha_composite(dark); im.alpha_composite(tint)
    # progress track + arc (rounded caps)
    w = max(2, d * .11) * SS; r2 = R - w * .9
    dr = ImageDraw.Draw(im)
    dr.ellipse((c - r2, c - r2, c + r2, c + r2), outline=(255, 255, 255, 45), width=int(w))
    if frac and frac > .003:
        ext = 360 * min(frac, 1)
        dr.arc((c - r2, c - r2, c + r2, c + r2), start=-90, end=-90 + ext, fill=color + (235,), width=int(w))
        import math
        for ang in (-90, -90 + ext):
            a = math.radians(ang); x = c + (r2 - w / 2) * math.cos(a); y = c + (r2 - w / 2) * math.sin(a)
            dr.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=color + (235,))
    # rim light (refraction edge): bright top-left, faint bottom-right
    rim = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(rim).ellipse((c - R, c - R, c + R, c + R), outline=(255, 255, 255, 190), width=max(1, int(SS * 1.2)))
    rg = Image.new('L', (D, D)); rgd = ImageDraw.Draw(rg)
    for y in range(0, D, 2): rgd.line((0, y, D, y), fill=int(255 - 200 * y / D))
    rim.putalpha(Image.composite(rim.getchannel('A'), Image.new('L', (D, D), 0), rg).point(lambda v: v))
    im.alpha_composite(rim)
    # specular highlight
    hl = Image.new('RGBA', (D, D), (0, 0, 0, 0)); ImageDraw.Draw(hl).ellipse((c - R * .62, c - R * .9, c + R * .38, c - R * .35), fill=(255, 255, 255, 70))
    im.alpha_composite(hl.filter(ImageFilter.GaussianBlur(R * .08)))
    if big:
        td = ImageDraw.Draw(im)
        f1, f2 = font(d * .20 * SS), font(d * .12 * SS, False)
        for txt, f, y, col in ((top, f1, c - R * .16, (255, 255, 255, 255)), (sub, f2, c + R * .28, (235, 235, 235, 230))):
            td.text((c, y + SS), txt, font=f, fill=(0, 0, 0, 120), anchor='mm')
            td.text((c, y), txt, font=f, fill=col, anchor='mm')
    return im.resize((D // SS, D // SS), Image.LANCZOS)

class BLEND(ctypes.Structure):
    _fields_ = [('op', ctypes.c_byte), ('flags', ctypes.c_byte), ('alpha', ctypes.c_byte), ('fmt', ctypes.c_byte)]
class BMIH(ctypes.Structure):
    _fields_ = [('biSize', wintypes.DWORD), ('biWidth', ctypes.c_long), ('biHeight', ctypes.c_long), ('biPlanes', wintypes.WORD),
                ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD), ('biSizeImage', wintypes.DWORD),
                ('biXPelsPerMeter', ctypes.c_long), ('biYPelsPerMeter', ctypes.c_long), ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD)]

def push(hwnd, img, x, y):
    img = img.convert('RGBA'); w, h = img.size
    r, g_, b, a = img.split()
    pm = Image.merge('RGBA', [Image.composite(ch, Image.new('L', img.size, 0), a).point(lambda v: v) for ch in (b, g_, r)] + [a])
    # premultiply
    import numpy as np
    arr = np.asarray(img, dtype=np.uint16); al = arr[..., 3:4]
    rgb = (arr[..., :3] * al // 255).astype(np.uint8)
    bgra = np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], arr[..., 3].astype(np.uint8)])
    data = bgra[::-1].tobytes()  # bottom-up DIB
    hdc_s = u32.GetDC(0); hdc = gdi.CreateCompatibleDC(hdc_s)
    bmi = BMIH(ctypes.sizeof(BMIH), w, h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    hbmp = gdi.CreateDIBSection(hdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    ctypes.memmove(bits, data, len(data))
    old = gdi.SelectObject(hdc, hbmp)
    pt_src = wintypes.POINT(0, 0); size = wintypes.SIZE(w, h); pt_dst = wintypes.POINT(int(x), int(y))
    bl = BLEND(0, 0, 255, 1)
    u32.UpdateLayeredWindow(hwnd, hdc_s, ctypes.byref(pt_dst), ctypes.byref(size), hdc, ctypes.byref(pt_src), 0, ctypes.byref(bl), 2)
    gdi.SelectObject(hdc, old); gdi.DeleteObject(hbmp); gdi.DeleteDC(hdc); u32.ReleaseDC(0, hdc_s)

def short(td):
    if td is None: return '—'
    sec = int(td.total_seconds())
    if sec <= 0: return 'now'
    d, sec = divmod(sec, 86400); h, sec = divmod(sec, 3600); m = sec // 60
    return f'{d}d {h}h' if d else (f'{h}h {m:02d}m' if h else f'{m}m')

class Rings:
    SMALL, BIG = 22, 84
    def __init__(s):
        s.root = tk.Tk(); s.root.withdraw()
        liquid.MODE = g.cfg().get('mode', 'clear')
        ex = 0x80000 | 0x20 | 0x8 | 0x80 | 0x08000000  # layered|transparent|topmost|toolwindow|noactivate
        s.hwnd = u32.CreateWindowExW(ex, 'Static', 'usage-rings', 0x80000000, 0, 0, 10, 10, None, None, None, None)
        u32.ShowWindow(s.hwnd, 4)
        try: u32.SetWindowDisplayAffinity(s.hwnd, 0x11)
        except Exception: pass
        s.big = None; s.data = None; s.rect = (0, 0, 0, 0)
        s.render(False); s.tick(); s.poll()
    def build(s, big):
        s.big = big; d = int((s.BIG if big else s.SMALL) * SCALE)
        vals = [(None, None), (None, None)]
        if s.data:
            c, x = s.data
            if c and c.get('seven_day'):
                pct, rs = c['seven_day']; vals[0] = (pct, rs - dt.datetime.now(dt.timezone.utc) if rs else None)
            if x:
                left = x['left']; stale = False
                while left is not None and left.total_seconds() <= 0: left += dt.timedelta(days=7); stale = True
                vals[1] = (0 if stale else (x['pct'] or 0), left)
        sw = u32.GetSystemMetrics(0)
        Wt = int(d * 1.36); gap = int((4 if not big else 6) * SCALE)
        W = Wt * 2 + gap; H = Wt; x = (sw - W) // 2; y = -int(Wt * .16)
        tiles = []
        for i, (p, l) in enumerate(vals):
            bx = x + i * (Wt + gap)
            tf = None if l is None else max(0.0, min(1.0, l.total_seconds() / (7 * 86400)))
            tiles.append(liquid.tile((bx, y, bx + Wt, y + Wt), d, None if p is None else 1 - p / 100, COL[i], big, short(l), '—' if p is None else f'{100 - p:.0f}% left', tfrac=tf))
        canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0)); canvas.alpha_composite(tiles[0], (0, 0)); canvas.alpha_composite(tiles[1], (Wt + gap, 0))
        return canvas, x, y
    def render(s, big, animate=False):
        prev = getattr(s, 'last', None)
        canvas, x, y = s.build(big)
        if animate and prev is not None:
            s.animate(prev, canvas, x, y)
        else:
            push(s.hwnd, canvas, x, y)
        s.last = (canvas, x, y); W, H = canvas.size; s.rect = (x, max(y, 0), x + W, y + H)
    def animate(s, prev, canvas, x, y):
        # smooth enlarge/shrink: scale the target image from the previous size (ease-out), top-centre anchored
        pc, px, py = prev; sw = u32.GetSystemMetrics(0)
        W0, H0 = pc.size; W1, H1 = canvas.size; frames = 9
        import time as _t
        for k in range(1, frames + 1):
            e = 1 - (1 - k / frames) ** 3
            w = max(2, int(W0 + (W1 - W0) * e)); h = max(2, int(H0 + (H1 - H0) * e))
            fr = canvas.resize((w, h), Image.BILINEAR)
            yy = int(py + (y - py) * e)
            push(s.hwnd, fr, (sw - w) // 2, yy); s.root.update_idletasks(); _t.sleep(0.014)
        push(s.hwnd, canvas, x, y)
    def poll(s):
        pt = wintypes.POINT(); u32.GetCursorPos(ctypes.byref(pt))
        x0, y0, x1, y1 = s.rect; inside = x0 - 8 <= pt.x <= x1 + 8 and pt.y <= y1 + 8
        s._n = getattr(s, '_n', 0) + 1
        if inside != s.big: s.render(inside, animate=True)
        elif s._n % 10 == 0: s.render(inside)
        s.root.after(100, s.poll)
    def work(s):
        try: c = claude_usage.fetch()
        except Exception: c = None
        try:
            w = codex_usage.summary()['primary_window']
            x = dict(pct=w['pct'], left=w['resets'] - dt.datetime.now(dt.timezone.utc))
        except Exception:
            try: x = g.codex_stats()
            except Exception: x = None
        s.data = (c, x); s.root.after(0, lambda: s.render(s.big))
    def tick(s):
        threading.Thread(target=s.work, daemon=True).start(); s.root.after(300000, s.tick)

if __name__ == '__main__':
    Rings().root.mainloop()
