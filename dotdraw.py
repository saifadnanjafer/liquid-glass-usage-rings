# Drawing for the "Dot" style, rebuilt 20/12 to match the reel Saif sent (DhADb9LOhX3; spec and frames in
# BRAIN/ai-tools/liquid-glass-usage-rings/REEL_DOT_REFERENCE_20261220). Flat black and white, no glass, no blur:
# a black tab glued to the screen edge (white dot inside) that grows into a column of coloured rings, a black
# flyout beside the hovered ring, a round gear tab, and a black settings card. No Win32 here: dot.py animates.
import math, datetime as dt, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import providers as P
from card import fmt_td, fmt_age, fit

BLACK, WHITE, GREY = (4, 6, 6), (255, 255, 255), (142, 142, 147)
TRACK, SEG_BG, CHIP, LINE, CLOSE_BG, MINT = (44, 44, 48), (20, 20, 22), (44, 44, 48), (28, 28, 30), (28, 28, 30), (76, 255, 208)
# Ring colours: the reel's flat tones, mapped onto Saif's service colours (Claude orange, Codex purple,
# Antigravity blue, Higgsfield neon green). Codex purple and the mint are the reel's own samples.
RING = {'claude': (255, 122, 89), 'codex': (180, 132, 255), 'antigravity': (90, 169, 255), 'higgsfield': (76, 255, 208)}
# Sizes at 100 % (times u = Windows scaling x the Size setting). Numbers from the reel spec.
TAB_W, TAB_H, FIL = 14, 28, 6
COL_W, ROW_H, COL_PAD = 64, 64, 8
RING_D, STROKE = 40, 3.5
GEAR_W, GEAR_H, GEAR_GAP = 44, 36, 12
FLY_W, FLY_H, FLY_R, FLY_FIL = 210, 78, 20, 8
CARD_W, CARD_R, CARD_GAP = 360, 24, 10
DOT_D = 5
ICON_GEAR, ICON_PIN, ICON_PINNED, ICON_X = '\uE713', '\uE718', '\uE840', '\uE8BB'

# ---------------- fonts ----------------
@functools.lru_cache(maxsize=96)
def font(px, kind='reg'):
    """Segoe UI Variable (closest to the reel's SF Pro), falling back to plain Segoe UI."""
    px = max(6, int(round(px)))
    if kind == 'icon':
        for f in ('SegoeIcons.ttf', 'segmdl2.ttf'):
            try: return ImageFont.truetype(f, px)
            except Exception: pass
        return ImageFont.load_default()
    inst = {'reg': b'Regular Display', 'text': b'Regular', 'semi': b'Semibold Text', 'big': b'Semilight Display'}[kind]
    try:
        f = ImageFont.truetype('SegUIVar.ttf', px); f.set_variation_by_name(inst); return f
    except Exception: pass
    for name in (('seguisb.ttf',) if kind == 'semi' else ('segoeui.ttf',)) + ('arial.ttf',):
        try: return ImageFont.truetype(name, px)
        except Exception: pass
    return ImageFont.load_default()

# ---------------- shapes (anti-aliased coverage from signed distances) ----------------
def _sd_box(X, Y, cx, cy, hw, hh, r):
    qx = np.abs(X - cx) - (hw - r); qy = np.abs(Y - cy) - (hh - r)
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

def _cov(d): return np.clip(.5 - d, 0, 1).astype(np.float32)

def tab_cov(U, Y, w, top, h, fil):
    """A tab glued to the screen edge (u = 0 is the edge, u grows into the screen): round inner end and concave
    fillets where it meets the edge, so it reads as part of the bezel."""
    if w < .5 or h < .5: return np.zeros(U.shape, np.float32)
    r = min(w / 2, h / 2)
    a = _cov(_sd_box(U, Y, (w - r) / 2, top + h / 2, (w + r) / 2, h / 2, r))
    f = min(fil, w - r)
    if f > .5:
        for yc, ylo, yhi in ((top - f, top - f, top), (top + h + f, top + h, top + h + f)):
            m = (U <= f) & (Y >= ylo) & (Y <= yhi)
            a = np.maximum(a, np.where(m, np.clip(np.hypot(U - f, Y - yc) - f + .5, 0, 1), 0).astype(np.float32))
    return a

def fly_cov(U, Y, col_w, col_top, col_h, reach, fy, fh, R, ff):
    """The flyout: one black shape with the column, reaching `reach` px past it, concave fillets where it joins."""
    if reach < .5: return np.zeros(U.shape, np.float32)
    R = min(R, reach / 2 + 1, fh / 2); u0, u1 = -R, col_w + reach
    a = _cov(_sd_box(U, Y, (u0 + u1) / 2, fy + fh / 2, (u1 - u0) / 2, fh / 2, R))
    rc = col_w / 2; ff = min(ff, reach / 2)
    for yc, ylo, yhi, ok in ((fy - ff, fy - ff, fy, fy - ff >= col_top + rc), (fy + fh + ff, fy + fh, fy + fh + ff, fy + fh + ff <= col_top + col_h - rc)):
        if ok and ff > .5:
            m = (U >= col_w) & (U <= col_w + ff) & (Y >= ylo) & (Y <= yhi)
            a = np.maximum(a, np.where(m, np.clip(np.hypot(U - (col_w + ff), Y - yc) - ff + .5, 0, 1), 0).astype(np.float32))
    return a

# ---------------- small pieces ----------------
_dot_cache = {}
def dot_img(u, col):
    key = (round(u, 3), col)
    if key not in _dot_cache:
        SS = 6; d = max(3, int(math.ceil(DOT_D * u)) + 2); im = Image.new('RGBA', (d * SS, d * SS), (0, 0, 0, 0))
        r = DOT_D * u * SS / 2; c = d * SS / 2
        ImageDraw.Draw(im).ellipse((c - r, c - r, c + r, c + r), fill=tuple(col) + (255,))
        if len(_dot_cache) > 16: _dot_cache.clear()
        _dot_cache[key] = im.resize((d, d), Image.LANCZOS)
    return _dot_cache[key]

def _logo(dr, k, cx, cy, L, SS):
    """White monochrome marks inside the rings (simple shapes in the reel's spirit, not the official logos)."""
    w = max(2, int(round(L * .16)))
    if k == 'claude':  # sunburst
        for i in range(12):
            a = math.pi * i / 6; r0 = L * (.18 if i % 2 else .1); r1 = L * (.95 if i % 2 == 0 else .75)
            dr.line((cx + r0 * math.cos(a), cy + r0 * math.sin(a), cx + r1 * math.cos(a), cy + r1 * math.sin(a)), fill=WHITE + (255,), width=w)
    elif k == 'codex':  # terminal prompt  >_
        dr.line((cx - L * .75, cy - L * .55, cx - L * .1, cy, cx - L * .75, cy + L * .55), fill=WHITE + (255,), width=w, joint='curve')
        dr.line((cx + L * .05, cy + L * .62, cx + L * .8, cy + L * .62), fill=WHITE + (255,), width=w)
    elif k == 'antigravity':  # rising arch
        dr.line((cx - L * .85, cy + L * .7, cx, cy - L * .8, cx + L * .85, cy + L * .7), fill=WHITE + (255,), width=w, joint='curve')
        dr.line((cx - L * .42, cy + L * .2, cx + L * .42, cy + L * .2), fill=WHITE + (255,), width=w)
    else:  # higgsfield: H
        for x in (cx - L * .55, cx + L * .55): dr.line((x, cy - L * .75, x, cy + L * .75), fill=WHITE + (255,), width=w)
        dr.line((cx - L * .55, cy, cx + L * .55, cy), fill=WHITE + (255,), width=w)

def shown_value(p, mode):
    """-> (ring fraction 0..1 or None, label under the ring) for the main limit. mode = left / used / off."""
    Ls = (p or {}).get('layers') or []
    L = Ls[0] if Ls else None
    if not L or L.get('left') is None: return None, ('' if mode == 'off' else '—')
    frac = L['left'] if mode != 'used' else 1 - L['left']
    return frac, ('' if mode == 'off' else f'{frac * 100:.0f}%')

_cell_cache = {}
def ring_cell(k, p, mode, tfrac, u):
    """One column row: ring (track + progress from 12 o'clock, clockwise, round caps), logo, % under it."""
    frac, label = shown_value(p, mode); grey = (p is None) or bool(p.get('stale'))
    key = (k, None if frac is None else round(frac, 3), label, None if tfrac is None else round(tfrac, 3), grey, round(u, 3))
    if key in _cell_cache: return _cell_cache[key]
    Wc, Hc = int(round(COL_W * u)), int(round(ROW_H * u)); cell = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0))
    SS = 4; box = int(math.ceil(RING_D * u)) + 2; S = box * SS
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    c = S / 2; R = RING_D * u * SS / 2; sw = STROKE * u * SS; bb = (c - R, c - R, c + R, c + R); wi = max(1, int(round(sw)))
    dr.ellipse(bb, outline=TRACK + (255,), width=wi)
    col = RING[k] if not grey else (118, 118, 124)
    if frac is not None and frac > .004:
        ang = 360 * min(frac, 1.0)
        if ang >= 359.5: dr.ellipse(bb, outline=col + (255,), width=wi)
        else:
            dr.arc(bb, -90, -90 + ang, fill=col + (255,), width=wi); rm = R - sw / 2
            for a in (-90, -90 + ang):
                x, y = c + rm * math.cos(math.radians(a)), c + rm * math.sin(math.radians(a))
                dr.ellipse((x - sw / 2, y - sw / 2, x + sw / 2, y + sw / 2), fill=col + (255,))
    if tfrac is not None:  # pace mark: where the ring "should" be for the time left in this window
        a = math.radians(-90 + 360 * (tfrac if mode != 'used' else 1 - tfrac)); rm = R - sw / 2; rr = sw * .3
        x, y = c + rm * math.cos(a), c + rm * math.sin(a); dr.ellipse((x - rr, y - rr, x + rr, y + rr), fill=(255, 255, 255, 235))
    _logo(dr, k, c, c, 9 * u * SS * .95, SS)
    ring = im.resize((box, box), Image.LANCZOS)
    cell.alpha_composite(ring, (int(round((Wc - box) / 2)), int(round(4 * u + (RING_D * u - box) / 2))))
    if label:
        ImageDraw.Draw(cell).text((Wc / 2, (4 + RING_D + 10) * u), label, font=font(11.5 * u, 'semi'),
                                  fill=(WHITE if not grey else GREY) + (255,), anchor='mm')
    if len(_cell_cache) > 48: _cell_cache.clear()
    _cell_cache[key] = cell
    return cell

def gear_icon(u):
    im = Image.new('RGBA', (int(22 * u), int(22 * u)), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((im.width / 2, im.height / 2), ICON_GEAR, font=font(16 * u, 'icon'), fill=WHITE + (255,), anchor='mm')
    return im

# ---------------- numbers ----------------
def money(v, unit):
    if v is None: return '—'
    if unit == '$': return f'${v:,.2f}' if v < 100 else f'${v:,.0f}'
    return f'{v:,.0f}'

def layer_numbers(L):
    """-> (used, spent, left) strings for one limit. Money/credits when the service reports them, else %."""
    if L.get('left') is None: return '—', '—', '—'
    used = f"{(1 - L['left']) * 100:.0f}%"
    if L.get('amt_total'):
        return used, money(L.get('amt_spent'), L.get('unit')), money(L.get('amt_left'), L.get('unit'))
    return used, '—', f"{L['left'] * 100:.0f}%"

def fly_values(p):
    """Flyout numbers for the main limit: (big1, label1, big2, label2)."""
    Ls = (p or {}).get('layers') or []
    if not Ls or Ls[0].get('left') is None: return '—', 'Used', '—', 'Left'
    L = Ls[0]
    if L.get('amt_total'):
        sp, lf = money(L.get('amt_spent'), L.get('unit')), money(L.get('amt_left'), L.get('unit'))
        return (sp, 'Spent', lf, 'Left') if L.get('unit') == '$' else (sp, 'Credits used', lf, 'Credits left')
    return f"{(1 - L['left']) * 100:.0f}%", 'Used', f"{L['left'] * 100:.0f}%", 'Left'

def fly_detail(p, best):
    """Grey third line: the limit, when it resets, and any money/credits the service gives."""
    if not p: return 'loading…'
    Ls = p.get('layers') or []
    if not Ls: return p.get('error') or 'no data yet'
    L = Ls[0]; parts = [L.get('extra') or L['label']]
    if L.get('resets'): parts.append('resets ' + fmt_td(L['resets'] - P.now()))
    for M in Ls[1:]:
        if M.get('unit') == '$' and M.get('extra'): parts.append('API ' + M['extra'])
        elif M.get('left') is not None and k_short(M['label']): parts.append(f"{k_short(M['label'])} {M['left'] * 100:.0f}%")
    for n in p.get('notes') or []:
        if n.startswith('Credits:'): parts.append(n.split(' (')[0].replace('Credits: ', '') + ' credits')
    if p.get('stale'): parts.append('old reading')
    if best: parts.insert(0, '▲ use more')
    return ' · '.join(parts)

def k_short(label):
    """'Seedance 2.5 cashback' -> 'cashback', 'Weekly · Fable' -> 'Fable'; '' for labels not worth a mention."""
    low = label.lower()
    if 'cashback' in low: return 'cashback'
    if ' · ' in label and 'weekly' in low: return label.split(' · ')[-1]
    return ''

def display_name(k, p):
    plan = (p or {}).get('plan')
    if not plan: return P.NAMES[k]
    return plan if (P.NAMES[k].lower() in plan.lower() or k in ('codex', 'antigravity')) else f'{P.NAMES[k]} {plan}'

_fly_cache = {}
def fly_content(k, p, pinned, best, u):
    """Text of the flyout: name + pin, two big numbers with labels, a grey detail line. Transparent background."""
    vals = fly_values(p); det = fly_detail(p, best); name = display_name(k, p)
    key = (k, name, vals, det, pinned, round(u, 3))
    if key in _fly_cache: return _fly_cache[key]
    W, H = int(round(FLY_W * u)), int(round(FLY_H * u)); im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    pad = 16 * u; fn = font(12.5 * u, 'semi')
    dr.text((pad, 15 * u), fit(dr, name, fn, W - 2 * pad - 20 * u), font=fn, fill=WHITE + (255,), anchor='lm')
    dr.text((W - pad, 15 * u), ICON_PINNED if pinned else ICON_PIN, font=font(12 * u, 'icon'), fill=(MINT if pinned else GREY) + (255,), anchor='rm')
    fb, fl = font(19 * u, 'big'), font(10 * u, 'text')
    for i, (big, lab) in enumerate(((vals[0], vals[1]), (vals[2], vals[3]))):
        x = pad + i * 90 * u
        dr.text((x, 38 * u), big, font=fb, fill=WHITE + (255,), anchor='lm')
        dr.text((x, 55 * u), lab, font=fl, fill=GREY + (255,), anchor='lm')
    dr.text((pad, 69 * u), fit(dr, det, fl, W - 2 * pad), font=fl, fill=GREY + (255,), anchor='lm')
    if len(_fly_cache) > 24: _fly_cache.clear()
    _fly_cache[key] = im
    return im

# ---------------- settings card ----------------
SIDEBAR_ROWS = [
    [('Style', 'style', [('dot', 'Dot'), ('rings', 'Rings')]), ('Open the column on', 'hover_card', [(True, 'Hover'), (False, 'Click')])],
    [('Show under the rings', 'show', [('left', '% left'), ('used', '% used'), ('off', 'Nothing')])],
    [('Rings to show', 'prov', [('claude', 'Claude'), ('codex', 'Codex'), ('antigravity', 'Antigravity'), ('higgsfield', 'Higgsfield')])],
    [('Size', 'size', [('S', 'Small'), ('M', 'Medium'), ('L', 'Large')], .6), ('Dock to', 'edge', [('left', 'Left'), ('right', 'Right')], .4)],
    [('Refresh every', 'refresh_seconds', [(60, '1 min'), (120, '2 min'), (300, '5 min'), (900, '15 min')])],
]
HELP = 'More (lock, rings glass and layout, subscriptions file): right-click the column. Ctrl+Alt+U opens this card from anywhere.'

def _wrap(dr, txt, fnt, maxw):
    out, line = [], ''
    for w in txt.split():
        t = (line + ' ' + w).strip()
        if dr.textlength(t, font=fnt) <= maxw: line = t
        else: out.append(line); line = w
    if line: out.append(line)
    return out

def card(m, u):
    """The black settings card. m = dict(tab, draft, expand, keys, data, st, best, fetched_at).
    -> (RGBA image, hits [((x0, y0, x1, y1), action)]) with hits in the image's pixels."""
    SS = 2; k = u * SS; W = CARD_W; pad = 18
    big = Image.new('RGBA', (int(W * k), int(1400 * k)), BLACK + (255,)); dr = ImageDraw.Draw(big); hits = []
    def K(*v): return tuple(x * k for x in v)
    def hit(x0, y0, x1, y1, act): hits.append(((x0 * u, y0 * u, x1 * u, y1 * u), act))
    def txt(x, y, s, f, col, anchor='lm'): dr.text(K(x, y), s, font=f, fill=col + (255,), anchor=anchor)
    f11, f12, f12s, f14 = font(11 * k, 'text'), font(12 * k, 'text'), font(12 * k, 'semi'), font(14 * k, 'semi')
    # header: two text tabs + close button
    tab = m.get('tab', 'side'); x = pad
    for name, label in (('side', 'Sidebar'), ('costs', 'Usage & costs')):
        txt(x, 26, label, f14, WHITE if tab == name else GREY); tw = dr.textlength(label, font=f14) / k
        hit(x - 4, 12, x + tw + 4, 40, ('tab', name)); x += tw + 14
    cx = W - pad - 12; dr.ellipse(K(cx - 12, 14, cx + 12, 38), fill=CLOSE_BG + (255,))
    txt(cx, 26, ICON_X, font(9 * k, 'icon'), WHITE, 'mm'); hit(cx - 14, 12, cx + 14, 40, ('close',))
    y = 54
    if tab == 'side': y = _card_side(m, dr, K, hit, txt, y, pad, W, f11, f12, f12s, k)
    else: y = _card_costs(m, dr, K, hit, txt, y, pad, W, f11, f12, f12s, k)
    y += 10; dr.rounded_rectangle(K(pad, y, W - pad, y + 36), 18 * k, fill=WHITE + (255,))
    txt(W / 2, y + 18, 'Save changes', font(13 * k, 'semi'), (0, 0, 0), 'mm'); hit(pad, y, W - pad, y + 36, ('save',))
    H = y + 36 + pad
    out = big.crop((0, 0, int(W * k), int(H * k))).resize((int(round(W * u)), int(round(H * u))), Image.LANCZOS)
    w, h = out.size; ys, xs = np.mgrid[0:h, 0:w].astype(np.float32) + .5
    a = _cov(_sd_box(xs, ys, w / 2, h / 2, w / 2, h / 2, CARD_R * u))
    arr = np.asarray(out).copy(); arr[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(arr), hits

def _segment(dr, K, hit, txt, x0, x1, y, opts, is_on, act, f12, f12s, k):
    dr.rounded_rectangle(K(x0, y, x1, y + 30), 14 * k, fill=SEG_BG + (255,))
    cw = (x1 - x0 - 6) / len(opts)
    for i, (val, label) in enumerate(opts):
        a, b = x0 + 3 + i * cw, x0 + 3 + (i + 1) * cw; on = is_on(val)
        if on: dr.rounded_rectangle(K(a, y + 3, b, y + 27), 12 * k, fill=CHIP + (255,))
        f = f12s if on else f12
        lab = fit(dr, label, f, (b - a - 6) * k)
        txt((a + b) / 2, y + 15, lab, f, WHITE if on else GREY, 'mm'); hit(a, y, b, y + 30, act(val))

def _card_side(m, dr, K, hit, txt, y, pad, W, f11, f12, f12s, k):
    d = m['draft']
    for row in SIDEBAR_ROWS:
        n = len(row); avail = W - 2 * pad - 10 * (n - 1); x0 = pad
        for grp in row:
            label, key, opts = grp[:3]; gw = avail * (grp[3] if len(grp) > 3 else 1 / n)
            txt(x0, y + 6, label, f11, GREY)
            if key == 'prov':
                _segment(dr, K, hit, txt, x0, x0 + gw, y + 16, opts, lambda v: d['prov'].get(v, True), lambda v: ('toggle', 'prov', v), f12, f12s, k)
            else:
                _segment(dr, K, hit, txt, x0, x0 + gw, y + 16, opts, lambda v, key=key: d.get(key) == v, lambda v, key=key: ('set', key, v), f12, f12s, k)
            x0 += gw + 10
        y += 58
    for line in _wrap(dr, HELP, f11, (W - 2 * pad) * k):
        txt(pad, y + 8, line, f11, GREY); y += 16
    return y + 4

def _card_costs(m, dr, K, hit, txt, y, pad, W, f11, f12, f12s, k):
    c1, c2, c3, c4 = 196, 246, 296, W - pad; now = P.now()
    txt(pad, y + 6, 'Model', f11, GREY)
    for c, lab in ((c1, 'Used'), (c2, 'Spent'), (c3, 'Left'), (c4, 'Resets')): txt(c, y + 6, lab, f11, GREY, 'rm')
    y += 22; used_main, spent, left = [], 0.0, 0.0; any_money = False
    for key in m['keys']:
        p = (m['data'] or {}).get(key); Ls = (p or {}).get('layers') or []; col = RING[key]
        if not Ls:
            dr.ellipse(K(pad + 1, y + 2.5, pad + 8, y + 9.5), fill=col + (255,))
            txt(pad + 14, y + 6, P.NAMES[key], f12, WHITE)
            txt(c4, y + 6, fit(dr, (p or {}).get('error') or 'loading…', f11, 150 * k), f11, GREY, 'rm'); y += 20; continue
        for i, L in enumerate(Ls):
            if i == 0: dr.ellipse(K(pad + 1, y + 2.5, pad + 8, y + 9.5), fill=col + (255,))
            name = (P.NAMES[key] + ' · ' + L['label']) if i == 0 else ('   ' + L['label'])
            txt(pad + 14, y + 6, fit(dr, name, f12 if i == 0 else f11, (c1 - 42 - pad - 14) * k), f12 if i == 0 else f11, WHITE if i == 0 else (200, 200, 205))
            u_, s_, l_ = layer_numbers(L)
            for c, v in ((c1, u_), (c2, s_), (c3, l_)): txt(c, y + 6, v, f12, WHITE, 'rm')
            txt(c4, y + 6, fmt_td(L['resets'] - now) if L.get('resets') else '—', f11, GREY, 'rm')
            if i == 0 and L.get('left') is not None: used_main.append(1 - L['left'])
            if L.get('unit') == '$' and L.get('amt_total'): any_money = True; spent += L.get('amt_spent') or 0; left += L.get('amt_left') or 0
            y += 20
    dr.line(K(pad, y + 2, W - pad, y + 2), fill=LINE + (255,), width=max(1, int(k))); y += 10
    txt(pad, y + 8, 'Total', font(13 * k, 'semi'), WHITE)
    tot = (f'{sum(used_main) / len(used_main) * 100:.0f}%' if used_main else '—', money(spent, '$') if any_money else '—', money(left, '$') if any_money else '—')
    for c, v in zip((c1, c2, c3), tot): txt(c, y + 8, v, font(13 * k, 'semi'), WHITE, 'rm')
    y += 22
    ft = m.get('fetched_at'); line = 'Used = average of the main limits · money = Claude API budget'
    if ft: line = 'updated ' + fmt_age(max(0, dt.datetime.now().timestamp() - ft)) + ' · ' + line
    for ln in _wrap(dr, line, f11, (W - 2 * pad) * k): txt(pad, y + 6, ln, f11, GREY); y += 15
    y += 4
    notes = [f"{P.NAMES[key]}: {n}" for key in m['keys'] for n in (((m['data'] or {}).get(key) or {}).get('notes') or [])]
    subs = [P.sub_line(s_)[0] for s_ in (m['st'].get('subscriptions') or [])]
    prices = [s_ for s_ in (m['st'].get('subscriptions') or []) if s_.get('price') and (s_.get('currency') or 'USD').upper() == 'USD']
    if prices: subs.append('plans ≈ $' + f"{sum(float(s_['price']) for s_ in prices):,.0f}/mo")
    subs.append('edit: right-click the column > Subscriptions and settings file')
    for name, label, lines in (('notes', 'Notes and credits', notes), ('subs', 'Subscriptions', subs)):
        dr.line(K(pad, y, W - pad, y), fill=LINE + (255,), width=max(1, int(k))); op = name in m.get('expand', set())
        tx, ty = pad + 4, y + 16  # drawn triangle: the font has no ▸ / ▾
        tri = ((tx - 3, ty - 4), (tx + 3, ty), (tx - 3, ty + 4)) if not op else ((tx - 4, ty - 2.5), (tx + 4, ty - 2.5), (tx, ty + 3))
        dr.polygon([K(*pt) for pt in tri], fill=WHITE + (255,))
        txt(pad + 14, ty, label, f12, WHITE); hit(pad, y, W - pad, y + 30, ('expand', name)); y += 30
        if op:
            for ln in (lines or ['nothing here yet'])[:14]:
                for w in _wrap(dr, ln, f11, (W - 2 * pad - 12) * k)[:2]: txt(pad + 12, y + 6, w, f11, GREY); y += 15
            y += 4
    return y
