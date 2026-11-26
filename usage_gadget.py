# Usage gadget for Saif's HP: Claude + Codex tokens and time left. Reads local logs only.
import os, json, glob, time, datetime as dt, threading, tkinter as tk
HOME = os.path.expanduser('~')
CLAUDE_DIR = os.path.join(HOME, r'AppData\Local\Claude-Data')
CODEX_DIR = os.path.join(HOME, r'.codex\sessions')
CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
DEF = {"claude_week_reset_weekday": 4, "claude_week_reset_hour": 10, "refresh_seconds": 60, "x": None, "y": None}
def cfg():
    try: return {**DEF, **json.load(open(CFG, encoding='utf-8'))}
    except Exception: return dict(DEF)
def save_cfg(c):
    try: json.dump(c, open(CFG, 'w', encoding='utf-8'), indent=1)
    except Exception: pass
def ts(s):
    try: return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception: return None

cache = {}
def claude_events(path):
    size = os.path.getsize(path)
    old = cache.get(path)
    if old and old[0] == size: return old[1]
    ev = []
    try:
        for line in open(path, encoding='utf-8', errors='ignore'):
            if '"usage"' not in line: continue
            try: o = json.loads(line)
            except Exception: continue
            m = o.get('message')
            if not isinstance(m, dict) or not m.get('usage'): continue
            u = m['usage']; t = ts(o.get('timestamp') or '')
            if not t: continue
            fresh = (u.get('input_tokens') or 0) + (u.get('output_tokens') or 0) + (u.get('cache_creation_input_tokens') or 0)
            ev.append((t, fresh, u.get('cache_read_input_tokens') or 0))
    except Exception: pass
    cache[path] = (size, ev)
    return ev

def claude_stats(c):
    now = dt.datetime.now(dt.timezone.utc)
    cutoff = time.time() - 8 * 86400
    loc = dt.datetime.now().astimezone()
    days = (loc.weekday() - c['claude_week_reset_weekday']) % 7
    reset = (loc - dt.timedelta(days=days)).replace(hour=c['claude_week_reset_hour'], minute=0, second=0, microsecond=0)
    if reset > loc: reset -= dt.timedelta(days=7)
    next_reset = reset + dt.timedelta(days=7)
    evs = []
    for p in glob.glob(CLAUDE_DIR + r'\**\*.jsonl', recursive=True):
        try:
            if os.path.getmtime(p) < cutoff: continue
        except Exception: continue
        evs += claude_events(p)
    evs.sort()
    start = None
    for t, *_ in evs:
        if t < now - dt.timedelta(hours=10): continue
        if start is None or t >= start + dt.timedelta(hours=5): start = t
    win_end = start + dt.timedelta(hours=5) if start and start + dt.timedelta(hours=5) > now else None
    s5 = sum(f for t, f, r in evs if win_end and t >= start)
    sw = sum(f for t, f, r in evs if t >= reset)
    today0 = loc.replace(hour=0, minute=0, second=0, microsecond=0)
    sd = sum(f for t, f, r in evs if t >= today0)
    return dict(s5=s5, win_left=(win_end - now) if win_end else None, week=sw, today=sd, week_left=next_reset - loc)

def codex_stats():
    files = sorted(glob.glob(CODEX_DIR + r'\**\*.jsonl', recursive=True), key=lambda p: os.path.getmtime(p))[-6:]
    best = None
    for p in files:
        try:
            for line in open(p, encoding='utf-8', errors='ignore'):
                if 'rate_limits' not in line: continue
                try: o = json.loads(line)
                except Exception: continue
                rl = (o.get('payload') or {}).get('rate_limits')
                t = ts(o.get('timestamp') or '')
                if rl and t and (best is None or t > best[0]): best = (t, rl)
        except Exception: pass
    if not best: return None
    t, rl = best; p = rl.get('primary') or {}
    left = dt.datetime.fromtimestamp(p['resets_at']) - dt.datetime.now() if p.get('resets_at') else None
    cr = (rl.get('credits') or {}).get('balance')
    return dict(pct=p.get('used_percent'), left=left, credits=float(cr) if cr else None, seen=t)

def fmt_td(td):
    if td is None: return '—'
    s = int(td.total_seconds())
    if s <= 0: return 'هسه'
    d, s = divmod(s, 86400); h, s = divmod(s, 3600); m = s // 60
    return (f'{d}ي {h}س' if d else f'{h}س {m}د')
def M(n): return f'{n/1e6:.1f}M' if n >= 1e6 else f'{n/1e3:.0f}K'

class App:
    def __init__(s):
        s.c = cfg()
        r = s.r = tk.Tk(); r.overrideredirect(True); r.attributes('-topmost', True); r.attributes('-alpha', 0.93)
        r.configure(bg='#0a0a0b')
        W, H = 270, 172
        x = s.c['x'] if s.c['x'] is not None else r.winfo_screenwidth() - W - 18
        y = s.c['y'] if s.c['y'] is not None else r.winfo_screenheight() - H - 60
        r.geometry(f'{W}x{H}+{x}+{y}')
        f = ('Segoe UI', 10); fb = ('Segoe UI Semibold', 11)
        s.l = {}
        def row(key, title, color):
            fr = tk.Frame(r, bg='#0a0a0b'); fr.pack(fill='x', padx=12, pady=(6, 0))
            tk.Label(fr, text=title, fg=color, bg='#0a0a0b', font=fb).pack(anchor='e')
            s.l[key] = tk.Label(fr, text='…', fg='#f4efe6', bg='#0a0a0b', font=f, justify='right'); s.l[key].pack(anchor='e')
        row('claude', 'Claude', '#e8a87c'); row('codex', 'Codex (Jarvis)', '#7fd1b9')
        s.l['foot'] = tk.Label(r, text='', fg='#6f6a63', bg='#0a0a0b', font=('Segoe UI', 8)); s.l['foot'].pack(anchor='e', padx=12, pady=(4, 0))
        s.bind_all(r)
        s.refresh()
    def bind_all(s, w):
        w.bind('<ButtonPress-1>', s.start); w.bind('<B1-Motion>', s.drag); w.bind('<ButtonRelease-1>', s.stop)
        w.bind('<Double-Button-1>', lambda e: s.work_async()); w.bind('<Button-3>', lambda e: s.r.destroy())
        for ch in w.winfo_children(): s.bind_all(ch)
    def start(s, e): s.dx, s.dy = e.x_root - s.r.winfo_x(), e.y_root - s.r.winfo_y()
    def drag(s, e): s.r.geometry(f'+{e.x_root - s.dx}+{e.y_root - s.dy}')
    def stop(s, e): s.c['x'], s.c['y'] = s.r.winfo_x(), s.r.winfo_y(); save_cfg(s.c)
    def work_async(s): threading.Thread(target=s.work, daemon=True).start()
    def refresh(s):
        s.work_async()
        s.r.after(int(s.c['refresh_seconds']) * 1000, s.refresh)
    def work(s):
        try:
            c = claude_stats(s.c)
            ct = (f"آخر 5 ساعات: {M(c['s5'])} · ينتهي بعد {fmt_td(c['win_left'])}\n"
                  f"اليوم {M(c['today'])} · الأسبوع {M(c['week'])}\nالأسبوع يتجدد بعد {fmt_td(c['week_left'])}")
        except Exception as e: ct = 'خطأ: ' + str(e)[:40]
        try:
            x = codex_stats()
            if not x: xt = 'ماكو بيانات'
            else:
                left = x['left']; stale = False
                while left is not None and left.total_seconds() <= 0: left += dt.timedelta(days=7); stale = True
                pct = 'تجدد ✓ (0% تقريباً)' if stale else f"مستعمل {x['pct']:.0f}%"
                xt = (f"الأسبوع {pct} · يتجدد بعد {fmt_td(left)}" + (f"\nرصيد كريدت: {x['credits']:,.0f}" if x['credits'] is not None else '')
                      + f"\nآخر قراءة {x['seen'].astimezone().strftime('%d/%m %H:%M')}")
        except Exception as e: xt = 'خطأ: ' + str(e)[:40]
        foot = 'تحديث ' + dt.datetime.now().strftime('%H:%M') + ' · دبل كليك=تحديث · كليك يمين=إغلاق'
        s.r.after(0, lambda: (s.l['claude'].config(text=ct), s.l['codex'].config(text=xt), s.l['foot'].config(text=foot)))

if __name__ == '__main__':
    App().r.mainloop()
