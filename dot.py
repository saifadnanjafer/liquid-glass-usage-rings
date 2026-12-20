# "Dot" style (20/12, Saif, after an iOS-inspired reel): a tiny white dot that opens one glass panel with
# every service at once: % left, a gradient bar, when it resets, and money/credits wherever the service gives
# them (Claude API spend, Codex credits, Higgsfield credits of 3,000, plan prices from the settings file).
# Same data as the rings (providers.py); this file only draws. rings.py handles hover, motion and placement.
import datetime as dt
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance
import providers as P
from liquid import _font
from card import fmt_td, fmt_age, fit

TXT, DIM, FAINT = (245, 245, 247), (170, 170, 178), (120, 120, 128)

# ---------------- the dot ----------------
_dots = {}
def dot_image(win, scale, hot=False, halo=None):
    """win = window size px. hot = hovered (dot grows a little and glows). halo = (r,g,b) ring when a service runs low."""
    key = (win, round(scale, 3), hot, halo)
    if key in _dots: return _dots[key]
    SS = 4; D = win * SS; c = D / 2; r = (6.5 if hot else 5.0) * scale * SS
    im = Image.new('RGBA', (D, D), (0, 0, 0, 0))
    sh = Image.new('RGBA', (D, D), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((c - r * 1.15, c - r * .85, c + r * 1.15, c + r * 1.45), fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(r * .55)))
    if hot:
        gl = Image.new('RGBA', (D, D), (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse((c - r * 2.1, c - r * 2.1, c + r * 2.1, c + r * 2.1), fill=(255, 255, 255, 70))
        im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(r * .7)))
    dr = ImageDraw.Draw(im)
    if halo: dr.ellipse((c - r * 1.75, c - r * 1.75, c + r * 1.75, c + r * 1.75), outline=tuple(halo) + (235,), width=int(r * .42))
    dr.ellipse((c - r, c - r, c + r, c + r), fill=(255, 255, 255, 252))
    out = im.resize((win, win), Image.LANCZOS)
    if len(_dots) > 16: _dots.clear()
    _dots[key] = out
    return out

# ---------------- the panel ----------------
def _material(bg, W, H):
    """iOS-like dark glass from whatever is behind the panel: heavy blur, a bit more colour, darkened."""
    if bg is None: bg = Image.new('RGB', (W, H), (40, 40, 48))
    b = bg.convert('RGB').resize((max(1, W // 8), max(1, H // 8)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
    b = b.resize((W, H), Image.BICUBIC)
    b = ImageEnhance.Color(b).enhance(1.6)
    a = np.asarray(b, dtype=np.float32) * .24 + np.array([14, 14, 20], np.float32) * .76
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGB').convert('RGBA')

def _bar(im, x0, y0, x1, h, frac, col, grey=False):
    """Capsule bar: faint track, then a gradient fill (lighter start -> full service colour), like the rings."""
    dr = ImageDraw.Draw(im); w = x1 - x0
    dr.rounded_rectangle((x0, y0, x1, y0 + h), h / 2, fill=(255, 255, 255, 34))
    if frac is None or frac <= .004: return
    fw = max(h, int(round(w * min(frac, 1))))
    if grey: col = tuple(int(v * .35 + 150 * .65) for v in col)
    c0 = np.array([v + (255 - v) * .42 for v in col], np.float32); c1 = np.array(col, np.float32)
    t = np.linspace(0, 1, fw, dtype=np.float32)[None, :, None]
    rgb = np.repeat((c0 + (c1 - c0) * t), h, axis=0).clip(0, 255).astype(np.uint8)
    SS = 3; m = Image.new('L', (fw * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, fw * SS - 1, h * SS - 1), h * SS / 2, fill=250)
    fill = Image.fromarray(rgb, 'RGB').convert('RGBA'); fill.putalpha(m.resize((fw, h), Image.LANCZOS))
    im.alpha_composite(fill, (int(x0), int(y0)))

def _short(label, main_label):
    """The part of a ring's label that tells it apart from the main ring: 'Weekly · Fable' -> 'Fable',
    'Claude models · 5-hour' (main 'Gemini models · 5-hour') -> 'Claude models'."""
    parts = label.split(' · '); mp = set(main_label.split(' · '))
    own = [x for x in parts if x not in mp]
    return ' · '.join(own or parts)

def _detail_lines(p, now):
    """-> (line under the bar, extra line or ''), using only numbers the service actually reported."""
    Ls = p.get('layers') or []
    if not Ls: return (p.get('error') or 'no data yet'), ''
    main = Ls[0]; first = []
    if main.get('extra'): first.append(main['extra'])
    if not (main.get('extra') and main['label'].lower() in main['extra'].lower()): first.append(main['label'])
    if main.get('resets'): first.append('resets in ' + fmt_td(main['resets'] - now))
    extra = []
    for L in Ls[1:]:
        if L.get('extra'): extra.append(f"{L['label'].split(' · ')[0]} {L['extra']}")
        elif L.get('left') is not None: extra.append(f"{_short(L['label'], main['label'])} {L['left'] * 100:.0f}%")
        else: extra.append(f"{_short(L['label'], main['label'])} —")
    for n in p.get('notes') or []:
        if n.startswith('Credits:'): extra.append(n.split(' (')[0])
    return ' · '.join(first), ' · '.join(extra)

def _plans_cost(settings, keys):
    """Monthly plan prices Saif typed in the settings file (subscriptions); None when none are filled in."""
    tot, cur = 0.0, None
    for s in settings.get('subscriptions') or []:
        if (s.get('service') or '').lower() in keys and s.get('price'):
            try: tot += float(s['price']); cur = (s.get('currency') or 'USD').upper()
            except Exception: pass
    return (tot, cur) if cur else None

def panel(data, keys, settings, scale=1.0, bg=None, best=None, fetched_at=None):
    """data = {key: provider dict or None}; keys = services to show, in order. bg = RGB of the screen behind."""
    u = scale; W = int(344 * u); pad = int(16 * u); now = P.now()
    f_h, f_hs = _font(19 * u), _font(11.5 * u, False)
    f_name, f_plan, f_pct, f_left = _font(14 * u), _font(11 * u, False), _font(17 * u), _font(9.5 * u, False)
    f_line = _font(11 * u, False)
    blocks = []
    for k in keys:
        p = data.get(k) or dict(P._blank(k), error='loading…')
        l1, l2 = _detail_lines(p, now)
        blocks.append((k, p, l1, l2))
    head_h = int(44 * u); foot_h = int(30 * u)
    H = pad + head_h + sum(int((68 if b[3] else 52) * u) for b in blocks) + foot_h
    # body: material + rounded corners + hairline border + soft shadow
    m = int(10 * u); Wo, Ho = W + 2 * m, H + 2 * m
    out = Image.new('RGBA', (Wo, Ho), (0, 0, 0, 0))
    sh = Image.new('RGBA', (Wo, Ho), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((m + 2, m + 6, m + W - 2, m + H + 2), 22 * u, fill=(0, 0, 0, 120))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7 * u)))
    SS = 3; mk = Image.new('L', (W * SS, H * SS), 0)
    ImageDraw.Draw(mk).rounded_rectangle((0, 0, W * SS - 1, H * SS - 1), 22 * u * SS, fill=246)
    body = _material(bg, W, H); body.putalpha(mk.resize((W, H), Image.LANCZOS))
    out.alpha_composite(body, (m, m))
    dr = ImageDraw.Draw(out)
    dr.rounded_rectangle((m, m, m + W - 1, m + H - 1), 22 * u, outline=(255, 255, 255, 42), width=1)
    x0, x1 = m + pad, m + W - pad; y = m + pad
    # header
    dr.text((x0, y + 12 * u), 'AI usage', font=f_h, fill=TXT, anchor='lm')
    loc = dt.datetime.now()
    dr.text((x1, y + 12 * u), loc.strftime('%a %d %b · %H:%M'), font=f_hs, fill=DIM, anchor='rm')
    y += head_h
    for i, (k, p, l1, l2) in enumerate(blocks):
        if i: dr.line((x0, y - 6 * u, x1, y - 6 * u), fill=(255, 255, 255, 22), width=1)
        col = P.PALETTE[k][0]; Ls = p.get('layers') or []; main = Ls[0] if Ls else None
        grey = bool(p.get('stale')) or main is None
        dr.ellipse((x0, y + 3 * u, x0 + 10 * u, y + 13 * u), fill=(col if not grey else (150, 150, 155)) + (255,))
        dr.text((x0 + 17 * u, y + 8 * u), P.NAMES[k], font=f_name, fill=TXT, anchor='lm')
        nw = dr.textlength(P.NAMES[k], font=f_name)
        tx = x0 + 17 * u + nw + 8 * u; room = x1 - 110 * u - tx
        tag = (p.get('plan') or '') + ('  · old reading' if p.get('stale') else '')
        if best == k:  # Saif's balance rule: most spare quota for its time left -> use this one more
            up = '▲ use more'; uw = dr.textlength(up, font=f_plan)
            dr.text((x1 - 110 * u - uw + 40 * u, y + 9 * u), up, font=f_plan, fill=(110, 225, 150), anchor='lm'); room -= uw - 30 * u
        if tag.strip() and room > 20: dr.text((tx, y + 9 * u), fit(dr, tag.strip(), f_plan, room), font=f_plan, fill=DIM, anchor='lm')
        pct = '—' if not main or main['left'] is None else f"{main['left'] * 100:.0f}%"
        dr.text((x1 - 28 * u, y + 8 * u), pct, font=f_pct, fill=(col if not grey else DIM), anchor='rm')
        dr.text((x1, y + 9 * u), 'left', font=f_left, fill=FAINT, anchor='rm')
        _bar(out, x0, int(y + 21 * u), x1, max(4, int(6 * u)), None if not main else main['left'], col, grey)
        dr = ImageDraw.Draw(out)
        dr.text((x0, y + 37 * u), fit(dr, l1, f_line, x1 - x0), font=f_line, fill=DIM, anchor='lm')
        if l2: dr.text((x0, y + 52 * u), fit(dr, l2, f_line, x1 - x0), font=f_line, fill=DIM, anchor='lm')
        y += int((68 if l2 else 52) * u)
    # footer: plan prices if Saif filled them in, and how fresh the reading is
    dr.line((x0, y - 4 * u, x1, y - 4 * u), fill=(255, 255, 255, 22), width=1)
    pc = _plans_cost(settings, keys); left_txt = ''
    if pc: left_txt = f"plans ≈ {'$' if pc[1] == 'USD' else pc[1] + ' '}{pc[0]:,.0f}/mo"
    if left_txt: dr.text((x0, y + 10 * u), left_txt, font=f_line, fill=DIM, anchor='lm')
    if fetched_at: dr.text((x1, y + 10 * u), 'updated ' + fmt_age(max(0, dt.datetime.now().timestamp() - fetched_at)) + ' · right-click: settings',
                           font=f_line, fill=FAINT, anchor='rm')
    return out

def panel_size(data, keys, scale=1.0):
    """(width, height) panel() will return for this data, without drawing it (rings.py places the panel first,
    then reads the screen behind that exact rectangle for the glass)."""
    u = scale; now = P.now(); m = int(10 * u)
    rows = sum(int((68 if _detail_lines(data.get(k) or dict(P._blank(k), error='loading…'), now)[1] else 52) * u) for k in keys)
    return int(344 * u) + 2 * m, int(16 * u) + int(44 * u) + rows + int(30 * u) + 2 * m
