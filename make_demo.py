"""Regenerate demo.png on a neutral background (no screen capture, sample numbers)."""
import datetime as dt
import numpy as np
from PIL import Image
import liquid, card, providers as P

H, W = 560, 900
yy, xx = np.mgrid[0:H, 0:W]
bg = np.dstack([(40 + 120 * xx / W), (60 + 80 * yy / H), (140 + 90 * (1 - xx / W))]).astype(np.uint8)
st = ((xx // 18) % 2 == 0); bg[st] = (bg[st] * 0.8).astype(np.uint8)
src = Image.fromarray(bg).convert('RGBA')
liquid.ImageGrab.grab = lambda bbox=None, all_screens=True: src.crop(bbox)
liquid.grab = lambda bbox: src.crop(bbox).convert('RGB')  # 20/12: rings now read the screen through liquid.grab
now = P.now(); h = dt.timedelta(hours=1)

def prov(key, plan, layers, notes):
    p = P._blank(key); p['plan'] = plan; p['notes'] = notes
    for lab, left, rs, win in layers: P._add(p, lab, left, now + rs, win)
    return p

ps = [prov('claude', 'Max 20x', [('Weekly · all models', .38, 19 * h, 7 * P.D), ('Weekly · Fable', .76, 19 * h, 7 * P.D), ('5-hour session', .64, 3 * h, 5 * P.H)],
           ['Used by: Cowork 43% · Claude Code 17% · Chats 2%']),
      prov('codex', 'ChatGPT Pro', [('Weekly', .87, 125 * h, 7 * P.D)], ['Credits: 46,089']),
      prov('antigravity', 'Google AI Pro', [('Gemini models · 5-hour', .43, 1.2 * h, 5 * P.H), ('Claude models · 5-hour', 1.0, 4 * h, 5 * P.H)], [])]
hf = P._blank('higgsfield'); hf['plan'] = 'Ultra'
P._add(hf, 'Credits', 2321 / 3000, None, None); hf['layers'][0]['extra'] = '2,321 of 3,000 credits'; P._add(hf, 'Cashback live', .43, now + 290 * h, 29 * P.D)
ps.append(hf)
out = src.copy(); d = 96; Wt = int(d * 1.3); x0 = 40
for i, p in enumerate(ps):
    Ls = p['layers']; bx = x0 + i * (Wt + 10)
    t = liquid.rings_tile((bx, 30, bx + Wt, 30 + Wt), d, [(L['left'], L['color']) for L in Ls], P.time_left_frac(Ls[0]),
                          f"{Ls[0]['left'] * 100:.0f}", P.NAMES[p['key']], hot=(i == 0), badge=(i == 0))
    out.alpha_composite(t, (bx, 30))
c = card.render(ps[0], {'subscriptions': [{'service': 'claude', 'name': 'Claude Max', 'price': 200, 'renews_day': (dt.date.today() + dt.timedelta(days=2)).day}]}, 1.25, best=True)
out.alpha_composite(c, (x0, 30 + Wt + 12))
out.convert('RGB').save('demo.png')
print('demo.png written')

# 20/12: the "dot" style -- a tiny white dot, and the one panel that grows out of it (same sample numbers)
import dot
keys = [p['key'] for p in ps]; data = {p['key']: p for p in ps}
pan = dot.panel(data, keys, {}, 1.25, bg=src.crop((70, 40, 70 + 460, 40 + 480)).convert('RGB'), best='claude', fetched_at=dt.datetime.now().timestamp() - 60)
out2 = src.crop((0, 0, 560, 560)).copy(); out2.alpha_composite(dot.dot_image(36, 1.25, True), (28, 26))
out2.alpha_composite(pan, (62, 40)); out2.convert('RGB').save('demo_dot.png')
print('demo_dot.png written')
