# Hover card: everything about one service in a small dark glass panel.
import datetime as dt
from PIL import Image, ImageDraw, ImageFilter
import providers as P
from liquid import _font

def fmt_td(td):
    if td is None: return '—'
    s = int(td.total_seconds())
    if s <= 0: return 'now'
    d, s = divmod(s, 86400); h, s = divmod(s, 3600); m = s // 60
    return f'{d}d {h}h' if d else (f'{h}h {m:02d}m' if h else f'{m}m')

def fmt_age(sec):
    sec = int(sec or 0)
    if sec < 90: return 'just now'
    if sec < 5400: return f'{sec // 60}m ago'
    return f'{sec // 3600}h ago'

def fit(dr, txt, font, maxw):
    if dr.textlength(txt, font=font) <= maxw: return txt
    while txt and dr.textlength(txt + '…', font=font) > maxw: txt = txt[:-1]
    return txt.rstrip(' ·') + '…'

GOOD, WARN, BAD, DIMC, TXT = (110, 225, 150), (255, 200, 90), (255, 110, 100), (165, 165, 172), (242, 242, 245)

def render(p, settings, scale=1.0, best=False, fetched_at=None):
    u = scale; W = int(330 * u); pad = int(16 * u)
    f_t, f_b, f_s, f_x = _font(17 * u), _font(13 * u), _font(12 * u, False), _font(11 * u, False)
    rows = []  # (kind, payload)
    for i, L in enumerate(p['layers']):
        rows.append(('layer', (i, L)))
    for s in P.subs_for(p['key'], settings):
        rows.append(('sub', P.sub_line(s)))
    for n in p['notes']: rows.append(('note', n))
    for n, s in P.other_subs_due(settings):
        rows.append(('sub', (P.sub_line(s)[0], n <= 3)))
    if p.get('error') and not p['layers']: rows.append(('err', p['error']))
    # height
    h = pad + int(26 * u) + int(8 * u)
    for k, _ in rows: h += int((50 if k == 'layer' else 19) * u)
    h += int(34 * u)
    S = 3; im = Image.new('RGBA', (W * S, h * S), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    rad = 16 * u * S
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((6 * S, 8 * S, W * S - 6 * S, h * S - 2 * S), rad, fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6 * S)))
    dr.rounded_rectangle((4 * S, 4 * S, W * S - 4 * S, h * S - 6 * S), rad, fill=(20, 20, 26, 238), outline=(255, 255, 255, 46), width=S)
    im = im.resize((W, h), Image.LANCZOS); dr = ImageDraw.Draw(im)
    x0, x1 = pad, W - pad; y = pad
    col = p['color']
    dr.ellipse((x0, y + 4 * u, x0 + 12 * u, y + 16 * u), fill=col + (255,))
    dr.text((x0 + 20 * u, y + 10 * u), p['name'], font=f_t, fill=TXT, anchor='lm')
    plan = p.get('plan') or ''
    if plan: dr.text((x1, y + 10 * u), plan, font=f_s, fill=DIMC, anchor='rm')
    y += int(26 * u)
    dr.line((x0, y, x1, y), fill=(255, 255, 255, 30), width=1); y += int(8 * u)
    bi = P.balance_index(p)
    for k, v in rows:
        if k == 'layer':
            i, L = v; t = P.time_left_frac(L); left = L['left']
            dr.text((x0, y + 8 * u), fit(dr, L['label'], f_b, (x1 - x0) * .66), font=f_b, fill=TXT, anchor='lm')
            pct = '—' if left is None else f'{left * 100:.0f}% left'
            dr.text((x1, y + 8 * u), pct, font=f_b, fill=L['color'], anchor='rm')
            by = y + 20 * u; bh = 6 * u
            dr.rounded_rectangle((x0, by, x1, by + bh), bh / 2, fill=(255, 255, 255, 26))
            if left: dr.rounded_rectangle((x0, by, x0 + max(bh, (x1 - x0) * left), by + bh), bh / 2, fill=L['color'] + (255,))
            if t is not None:  # pace marker
                mx = x0 + (x1 - x0) * t; dr.line((mx, by - 3 * u, mx, by + bh + 3 * u), fill=(255, 255, 255, 230), width=max(1, int(2 * u)))
            rs = L.get('resets'); td = (rs - P.now()) if rs else None
            info = 'resets in ' + fmt_td(td) if rs else 'reset time unknown'
            if rs: info += ' · ' + rs.astimezone().strftime('%a %H:%M')
            if L.get('extra'): info += ' · ' + L['extra']
            dr.text((x0, y + 38 * u), info, font=f_x, fill=DIMC, anchor='lm')
            if left is not None and t is not None:
                diff = (left - t) * 100
                if i == 0 and bi is not None:
                    txt, c = (f'×{bi:.2f}' + (' · use more' if best else ''), GOOD if bi >= 1 else (WARN if bi >= .7 else BAD))
                else:
                    txt, c = ((f'+{diff:.0f}% spare', GOOD) if diff >= 0 else (f'{diff:.0f}% fast', WARN if diff > -15 else BAD))
                dr.text((x1, y + 38 * u), txt, font=f_x, fill=c, anchor='rm')
            y += int(50 * u)
        elif k == 'sub':
            txt, due = v
            dr.text((x0, y + 9 * u), fit(dr, '$  ' + txt, f_s, x1 - x0), font=f_s, fill=WARN if due else TXT, anchor='lm'); y += int(19 * u)
        elif k == 'note':
            dr.text((x0, y + 9 * u), fit(dr, v, f_s, x1 - x0), font=f_s, fill=BAD if 'REACHED' in v else DIMC, anchor='lm'); y += int(19 * u)
        else:
            dr.text((x0, y + 9 * u), v, font=f_s, fill=BAD, anchor='lm'); y += int(19 * u)
    y += int(4 * u)
    dr.line((x0, y, x1, y), fill=(255, 255, 255, 30), width=1)
    foot = 'updated ' + fmt_age(p.get('age') or 0) + (' (old)' if p.get('stale') else '') + '  ·  right-click: settings'
    dr.text((x0, y + 12 * u), foot, font=f_x, fill=(130, 130, 138), anchor='lm')
    return im
