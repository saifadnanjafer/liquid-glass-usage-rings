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

# 20/12: the "dot" style (Saif's reel): black tab on the right screen edge -> column of rings -> flyout / settings card
import time, dot
hf['layers'][0].update(amt_spent=679.0, amt_left=2321.0, amt_total=3000.0, unit='credits')
keys = [p['key'] for p in ps]; data = {p['key']: p for p in ps}
SW, SH = 620, 560
scr = Image.fromarray(np.dstack([(20 + 30 * yy[:SH, :SW] / SH), (44 + 40 * xx[:SH, :SW] / SW), (50 + 30 * xx[:SH, :SW] / SW)]).astype(np.uint8)).convert('RGBA')
class Host:
    st = {'style': 'dot', 'size': 'M', 'providers': {k: True for k in keys}, 'pos': {'cx': SW - 1, 'cy': 120, 'edge': 'right'}, 'subscriptions': []}
    data = data; fetched_at = {k: time.time() - 60 for k in keys}
    def enabled(h): return keys
    def best(h): return 'codex'
    def dock_saved(h, refetch=False): pass
shots = []
dk = dot.Dock(Host(), lambda im, x, y: shots.append((im.copy(), x, y)), lambda x, y: ((0, 0, SW, SH), (0, 0, SW, SH)), 1.0)
def frame(x, y, sec):
    t = time.time()
    while time.time() - t < sec: dk.tick(x, y, False); time.sleep(.015)
    im, x0, y0 = shots[-1]; o = scr.copy(); o.alpha_composite(im, (x0, y0)); return o
closed = frame(10, 600, .1)
g = dk.geo(); frame(SW - 5, g['tt'] + g['th'] / 2, .7); flyout = frame(SW - 30, g['ct'] + 8 + 64 + 32, 1.0)
dk.open_settings(); card_ = frame(SW - 20, g['gt'] + 18, .6)
parts = [closed.crop((SW - 120, 0, SW, SH)), flyout.crop((SW - 300, 0, SW, SH)), card_.crop((SW - 470, 0, SW, SH))]
out2 = Image.new('RGBA', (sum(q.width for q in parts) + 20, SH), (0, 0, 0, 255)); x = 0
for q in parts: out2.alpha_composite(q, (x, 0)); x += q.width + 10
out2.convert('RGB').save('demo_dot.png')
print('demo_dot.png written')
