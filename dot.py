# "Dot" style controller, rebuilt 20/12 to match the reel Saif sent (DhADb9LOhX3; spec + frames in
# BRAIN/ai-tools/liquid-glass-usage-rings/REEL_DOT_REFERENCE_20261220/DOT_SPEC_FROM_REEL_20261220.md).
# A black tab glued to the left or right screen edge with a white dot in it. Hover (or click) and it grows down
# into a black column with one ring per service, rings fading in one after another, then a round gear tab.
# Hover a ring: a black flyout slides out beside it (name, two numbers, a detail line, a pin). The gear opens a
# black settings card (Sidebar / Usage & costs). Drawing is in dotdraw.py; rings.py owns the window and data.
import time, math, ctypes
import numpy as np
from PIL import Image
import dotdraw as D, providers as P

SIZE_F = {'S': .85, 'M': 1.0, 'L': 1.2}
OPEN_MS, CLOSE_MS, RING_DELAY_MS, STAGGER_MS, FADE_MS = 300, 250, 80, 60, 120   # reel: 300 ms spring, 60 ms stagger
FLY_IN_S, FLY_OUT_S, FLY_FOLLOW_S, CARD_IN_S, GRACE_S = .18, .14, .05, .15, .25
LOW_LEFT = .15                        # a service under 15 % left tints the closed dot in its colour
TICK_ANIM, TICK_OPEN, TICK_CLOSED, TICK_AWAY = 15, 50, 90, 700

def spring(t):
    """Damped spring 0 -> 1 (damping 0.8: about 1 % overshoot), settled at t = 1."""
    if t >= 1: return 1.0
    z, w = .8, 6.25; wd = w * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z * w / wd * math.sin(wd * t))
def clamp01(v): return 0.0 if v < 0 else 1.0 if v > 1 else v
def ease_out(t): t = clamp01(t); return 1 - (1 - t) ** 3
def ease_in_out(t): t = clamp01(t); return t * t * (3 - 2 * t)

def _put(canvas, im, x, y, op=1.0):
    """alpha_composite im onto canvas at (x, y) with opacity op, clipped to the canvas."""
    if op <= .003 or im is None: return
    x, y = int(round(x)), int(round(y))
    if op < .997:
        a = np.asarray(im).copy(); a[..., 3] = (a[..., 3] * op).astype(np.uint8); im = Image.fromarray(a)
    l, t = max(0, -x), max(0, -y); r, b = min(im.width, canvas.width - x), min(im.height, canvas.height - y)
    if r <= l or b <= t: return
    if (l, t, r, b) != (0, 0, im.width, im.height): im = im.crop((l, t, r, b))
    canvas.alpha_composite(im, (x + l, y + t))

class Dock:
    def __init__(s, host, push, monitor, scale, log=print):
        s.h, s.push, s.monitor, s.scale, s.log = host, push, monitor, scale, log
        s.phase, s.t0, s.e, s.e_from = 'closed', 0.0, 0.0, 0.0
        s.ra, s.ra_from, s.ga, s.ga_from = [], [], 0.0, 0.0
        s.pinned, s.pin_ring, s.hold_closed = False, None, False
        s.fly_i, s.fly_t, s.fly_y = None, 0.0, 0.0
        s.card = None; s.leave_at = None; s.last = time.time(); s.key = None
        s.drag = None; s.drag_pos = None; s.data_ver = 0

    # ---------- geometry ----------
    def geo(s):
        st = s.h.st; u = s.scale * SIZE_F.get(st.get('size', 'M'), 1.0); ks = s.h.enabled(); n = len(ks)
        pos = st.get('pos') or {}
        if s.drag_pos: cx, cy, edge = s.drag_pos
        elif pos.get('edge') in ('left', 'right') and pos.get('cy') is not None: cx, cy, edge = pos['cx'], pos['cy'], pos['edge']
        else:  # no side saved yet (rings sat at the top): right edge, 40 % down, like the reel
            (ml, mt, mr, mb), _ = s.monitor(pos.get('cx') or 0, pos.get('cy') or 0)
            cx, cy, edge = mr - 1, mt + (mb - mt) * .4, 'right'
        _, (wl, wt, wr, wb) = s.monitor(cx, cy); m8 = 8 * u
        th = D.TAB_H * u; tt = min(max(cy - th / 2, wt + m8), wb - m8 - th)
        ch = n * D.ROW_H * u + 2 * D.COL_PAD * u; gh, gap = D.GEAR_H * u, D.GEAR_GAP * u
        ct = max(min(tt, wb - m8 - (ch + gap + gh)), wt + m8)
        return dict(u=u, ks=ks, n=n, edge=edge, ex=(wr if edge == 'right' else wl), wl=wl, wt=wt, wr=wr, wb=wb,
                    tt=tt, th=th, ct=ct, ch=ch, gt=ct + ch + gap, gh=gh)
    def shape(s, g):
        """Current (width, top, height) of the black column while it morphs between tab (e=0) and column (e=1)."""
        e = s.e; u = g['u']
        return (D.TAB_W * u + (D.COL_W - D.TAB_W) * u * min(e, 1.03), g['tt'] + (g['ct'] - g['tt']) * e, g['th'] + (g['ch'] - g['th']) * e)
    def fly_target(s, g, i):
        u = g['u']; y = g['ct'] + D.COL_PAD * u + (i + .5) * D.ROW_H * u - D.FLY_H * u / 2
        return min(max(y, g['ct']), g['ct'] + g['ch'] - D.FLY_H * u)
    def ux(s, g, x): return (g['ex'] - x) if g['edge'] == 'right' else (x - g['ex'])
    def fly_img_x(s, g):
        u = g['u']; return (g['ex'] - (D.COL_W + D.FLY_W) * u) if g['edge'] == 'right' else (g['ex'] + D.COL_W * u)

    def region(s, x, y, g):
        """What the mouse is over: card / pin / fly / gear / ring:i / col / tab / None."""
        u = g['u']; ux = s.ux(g, x); m = 4 * u
        c = s.card
        if c is not None and c.get('rect') and c['t'] > .5:
            l, t, r, b = c['rect']
            if l <= x <= r and t <= y <= b: return 'card'
        if ux < -2: return None
        if s.phase == 'closed':
            return 'tab' if ux <= (D.TAB_W + 6) * u and g['tt'] - 6 * u <= y <= g['tt'] + g['th'] + 6 * u else None
        w, top, h = s.shape(g)
        if s.fly_i is not None and s.fly_t > .3:
            fy, cw = s.fly_y, D.COL_W * u
            if cw - 1 <= ux <= cw + D.FLY_W * u * ease_out(s.fly_t) + m and fy - m <= y <= fy + (D.FLY_H * u) + m:
                px = s.fly_img_x(g) + (D.FLY_W - 16) * u
                if px - 18 * u <= x <= px + 6 * u and fy + 3 * u <= y <= fy + 27 * u: return 'pin'
                return 'fly'
        if s.ga > .3 and ux <= D.GEAR_W * u + m and g['gt'] - m <= y <= g['gt'] + g['gh'] + m: return 'gear'
        if ux <= w + m and top - m <= y <= top + h + m:
            for i in range(g['n']):
                ry = top + (D.COL_PAD + i * D.ROW_H) * u
                if ry <= y < ry + D.ROW_H * u and ux <= D.COL_W * u + m: return f'ring:{i}'
            return 'col'
        return None

    # ---------- state ----------
    def start_open(s, now, g):
        s.e_from, s.ra_from, s.ga_from = s.e, list(s.ra), s.ga; s.phase, s.t0 = 'opening', now
    def start_close(s, now):
        s.e_from, s.ra_from, s.ga_from = s.e, list(s.ra), s.ga; s.phase, s.t0 = 'closing', now
        s.card = None; s.leave_at = None
    def reset(s):
        """Back to the closed tab at once (style switch, settings reloaded, drag)."""
        s.phase, s.e, s.ga = 'closed', 0.0, 0.0; s.ra = [0.0] * len(s.ra)
        s.card = None; s.pinned = False; s.pin_ring = None; s.fly_i, s.fly_t = None, 0.0; s.leave_at = None; s.key = None
    def data_changed(s): s.data_ver += 1; s.key = None

    def tick(s, x, y, away):
        """Called by rings.poll on the Tk thread. Returns the delay (ms) until the next call."""
        now = time.time(); dt = min(.03, max(0.0, now - s.last)); s.last = now
        if s.drag:
            if not (ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000): s.on_up()  # button-up lost (Alt+Tab, lock screen)
            else: s.drag_move(x, y); s.render(); return TICK_ANIM
        g = s.geo(); over = s.region(x, y, g)
        if over is None: s.hold_closed = False
        want = s.pinned or s.card is not None or (over is not None and not s.hold_closed and (s.h.st.get('hover_card', True) or s.phase != 'closed'))
        if want:
            s.leave_at = None
            if s.phase in ('closed', 'closing'): s.start_open(now, g)
        elif s.phase == 'open':
            if s.leave_at is None: s.leave_at = now
            elif now - s.leave_at >= GRACE_S: s.start_close(now)
        moving = s.advance(now, dt, g, over)
        s.render(g)
        if moving or s.phase in ('opening', 'closing') or s.leave_at is not None: return TICK_ANIM
        if s.phase == 'open': return TICK_OPEN
        return TICK_AWAY if away else TICK_CLOSED

    def advance(s, now, dt, g, over):
        n = g['n']; T = (now - s.t0) * 1000
        if tuple(g['ks']) != getattr(s, '_ks', None):  # services switched on/off: indices moved
            if getattr(s, '_ks', None) is not None: s.pin_ring = None; s.fly_i, s.fly_t = None, 0.0
            s._ks = tuple(g['ks'])
        if len(s.ra) != n: s.ra = (s.ra + [1.0 if s.phase == 'open' else 0.0] * n)[:n]
        rf = (s.ra_from + [0.0] * n)[:n]
        if s.phase == 'opening':
            s.e = s.e_from + (1 - s.e_from) * spring(min(1.0, T / OPEN_MS))
            s.ra = [max(rf[i], clamp01((T - RING_DELAY_MS - i * STAGGER_MS) / FADE_MS)) for i in range(n)]
            s.ga = max(s.ga_from, clamp01((T - RING_DELAY_MS - n * STAGGER_MS) / FADE_MS))
            if T >= max(OPEN_MS, RING_DELAY_MS + n * STAGGER_MS + FADE_MS): s.phase, s.e, s.ra, s.ga = 'open', 1.0, [1.0] * n, 1.0
        elif s.phase == 'closing':
            k = ease_in_out(T / CLOSE_MS); s.e = s.e_from * (1 - k); f = clamp01(1 - T / 110)
            s.ra = [a * f for a in rf]; s.ga = s.ga_from * clamp01(1 - T / 90)
            if T >= CLOSE_MS: s.phase, s.e, s.ra, s.ga = 'closed', 0.0, [0.0] * n, 0.0
        # flyout: follows the hovered ring; a pinned one stays when the mouse goes elsewhere on the widget
        tgt = None
        if s.phase in ('open', 'opening') and s.card is None:
            if over and over.startswith('ring:'):
                i = int(over[5:]); tgt = i if s.ra[i] > .6 else s.fly_i
            elif over in ('fly', 'pin'): tgt = s.fly_i
            elif s.pin_ring is not None and s.pin_ring < n: tgt = s.pin_ring
        if s.pin_ring is not None and s.pin_ring >= n: s.pin_ring = None
        moving = False
        if tgt is not None and tgt < n:
            ty = s.fly_target(g, tgt)
            if s.fly_i is None or s.fly_t <= 0: s.fly_y = ty
            s.fly_i = tgt
            if s.fly_t < 1: s.fly_t = min(1.0, s.fly_t + dt / FLY_IN_S); moving = True
            if abs(ty - s.fly_y) > .4: s.fly_y += (ty - s.fly_y) * (1 - math.exp(-dt / FLY_FOLLOW_S)); moving = True
            else: s.fly_y = ty
        elif s.fly_t > 0:
            s.fly_t = max(0.0, s.fly_t - dt / FLY_OUT_S); moving = True
            if s.fly_t <= 0: s.fly_i = None
        if s.card is not None and s.card['t'] < 1: s.card['t'] = min(1.0, s.card['t'] + dt / CARD_IN_S); moving = True
        return moving

    # ---------- drawing ----------
    def low_color(s):
        low = None
        for k in s.h.enabled():
            Ls = (s.h.data.get(k) or {}).get('layers') or []
            if Ls and Ls[0].get('left') is not None and Ls[0]['left'] < LOW_LEFT and (low is None or Ls[0]['left'] < low[0]): low = (Ls[0]['left'], k)
        return D.RING[low[1]] if low else D.WHITE
    def mode(s):
        st = s.h.st; return 'off' if not st.get('show_percent', True) else st.get('dot_percent', 'left')
    def tfrac(s, k):
        if not s.h.st.get('show_time_ring', True): return None
        Ls = (s.h.data.get(k) or {}).get('layers') or []
        tf = P.time_left_frac(Ls[0]) if Ls else None
        return None if tf is None else round(tf * 360) / 360

    def card_model(s, g):
        c = s.card; fa = s.h.fetched_at
        return dict(tab=c['tab'], draft=c['draft'], expand=c['expand'], keys=g['ks'], data=s.h.data, st=s.h.st,
                    best=s.h.best(), fetched_at=max(fa.values()) if fa else None)
    def card_place(s, g, cw, chh):
        u = g['u']; bottom = g['gt'] + g['gh']; top = bottom - chh
        top = max(g['wt'] + 8 * u, min(top, g['wb'] - 8 * u - chh)); return top

    def render(s, g=None):
        g = g or s.geo(); u = g['u']; n = g['n']; right = g['edge'] == 'right'
        w, top, h = s.shape(g); md = s.mode(); minute = int(time.time() // 60)
        fly_on = s.fly_i is not None and s.fly_t > 0 and s.fly_i < n
        c = s.card
        if c is not None and (c.get('img') is None or c.get('ver') != (s.data_ver, minute)):
            try: c['img'], c['hits'] = D.card(s.card_model(g), u)
            except Exception as e: s.log('dot card', repr(e)); s.card = c = None
            if c is not None: c['ver'] = (s.data_ver, minute); c['n'] = c.get('n', 0) + 1  # id() of a new image can repeat
        open_ = s.phase != 'closed'
        key = (g['ex'], g['edge'], round(g['tt'], 1), round(g['ct'], 1), round(u, 3), n, s.phase, round(s.e, 3),
               tuple(round(a, 2) for a in s.ra), round(s.ga, 2), s.h.st.get('show_time_ring', True), s.fly_i if fly_on else None, round(s.fly_t, 2) if fly_on else 0,
               round(s.fly_y, 1) if fly_on else 0, s.pin_ring, c.get('n') if c else None, round(c['t'], 2) if c else None,
               s.data_ver if open_ else s.low_color(), md, minute if open_ else 0)
        if key == s.key: return
        s.key = key
        # canvas extent (u grows away from the screen edge)
        ext = max(w, D.GEAR_W * u if s.ga > 0 else 0) + 2
        y0, y1 = top - D.FIL * u - 2, top + h + D.FIL * u + 2
        if s.ga > 0: y1 = max(y1, g['gt'] + g['gh'] + D.FIL * u + 2)
        reach = D.FLY_W * u * ease_out(s.fly_t) if fly_on else 0
        if fly_on: ext = max(ext, D.COL_W * u + reach + 2); y0 = min(y0, s.fly_y - D.FLY_FIL * u - 2); y1 = max(y1, s.fly_y + (D.FLY_H + D.FLY_FIL) * u + 2)
        if c is not None:
            cw, chh = c['img'].size; cu1 = (D.COL_W + D.CARD_GAP) * u; ctop = s.card_place(g, cw, chh)
            ext = max(ext, cu1 + cw + 2); y0 = min(y0, ctop - 2); y1 = max(y1, ctop + chh + 2)
        Wc = int(math.ceil(ext)); y0i = int(math.floor(y0)); Hc = int(math.ceil(y1)) - y0i
        X = np.arange(Wc, dtype=np.float32)[None, :] + .5; Yc = (np.arange(Hc, dtype=np.float32) + y0i + .5)[:, None]
        U = (Wc - X) if right else X
        alpha = np.zeros((Hc, Wc), np.float32)
        def add(fn, umax, ya, yb, mul=1.0):
            r0, r1 = max(0, int(ya) - y0i - 1), min(Hc, int(math.ceil(yb)) - y0i + 1)
            cm = min(Wc, int(math.ceil(umax)) + 2); cs = slice(Wc - cm, Wc) if right else slice(0, cm)
            if r1 <= r0 or cm <= 0: return
            a = fn(U[:, cs], Yc[r0:r1, :]) * mul
            alpha[r0:r1, cs] = np.maximum(alpha[r0:r1, cs], a)
        add(lambda Us, Ys: D.tab_cov(Us, Ys, w, top, h, D.FIL * u), w, top - D.FIL * u, top + h + D.FIL * u)
        if s.ga > 0:
            add(lambda Us, Ys: D.tab_cov(Us, Ys, D.GEAR_W * u, g['gt'], g['gh'], D.FIL * u), D.GEAR_W * u, g['gt'] - D.FIL * u, g['gt'] + g['gh'] + D.FIL * u, s.ga)
        if fly_on:
            fy = s.fly_y
            add(lambda Us, Ys: D.fly_cov(Us, Ys, D.COL_W * u, top, h, reach, fy, D.FLY_H * u, D.FLY_R * u, D.FLY_FIL * u),
                D.COL_W * u + reach, fy - D.FLY_FIL * u, fy + (D.FLY_H + D.FLY_FIL) * u)
        arr = np.zeros((Hc, Wc, 4), np.uint8); arr[..., 0], arr[..., 1], arr[..., 2] = D.BLACK; arr[..., 3] = (alpha * 255 + .5).astype(np.uint8)
        img = Image.fromarray(arr)
        def cx(ua, ub): return (Wc - ub) if right else ua          # canvas x of an item spanning u in [ua, ub]
        # closed dot
        if s.e < .35:
            dimg = D.dot_img(u, s.low_color()); uc = w / 2
            _put(img, dimg, cx(uc - dimg.width / 2, uc + dimg.width / 2), top + h / 2 - dimg.height / 2 - y0i, 1 - s.e / .35)
        # rings, staggered in, sliding 6 px from the edge side
        for i, k in enumerate(g['ks']):
            a = s.ra[i] if i < len(s.ra) else 0
            if a <= .003: continue
            try: cell = D.ring_cell(k, s.h.data.get(k), md, s.tfrac(k), u)
            except Exception as e: s.log('dot ring', k, repr(e)); continue
            sl = 6 * u * (1 - ease_out(a)); ua = w / 2 - cell.width / 2 - sl
            _put(img, cell, cx(ua, ua + cell.width), top + (D.COL_PAD + i * D.ROW_H) * u - y0i, a)
        if s.ga > 0:
            gi = D.gear_icon(u); uc = (D.GEAR_W - D.GEAR_H / 2) * u
            _put(img, gi, cx(uc - gi.width / 2, uc + gi.width / 2), g['gt'] + g['gh'] / 2 - gi.height / 2 - y0i, s.ga)
        if fly_on:
            k = g['ks'][s.fly_i]
            try: fc = D.fly_content(k, s.h.data.get(k), s.pin_ring == s.fly_i, s.h.best() == k, u)
            except Exception as e: s.log('dot fly', repr(e)); fc = None
            if fc is not None:
                vw = int(max(0, min(fc.width, reach - D.FLY_R * u * .3)))
                if vw > 0:
                    part = fc.crop((fc.width - vw, 0, fc.width, fc.height)) if right else fc.crop((0, 0, vw, fc.height))
                    _put(img, part, cx(D.COL_W * u, D.COL_W * u + vw), s.fly_y - y0i, clamp01((s.fly_t - .35) / .65))
        if c is not None:
            cw, chh = c['img'].size; cu1 = (D.COL_W + D.CARD_GAP) * u; ctop = s.card_place(g, cw, chh); t = ease_out(c['t'])
            sl = 8 * u * (1 - t); xx = cx(cu1, cu1 + cw) + (sl if right else -sl)
            _put(img, c['img'], xx, ctop - y0i, t)
            sx = (g['ex'] - Wc if right else g['ex']) + xx
            c['rect'] = (sx, ctop, sx + cw, ctop + chh); c['origin'] = (sx, ctop)
        s.push(img, (g['ex'] - Wc) if right else g['ex'], y0i)

    # ---------- input ----------
    def on_down(s, x, y):
        """Left button down on the widget window. -> 'drag' when it may start a move (rings.py captures the mouse)."""
        g = s.geo(); over = s.region(x, y, g)
        if over == 'card': s.card_click(x, y); return 'consumed'
        if over == 'pin':
            if s.pin_ring is not None and s.pin_ring == s.fly_i: s.pin_ring = None; s.pinned = False
            else: s.pin_ring = s.fly_i; s.pinned = True
            s.key = None; return 'consumed'
        if over == 'gear':
            if s.card is not None: s.card = None
            else: s.open_settings()
            return 'consumed'
        if over in ('tab', 'col') or (over or '').startswith('ring:'):
            s.drag = dict(start=(x, y), moved=False); return 'drag'
        return 'consumed'
    def drag_move(s, x, y):
        d = s.drag; x0, y0 = d['start']
        if not d['moved'] and abs(x - x0) + abs(y - y0) > 4: d['moved'] = True; s.reset()
        if d['moved']:
            (ml, mt, mr, mb), (wl, wt, wr, wb) = s.monitor(x, y)
            edge = 'right' if x > (ml + mr) / 2 else 'left'
            s.drag_pos = ((wr - 1) if edge == 'right' else (wl + 1), y, edge)
    def on_up(s):
        d = s.drag; s.drag = None
        if not d: return
        if d['moved'] and s.drag_pos:
            cxp, cy, edge = s.drag_pos; s.drag_pos = None
            s.h.st['pos'] = {'cx': int(cxp), 'cy': int(cy), 'edge': edge}; s.h.dock_saved(refetch=False); s.key = None
            return
        # a click on the tab / column: keep it open (pin) or let it close
        s.pinned = not s.pinned
        if s.pinned:
            s.hold_closed = False
            if s.phase in ('closed', 'closing'): s.start_open(time.time(), s.geo())
        else: s.pin_ring = None; s.hold_closed = True; s.start_close(time.time())
    def open_settings(s):
        """The black settings card (gear, Ctrl+Alt+U, tray, Start-menu shortcut)."""
        st = s.h.st; pos = st.get('pos') or {}
        draft = dict(style=st.get('style', 'rings'), hover_card=bool(st.get('hover_card', True)),
                     show='off' if not st.get('show_percent', True) else st.get('dot_percent', 'left'),
                     prov={k: bool(st['providers'].get(k, True)) for k in ('claude', 'codex', 'antigravity', 'higgsfield')},
                     size=st.get('size', 'M'), edge=pos.get('edge') if pos.get('edge') in ('left', 'right') else 'right',
                     refresh_seconds=st.get('refresh_seconds', 120))
        s.card = dict(tab='side', draft=draft, expand=set(), t=0.0, img=None)
        s.hold_closed = False
        if s.phase in ('closed', 'closing'): s.start_open(time.time(), s.geo())
    def card_click(s, x, y):
        c = s.card
        if not c or not c.get('origin'): return
        ox, oy = c['origin']; px, py = x - ox, y - oy
        act = next((a for (x0, y0, x1, y1), a in reversed(c.get('hits') or []) if x0 <= px <= x1 and y0 <= py <= y1), None)
        if not act: return
        kind = act[0]
        if kind == 'tab': c['tab'] = act[1]
        elif kind == 'close': s.card = None; return
        elif kind == 'set': c['draft'][act[1]] = act[2]
        elif kind == 'toggle':
            pv = c['draft']['prov']; pv[act[2]] = not pv.get(act[2], True)
            if not any(pv.values()): pv[act[2]] = True
        elif kind == 'expand':
            c['expand'] = c['expand'] ^ {act[1]}
        elif kind == 'save': return s.save_draft()
        c['img'] = None
    def save_draft(s):
        d = s.card['draft']; st = s.h.st; g = s.geo()
        st['style'] = d['style']; st['hover_card'] = d['hover_card']; st['show_percent'] = d['show'] != 'off'
        if d['show'] != 'off': st['dot_percent'] = d['show']
        st['providers'] = dict(d['prov']); st['size'] = d['size']; st['refresh_seconds'] = int(d['refresh_seconds'])
        pos = st.get('pos') or {}
        if pos.get('edge') != d['edge']:
            _, (wl, wt, wr, wb) = s.monitor(g['ex'], g['tt'])
            st['pos'] = {'cx': (wr - 1) if d['edge'] == 'right' else (wl + 1), 'cy': int(g['tt'] + g['th'] / 2), 'edge': d['edge']}
        s.card = None; s.key = None
        s.h.dock_saved(refetch=True)
