# Liquid-glass usage rings v2 (11/12, Saif).
# One glass drop per service (Claude / Codex / Antigravity), each with layered inner rings for every limit.
# Hover a drop -> info card.  Drag it anywhere -> it snaps to edges and re-arranges itself:
#   left/right edge = vertical column, top/bottom edge = row, middle of the screen = triangle.
# Right-click -> settings menu.  Double-click -> refresh now.  Settings live in rings_settings.json.
import ctypes, os, sys, json, time, math, threading, traceback, queue, zlib, datetime as dt, tkinter as tk
from ctypes import wintypes as W
from PIL import Image
import numpy as np
import liquid, providers as P, card, dot

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, 'rings_settings.json')
LOG = os.path.join(HERE, 'rings.log')

def log(*a):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200_000: os.replace(LOG, LOG + '.old')
        with open(LOG, 'a', encoding='utf-8') as f: f.write(time.strftime('%d/%m %H:%M:%S ') + ' '.join(map(str, a)) + '\n')
    except Exception: pass

DEFAULTS = {
    "style": "rings",            # rings = liquid glass drops / dot = tiny white dot that opens one panel (iOS style)
    "size": "M",                 # S / M / L
    "layout": "auto",            # auto / horizontal / vertical / triangle
    "glass": "clear",            # clear / frost
    "providers": {"claude": True, "codex": True, "antigravity": True, "higgsfield": True},
    "show_percent": True,        # big % left in the middle of each drop
    "show_time_ring": True,      # thin white ring = time left in the week
    "hover_card": True,
    "locked": False,             # click-through; hold Ctrl to move it
    "pos": None,                 # {"cx":..,"cy":..,"edge":"top"|"left"|"right"|"bottom"|null}
    "refresh_seconds": 120,
    "subscriptions": [],
    "_help": "subscriptions: list of {service, name, price, currency, period, renews_day}. service = claude/codex/antigravity is shown in that card; any other service shows in every card 7 days before it renews. renews_day = day of month."
}
SIZES = {'S': 44, 'M': 58, 'L': 74}
MIN_SCALE = 0.62     # idle drop size, as a fraction of the full ring diameter
HOVER_EASE = 0.28    # per-tick step toward the grow/shrink target (~0.5s to settle at 60ms ticks)
# 20/12 speed pass (Saif: "slow and freezes"). Poll rates and how often the glass re-reads the screen behind it.
POLL_ACTIVE_MS = 60      # hovering / animating
POLL_IDLE_MS = 250       # nothing hovered, nothing moving
POLL_AWAY_MS = 700       # no keyboard/mouse input for AWAY_S
AWAY_S = 300             # 5 minutes without input = away
AWAY_REFRESH_S = 900     # while away, fetch usage at most every 15 minutes
BG_TTL_S = 2.0           # re-read the screen behind the drops at most this often (cheap: one small BitBlt)
TFRAC_STEPS = 360        # time-left ring/notch moves in 1-degree steps, so it does not force a redraw every tick
# 20/12 "dot" style (Saif, after an iOS-inspired reel): tiny white dot, panel grows out of it.
DOT_WIN = 30             # dot window size at 100% scaling (the dot itself is ~10 px; the rest is its shadow/glow)
ANIM_OPEN_S, ANIM_CLOSE_S, ANIM_MS = 0.22, 0.16, 15
PANEL_REUSE_S = 300      # a pre-drawn panel (and the glass behind it) is reused for up to 5 minutes
LOW_LEFT = 0.15          # a service under 15% left puts a coloured ring around the dot
WM_SHOW_MENU = 0x8000 + 2   # WM_APP + 2: "open settings" from `rings.py --settings` (Start-menu shortcut)
WM_HOTKEY, HOTKEY_ID = 0x0312, 1   # Ctrl+Alt+U opens settings from anywhere

def load_settings():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        u = json.load(open(SETTINGS, encoding='utf-8-sig'))
        for k, v in u.items():
            if isinstance(v, dict) and isinstance(s.get(k), dict): s[k].update(v)
            else: s[k] = v
    except FileNotFoundError: save_settings(s)
    except Exception as e: log('settings read error', e)
    return s

def save_settings(s):
    try:
        tmp = SETTINGS + '.tmp'; json.dump(s, open(tmp, 'w', encoding='utf-8'), indent=1); os.replace(tmp, SETTINGS)
    except Exception as e: log('settings save error', e)

# ---------------- Win32 ----------------
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try: ctypes.windll.user32.SetProcessDPIAware()
    except Exception: pass
u32, gdi, k32, shell32 = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.kernel32, ctypes.windll.shell32
k32.GetModuleHandleW.restype = W.HMODULE
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
u32.DefWindowProcW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]; u32.DefWindowProcW.restype = LRESULT
u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID]
u32.CreateWindowExW.restype = W.HWND
u32.LoadCursorW.argtypes = [W.HINSTANCE, ctypes.c_void_p]; u32.LoadCursorW.restype = W.HANDLE
u32.GetWindowLongW.argtypes = [W.HWND, ctypes.c_int]; u32.SetWindowLongW.argtypes = [W.HWND, ctypes.c_int, W.LONG]
u32.SetWindowPos.argtypes = [W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.UINT]
u32.UpdateLayeredWindow.argtypes = [W.HWND, W.HDC, ctypes.c_void_p, ctypes.c_void_p, W.HDC, ctypes.c_void_p, W.COLORREF, ctypes.c_void_p, W.DWORD]
u32.ShowWindow.argtypes = [W.HWND, ctypes.c_int]
u32.SetWindowDisplayAffinity.argtypes = [W.HWND, W.DWORD]
u32.SetCapture.argtypes = [W.HWND]
u32.MonitorFromPoint.argtypes = [W.POINT, W.DWORD]; u32.MonitorFromPoint.restype = W.HMONITOR
u32.GetMonitorInfoW.argtypes = [W.HMONITOR, ctypes.c_void_p]
u32.TrackPopupMenu.argtypes = [W.HMENU, W.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HWND, ctypes.c_void_p]
u32.AppendMenuW.argtypes = [W.HMENU, W.UINT, ctypes.c_size_t, W.LPCWSTR]
u32.CreatePopupMenu.restype = W.HMENU
u32.DestroyMenu.argtypes = [W.HMENU]
u32.SetForegroundWindow.argtypes = [W.HWND]; u32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u32.GetDC.restype = W.HDC; u32.ReleaseDC.argtypes = [W.HWND, W.HDC]
class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [('cbSize', W.UINT), ('dwTime', W.DWORD)]
def idle_seconds():
    """Seconds since the last keyboard/mouse input anywhere on this PC."""
    try:
        li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        if not u32.GetLastInputInfo(ctypes.byref(li)): return 0.0
        return ((k32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception: return 0.0
gdi.CreateCompatibleDC.argtypes = [W.HDC]; gdi.CreateCompatibleDC.restype = W.HDC
gdi.CreateDIBSection.argtypes = [W.HDC, ctypes.c_void_p, W.UINT, ctypes.c_void_p, W.HANDLE, W.DWORD]; gdi.CreateDIBSection.restype = W.HBITMAP
gdi.SelectObject.argtypes = [W.HDC, W.HGDIOBJ]; gdi.SelectObject.restype = W.HGDIOBJ
gdi.DeleteObject.argtypes = [W.HGDIOBJ]; gdi.DeleteDC.argtypes = [W.HDC]

SCALE = max(1.0, u32.GetDpiForSystem() / 96.0) if hasattr(u32, 'GetDpiForSystem') else 1.0
WS_EX = 0x80000 | 0x8 | 0x80 | 0x08000000           # layered | topmost | toolwindow | noactivate
WS_EX_TRANSPARENT = 0x20
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_MOUSEACTIVATE = 0x200, 0x201, 0x202, 0x203, 0x205, 0x21

# ---- tray "tool panel": always-reachable icon in the notification area, same menu as right-click a drop ----
WM_TRAYICON = 0x8000 + 1  # WM_APP + 1
NIM_ADD, NIM_DELETE = 0, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 0x1, 0x2, 0x4
IDI_APPLICATION = 32512

class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [('cbSize', W.DWORD), ('hWnd', W.HWND), ('uID', W.UINT), ('uFlags', W.UINT),
                ('uCallbackMessage', W.UINT), ('hIcon', W.HICON), ('szTip', ctypes.c_wchar * 128),
                ('dwState', W.DWORD), ('dwStateMask', W.DWORD), ('szInfo', ctypes.c_wchar * 256),
                ('uVersion', W.UINT), ('szInfoTitle', ctypes.c_wchar * 64), ('dwInfoFlags', W.DWORD),
                ('guidItem', ctypes.c_byte * 16), ('hBalloonIcon', W.HICON)]
shell32.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
u32.LoadIconW.argtypes = [W.HINSTANCE, ctypes.c_void_p]; u32.LoadIconW.restype = W.HICON

class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [('cbSize', W.UINT), ('style', W.UINT), ('lpfnWndProc', WNDPROC), ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int),
                ('hInstance', W.HINSTANCE), ('hIcon', W.HICON), ('hCursor', W.HANDLE), ('hbrBackground', W.HBRUSH),
                ('lpszMenuName', W.LPCWSTR), ('lpszClassName', W.LPCWSTR), ('hIconSm', W.HICON)]
class MONITORINFO(ctypes.Structure):
    _fields_ = [('cbSize', W.DWORD), ('rcMonitor', W.RECT), ('rcWork', W.RECT), ('dwFlags', W.DWORD)]
class BLEND(ctypes.Structure):
    _fields_ = [('op', ctypes.c_byte), ('flags', ctypes.c_byte), ('alpha', ctypes.c_byte), ('fmt', ctypes.c_byte)]
class BMIH(ctypes.Structure):
    _fields_ = [('biSize', W.DWORD), ('biWidth', ctypes.c_long), ('biHeight', ctypes.c_long), ('biPlanes', W.WORD),
                ('biBitCount', W.WORD), ('biCompression', W.DWORD), ('biSizeImage', W.DWORD),
                ('biXPelsPerMeter', ctypes.c_long), ('biYPelsPerMeter', ctypes.c_long), ('biClrUsed', W.DWORD), ('biClrImportant', W.DWORD)]

def push(hwnd, img, x, y, alpha=255):
    img = img.convert('RGBA'); w, h = img.size
    arr = np.asarray(img, dtype=np.uint16); al = arr[..., 3:4]
    rgb = (arr[..., :3] * al // 255).astype(np.uint8)
    data = np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], arr[..., 3].astype(np.uint8)])[::-1].tobytes()
    hdc_s = u32.GetDC(None); hdc = gdi.CreateCompatibleDC(hdc_s)
    bmi = BMIH(ctypes.sizeof(BMIH), w, h, 1, 32, 0, 0, 0, 0, 0, 0); bits = ctypes.c_void_p()
    hbmp = gdi.CreateDIBSection(hdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    ctypes.memmove(bits, data, len(data)); old = gdi.SelectObject(hdc, hbmp)
    src = W.POINT(0, 0); size = W.SIZE(w, h); dst = W.POINT(int(x), int(y)); bl = BLEND(0, 0, int(alpha), 1)
    u32.UpdateLayeredWindow(hwnd, hdc_s, ctypes.byref(dst), ctypes.byref(size), hdc, ctypes.byref(src), 0, ctypes.byref(bl), 2)
    gdi.SelectObject(hdc, old); gdi.DeleteObject(hbmp); gdi.DeleteDC(hdc); u32.ReleaseDC(None, hdc_s)

def cursor():
    pt = W.POINT(); u32.GetCursorPos(ctypes.byref(pt)); return pt.x, pt.y

def monitor(x, y):
    mi = MONITORINFO(); mi.cbSize = ctypes.sizeof(MONITORINFO)
    u32.GetMonitorInfoW(u32.MonitorFromPoint(W.POINT(int(x), int(y)), 2), ctypes.byref(mi))
    m, w = mi.rcMonitor, mi.rcWork
    return (m.left, m.top, m.right, m.bottom), (w.left, w.top, w.right, w.bottom)

ICON = os.path.join(HERE, 'rings.ico')
def tray_icon():
    """A recognisable tray icon (four coloured arcs on dark glass) instead of the blank Windows one."""
    try:
        if not os.path.exists(ICON):
            from PIL import ImageDraw
            im = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
            dr.ellipse((8, 8, 248, 248), fill=(24, 24, 32, 255))
            for i, k in enumerate(('claude', 'codex', 'antigravity', 'higgsfield')):
                r = 104 - i * 24; dr.arc((128 - r, 128 - r, 128 + r, 128 + r), -90, 200, fill=tuple(P.PALETTE[k][0]) + (255,), width=18)
            im.save(ICON, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (256, 256)])
        u32.LoadImageW.restype = W.HANDLE
        u32.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
        return u32.LoadImageW(None, ICON, 1, 0, 0, 0x10 | 0x40)  # IMAGE_ICON, LR_LOADFROMFILE | LR_DEFAULTSIZE
    except Exception: log('tray icon', traceback.format_exc()); return None

# ---------------- menu ids ----------------
MID = {}
def mid(name):
    if name not in MID: MID[name] = 100 + len(MID)
    return MID[name]

class Rings:
    def __init__(s):
        s.root = tk.Tk(); s.root.withdraw()
        s.st = load_settings(); s.st_mtime = os.path.getmtime(SETTINGS) if os.path.exists(SETTINGS) else 0
        liquid.MODE = s.st.get('glass', 'clear')
        s.data = {}; s.fetched = 0; s.hover = None; s.drag = None; s.tiles = []; s.frame = None
        s.cache = {}; s.card_shown = None; s.ctrl_unlock = False; s.scale = {}; s._moving = False
        # 20/12 speed: fetches run in worker threads and hand results back through this queue; only the Tk
        # thread touches Tk (calling root.after from a worker thread is not thread-safe and can hang Tk).
        s.q = queue.Queue(); s._fetching = set(); s._flock = threading.Lock(); s._bg = None; s._card_cache = {}; s._away = False; s.fetched_at = {}
        s.pstate = 'closed'; s.pimg = None; s.prect = None; s.panchor = None; s.anim = None; s.pinned = False
        s.fix_offscreen()
        hinst = k32.GetModuleHandleW(None)
        s._proc = WNDPROC(s.wndproc)
        wc = WNDCLASSEXW(); wc.cbSize = ctypes.sizeof(WNDCLASSEXW); wc.style = 0x8  # CS_DBLCLKS
        wc.lpfnWndProc = s._proc; wc.hInstance = hinst; wc.hCursor = u32.LoadCursorW(None, ctypes.c_void_p(32649))  # hand
        wc.lpszClassName = 'OctagonUsageRings2'
        u32.RegisterClassExW(ctypes.byref(wc))
        s.hwnd = u32.CreateWindowExW(WS_EX, 'OctagonUsageRings2', 'usage-rings', 0x80000000, 0, 0, 10, 10, None, None, hinst, None)
        s.card = u32.CreateWindowExW(WS_EX | WS_EX_TRANSPARENT, 'Static', 'usage-card', 0x80000000, 0, 0, 10, 10, None, None, hinst, None)
        for h in (s.hwnd, s.card):
            try: u32.SetWindowDisplayAffinity(h, 0x11)  # excluded from capture -> the glass refracts what is behind it
            except Exception: pass
        u32.ShowWindow(s.hwnd, 4)
        s.apply_lock(); s.add_tray()
        try:  # Ctrl+Alt+U = settings menu from anywhere (MOD_ALT|MOD_CONTROL|MOD_NOREPEAT)
            if not u32.RegisterHotKey(s.hwnd, HOTKEY_ID, 0x1 | 0x2 | 0x4000, 0x55): log('hotkey Ctrl+Alt+U is taken by another app')
        except Exception: log('hotkey', traceback.format_exc())
        s.render(); s.tick(); s.poll(); s.watch_settings()

    # ---------- tray tool panel ----------
    def add_tray(s):
        try:
            nid = NOTIFYICONDATAW(); nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            nid.hWnd = s.hwnd; nid.uID = 1; nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAYICON; nid.hIcon = tray_icon() or u32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))
            nid.szTip = 'Usage Rings - click for settings (or Ctrl+Alt+U)'
            shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)); s._tray = nid
        except Exception: log('tray add', traceback.format_exc())
    def fix_offscreen(s):
        """A position saved on a monitor that is gone (or dragged off the edge) left the drops half off-screen,
        too hard to right-click. Put them back at top-centre; every other setting is kept."""
        pos = s.st.get('pos') or {}
        if pos.get('cx') is None: return
        if not u32.MonitorFromPoint(W.POINT(int(pos['cx']), int(pos['cy'])), 0):  # MONITOR_DEFAULTTONULL
            log('saved position', pos, 'is off every screen -> top-centre'); s.st['pos'] = None; save_settings(s.st)
    def remove_tray(s):
        try:
            if getattr(s, '_tray', None): shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(s._tray))
        except Exception: pass

    # ---------- data ----------
    def enabled(s):
        return [k for k in ('claude', 'codex', 'antigravity', 'higgsfield') if s.st['providers'].get(k, True)]
    def tick(s):
        # 20/12 speed: while Saif is away from the PC, fetch at most every AWAY_REFRESH_S (poll() catches up
        # the moment he is back). Fetching itself always happens off the UI thread.
        if not (s._away and s.fetched and time.time() - s.fetched < AWAY_REFRESH_S): s.work()
        s.root.after(int(max(30, s.st.get('refresh_seconds', 120))) * 1000, s.tick)
    def work(s):
        """Start one background fetch per enabled service (each in its own thread, so a slow one, e.g. the
        Claude login refresh, never holds up the others). Never blocks the caller."""
        for k in s.enabled():
            with s._flock:
                if k in s._fetching: continue
                s._fetching.add(k)
            threading.Thread(target=s._fetch_one, args=(k,), daemon=True).start()
    def _fetch_one(s, k):
        try:
            try: r = P.FETCH[k]()
            except Exception as e: log('fetch', k, e); r = None
            s.q.put((k, r))
        finally:
            with s._flock: s._fetching.discard(k)
    def drain(s):
        """UI thread: take every finished fetch off the queue and apply them in one go."""
        out = {}
        try:
            while True:
                k, r = s.q.get_nowait(); out[k] = r
        except queue.Empty: pass
        if out: s.apply(out)
    def apply(s, out):
        # no cache wipe: per-drop keys notice changed data, so only the drops whose numbers changed redraw
        s.data.update(out); s.fetched = time.time(); s.fetched_at.update({k: s.fetched for k in out}); s._card_cache = {}; s.render()
        if s.dotmode():
            if s.pstate == 'open': s.build_panel(); s.panel_frame(1.0)
            elif s.pstate == 'closed':  # draw it now, while nobody is waiting, so the next hover opens instantly
                try: s.build_panel()
                except Exception: log('panel', traceback.format_exc())
        elif s.card_shown is not None: s.show_card(s.card_shown, force=True)

    # ---------- geometry ----------
    def diam(s): return int(SIZES.get(s.st.get('size', 'M'), 58) * SCALE)
    def layout_kind(s, cx, cy):
        lay = s.st.get('layout', 'auto'); n = len(s.enabled())
        if lay != 'auto': return lay if not (lay == 'triangle' and n != 3) else 'horizontal'
        edge = (s.st.get('pos') or {}).get('edge')
        if edge in ('left', 'right'): return 'vertical'
        if edge in ('top', 'bottom'): return 'horizontal'
        (ml, mt, mr, mb), _ = monitor(cx, cy); w, h = mr - ml, mb - mt
        if cx < ml + w * .12 or cx > mr - w * .12: return 'vertical'
        if cy < mt + h * .14 or cy > mb - h * .14: return 'horizontal'
        return 'triangle' if n == 3 else 'horizontal'
    def dotmode(s): return s.st.get('style', 'rings') == 'dot'
    def place(s):
        """-> tile size, gap, list of tile offsets, canvas W,H, window x,y, layout"""
        if s.dotmode(): return s.place_dot()
        d = s.diam(); Wt = int(d * 1.3); gap = int(d * .08); n = max(1, len(s.enabled()))
        pos = s.st.get('pos') or {}
        if pos.get('cx') is None:
            (ml, mt, mr, mb), _ = monitor(0, 0); pos = {'cx': (ml + mr) // 2, 'cy': mt, 'edge': 'top'}; s.st['pos'] = pos
        cx, cy = pos['cx'], pos['cy']; kind = s.layout_kind(cx, cy); step = Wt + gap
        if kind == 'vertical': offs = [(0, i * step) for i in range(n)]
        elif kind == 'triangle' and n == 3:
            hh = int(step * .87); offs = [(step // 2, 0), (0, hh), (step, hh)]
        else: offs = [(i * step, 0) for i in range(n)]
        Wc = max(o[0] for o in offs) + Wt; Hc = max(o[1] for o in offs) + Wt
        (ml, mt, mr, mb), _ = monitor(cx, cy)
        x, y = int(cx - Wc / 2), int(cy - Hc / 2); edge = pos.get('edge'); inset = int(Wt * .12)
        if edge == 'top': y = mt - inset
        elif edge == 'bottom': y = mb - Hc + inset
        elif edge == 'left': x = ml - inset
        elif edge == 'right': x = mr - Wc + inset
        x = max(ml - inset, min(x, mr - Wc + inset)); y = max(mt - inset, min(y, mb - Hc + inset))
        return d, Wt, offs, Wc, Hc, x, y, kind

    def place_dot(s):
        Wt = int(DOT_WIN * SCALE); pos = s.st.get('pos') or {}
        if pos.get('cx') is None:
            (ml, mt, mr, mb), _ = monitor(0, 0); pos = {'cx': (ml + mr) // 2, 'cy': mt, 'edge': 'top'}; s.st['pos'] = pos
        cx, cy = pos['cx'], pos['cy']; (ml, mt, mr, mb), _ = monitor(cx, cy); edge = pos.get('edge'); inset = int(Wt * .1)
        x, y = int(cx - Wt / 2), int(cy - Wt / 2)
        if edge == 'top': y = mt - inset
        elif edge == 'bottom': y = mb - Wt + inset
        elif edge == 'left': x = ml - inset
        elif edge == 'right': x = mr - Wt + inset
        x = max(ml - inset, min(x, mr - Wt + inset)); y = max(mt - inset, min(y, mb - Wt + inset))
        return Wt, Wt, [(0, 0)], Wt, Wt, x, y, 'dot'

    # ---------- drawing ----------
    def spec(s, k):
        p = s.data.get(k)
        if not p: return dict(layers=[(None, P.PALETTE[k][0])], tfrac=None, center='…' if not s.fetched else '—', sub=P.NAMES[k], grey=True)
        Ls = p['layers'][:4]
        layers = [(L['left'], L['color']) for L in Ls] or [(None, p['color'])]
        main = Ls[0] if Ls else None
        tf = P.time_left_frac(main) if (main and s.st.get('show_time_ring', True)) else None
        if tf is not None: tf = round(tf * TFRAC_STEPS) / TFRAC_STEPS  # 20/12 speed: raw float changed every tick -> endless full redraws
        center = '' if not s.st.get('show_percent', True) else ('—' if not main or main['left'] is None else f"{main['left'] * 100:.0f}")
        grey = bool(p.get('stale')) or (main is None)
        return dict(layers=layers, tfrac=tf, center=center, sub=P.NAMES[k], grey=grey)
    def best(s):
        idx = {k: P.balance_index(s.data[k]) for k in ('claude', 'codex') if s.data.get(k) and k in s.enabled()}
        idx = {k: v for k, v in idx.items() if v is not None}
        return max(idx, key=idx.get) if len(idx) >= 2 else None
    def step_scale(s, ks):
        """Ease each drop's size toward MIN_SCALE (idle) or 1.0 (hovered). Returns True while still moving."""
        moving = False
        for i, k in enumerate(ks):
            cur = s.scale.get(k, MIN_SCALE); target = 1.0 if s.hover == i else MIN_SCALE
            nxt = cur + (target - cur) * HOVER_EASE
            if abs(target - nxt) < 0.004: nxt = target
            elif abs(target - nxt) > 1e-6: moving = True
            s.scale[k] = nxt
        return moving
    def render(s):
        if s.drag: return
        if s.dotmode(): return s.render_dot()
        d, Wt, offs, Wc, Hc, x, y, kind = s.place(); ks = s.enabled(); b = s.best()
        # 20/12 perf: step_scale's return tells poll() whether an easing animation is still running, so it
        # can slow its own tick rate down at idle instead of always polling (and redrawing) at 60ms forever.
        s._moving = s.step_scale(ks)
        # 20/12 perf: per-tile key, no json.dumps (that ran on every 60ms tick forever, for every provider,
        # just to memo-compare). Hashable tuples compare exactly as well and cost nothing to build.
        specs = {k: s.spec(k) for k in ks}
        bg = s.backdrop(x, y, Wc, Hc)
        bgs = [bg.crop((ox, oy, ox + Wt, oy + Wt)) for ox, oy in offs[:len(ks)]]
        tile_keys = [(offs[i], max(18, round(d * s.scale.get(k, MIN_SCALE))), tuple(specs[k]['layers']), specs[k]['tfrac'],
                      specs[k]['center'], specs[k]['sub'], specs[k]['grey'], s.hover == i, b == k, liquid.MODE,
                      zlib.crc32(bgs[i].tobytes())) for i, k in enumerate(ks)]
        key = (d, Wt, x, y, tuple(tile_keys))
        if s.cache.get('key') == key: return
        canvas = Image.new('RGBA', (Wc, Hc), (0, 0, 0, 0)); s.tiles = []
        tcache = s.cache.get('tiles') or {}; new_tcache = {}
        for i, k in enumerate(ks):
            ox, oy = offs[i]; sp = specs[k]; di = max(18, round(d * s.scale.get(k, MIN_SCALE))); tkey = tile_keys[i]
            cached = tcache.get(i); t = None
            if cached is not None and cached[0] == tkey:
                t = cached[1]  # this drop's own state is unchanged since last frame -> skip the screen-grab + lens + blur + resize entirely
            else:
                try:
                    t = liquid.rings_tile((x + ox, y + oy, x + ox + Wt, y + oy + Wt), di, sp['layers'], sp['tfrac'], sp['center'], sp['sub'],
                                          hot=(s.hover == i), grey=sp['grey'], badge=(b == k), bg=bgs[i])
                except Exception: log('tile', traceback.format_exc())
            if t is not None:
                canvas.alpha_composite(t, (ox, oy)); new_tcache[i] = (tkey, t)
            s.tiles.append((x + ox + Wt / 2, y + oy + Wt / 2, Wt / 2, k))  # generous hit box = full cell, so a minimized drop is still easy to hover
        push(s.hwnd, canvas, x, y); s.frame = (x, y, Wc, Hc, kind); s.cache = {'key': key, 'tiles': new_tcache}

    def low_color(s):
        """Colour of the service with the least left, if any is under LOW_LEFT (ring around the dot)."""
        low = None
        for k in s.enabled():
            p = s.data.get(k); L = (p or {}).get('layers') or []
            if L and L[0].get('left') is not None and L[0]['left'] < LOW_LEFT and (low is None or L[0]['left'] < low[0]): low = (L[0]['left'], k)
        return tuple(P.PALETTE[low[1]][0]) if low else None
    def render_dot(s):
        Wt, _, _, Wc, Hc, x, y, kind = s.place(); hot = s.hover == 0 or s.pstate in ('opening', 'open')
        halo = s.low_color(); key = ('dot', x, y, Wt, hot, halo)
        s.tiles = [(x + Wt / 2, y + Wt / 2, Wt * .62, 'dot')]; s.frame = (x, y, Wc, Hc, kind); s._moving = False
        if s.cache.get('key') == key: return
        push(s.hwnd, dot.dot_image(Wt, SCALE, hot, halo), x, y); s.cache = {'key': key}

    # ---------- dot panel: grows out of the dot ----------
    def build_panel(s, reuse=False):
        """Place and draw the panel. reuse=True keeps an image drawn in the last PANEL_REUSE_S for the same data and
        place (it is pre-drawn when new data lands, so hovering the dot opens it at once)."""
        ks = s.enabled(); x, y, Wc, Hc, kind = s.frame; cx, cy = x + Wc / 2, y + Hc / 2
        ft = max(s.fetched_at.values()) if s.fetched_at else None
        pkey = (tuple(ks), ft, s.best(), x, y, int(time.time() // 60), s.st.get('style'))
        if reuse and s.pimg is not None and getattr(s, '_pkey', None) == pkey and time.time() - getattr(s, '_pt', 0) < PANEL_REUSE_S: return
        pw, ph = dot.panel_size({k: s.data.get(k) for k in ks}, ks, SCALE)
        (ml, mt, mr, mb), (wl, wt, wr, wb) = monitor(cx, cy); gap = int(4 * SCALE); edge = (s.st.get('pos') or {}).get('edge')
        side = edge in ('left', 'right') or (edge is None and (cx < ml + (mr - ml) * .2 or cx > mr - (mr - ml) * .2))
        if side: px = x + Wc + gap if cx < (ml + mr) / 2 else x - pw - gap; py = cy - 40 * SCALE
        else: px = cx - pw / 2; py = y + Hc + gap if cy < (mt + mb) / 2 else y - ph - gap
        px = int(max(wl, min(px, wr - pw))); py = int(max(wt, min(py, wb - ph)))
        bg = liquid.grab((px, py, px + pw, py + ph))
        s.pimg = dot.panel({k: s.data.get(k) for k in ks}, ks, s.st, SCALE, bg=bg, best=s.best(), fetched_at=ft)
        s.prect = (px, py, s.pimg.width, s.pimg.height); s.panchor = (cx, cy); s._pkey = pkey; s._pt = time.time()
    def open_panel(s):
        if s.pstate in ('open', 'opening'): return
        try: s.build_panel(reuse=True)
        except Exception: log('panel', traceback.format_exc()); return
        s.pstate = 'opening'; s.anim = time.time(); s.panel_frame(0.0); u32.ShowWindow(s.card, 4)
    def close_panel(s, now=False):
        if s.pstate in ('closed', 'closing'): return
        if now or s.pimg is None:
            u32.ShowWindow(s.card, 0); s.pstate = 'closed'; s.anim = None; return
        s.pstate = 'closing'; s.anim = time.time()
    def panel_frame(s, prog):
        """Draw the panel at prog 0..1: scaled from the dot's corner and faded in (iOS-like spring-out)."""
        if s.pimg is None: return
        px, py, pw, ph = s.prect; ax, ay = s.panchor; k = .55 + .45 * prog
        if prog >= .999: img, nx, ny = s.pimg, px, py
        else:
            img = s.pimg.resize((max(1, int(pw * k)), max(1, int(ph * k))), Image.BILINEAR)
            nx, ny = int(ax + (px - ax) * k), int(ay + (py - ay) * k)
        push(s.card, img, nx, ny, alpha=255 * max(0.0, min(1.0, prog)))
    def step_anim(s):
        if s.anim is None: return
        dur = ANIM_OPEN_S if s.pstate == 'opening' else ANIM_CLOSE_S
        t = min(1.0, (time.time() - s.anim) / dur); e = 1 - (1 - t) ** 3
        if s.pstate == 'opening':
            s.panel_frame(e)
            if t >= 1: s.pstate = 'open'; s.anim = None
        elif s.pstate == 'closing':
            s.panel_frame(1 - e)
            if t >= 1: u32.ShowWindow(s.card, 0); s.pstate = 'closed'; s.anim = None
    def over_panel(s, x, y):
        if s.pstate not in ('open', 'opening') or not s.prect: return False
        px, py, pw, ph = s.prect; mg = 12 * SCALE
        return px - mg <= x <= px + pw + mg and py - mg <= y <= py + ph + mg

    def backdrop(s, x, y, Wc, Hc):
        """What is on screen behind the whole widget: one small BitBlt, re-read at most every BG_TTL_S
        (or at once if the widget moved/resized). Each drop crops its own square out of it."""
        rect = (x, y, Wc, Hc); now = time.time()
        if s._bg is None or s._bg[0] != rect or now - s._bg[2] >= BG_TTL_S:
            s._bg = (rect, liquid.grab((x, y, x + Wc, y + Hc)), now)
        return s._bg[1]

    # ---------- hover card ----------
    def show_card(s, i, force=False):
        if s.dotmode(): return s.open_panel() if i is not None else None
        if not s.st.get('hover_card', True) or i is None or i >= len(s.tiles): return s.hide_card()
        if s.card_shown == i and not force: return
        cx, cy, r, k = s.tiles[i]; p = s.data.get(k)
        if not p: p = dict(P._blank(k), error='loading…' if not s.fetched else 'no data')
        ft = s.fetched_at.get(k)  # per service: one slow service must not make another's card look newer than it is
        p = dict(p, age=(p.get('age') or 0) + (time.time() - ft if ft else 0))
        bst = (s.best() == k); ckey = (k, ft, bst, int(p.get('age') or 0) // 60)
        im = s._card_cache.get(ckey)  # 20/12 speed: same service + same data + same minute -> reuse the drawn card
        if im is None:
            try: im = card.render(p, s.st, SCALE, best=bst)
            except Exception: log('card', traceback.format_exc()); return
            if len(s._card_cache) > 8: s._card_cache = {}
            s._card_cache[ckey] = im
        cw, ch = im.size; x, y, Wc, Hc, kind = s.frame
        (ml, mt, mr, mb), (wl, wt, wr, wb) = monitor(cx, cy); gap = int(10 * SCALE)
        edge = (s.st.get('pos') or {}).get('edge')
        if kind == 'vertical' or edge in ('left', 'right'):
            px = x + Wc + gap if cx < (ml + mr) / 2 else x - cw - gap; py = cy - ch / 2
        elif edge == 'bottom' or cy > (mt + mb) / 2:
            px = cx - cw / 2; py = y - ch - gap
        else:
            px = cx - cw / 2; py = y + Hc + gap
        px = max(wl + 4, min(px, wr - cw - 4)); py = max(wt + 4, min(py, wb - ch - 4))
        push(s.card, im, px, py); u32.ShowWindow(s.card, 4); s.card_shown = i
    def hide_card(s):
        if s.dotmode(): return s.close_panel(now=True)
        if s.card_shown is not None: u32.ShowWindow(s.card, 0); s.card_shown = None

    # ---------- input ----------
    def apply_lock(s):
        ex = u32.GetWindowLongW(s.hwnd, -20)
        want = s.st.get('locked') and not s.ctrl_unlock
        ex = (ex | WS_EX_TRANSPARENT) if want else (ex & ~WS_EX_TRANSPARENT)
        u32.SetWindowLongW(s.hwnd, -20, ex)
    def hit(s, x, y):
        for i, (cx, cy, r, k) in enumerate(s.tiles):
            if (x - cx) ** 2 + (y - cy) ** 2 <= (r * 1.08) ** 2: return i
        return None
    def poll(s):
        delay = POLL_ACTIVE_MS
        try:
            s.drain()
            away = idle_seconds() >= AWAY_S
            if s._away and not away and (not s.fetched or time.time() - s.fetched >= s.st.get('refresh_seconds', 120)):
                s.work()  # back at the PC after a long break -> catch up now instead of waiting for the next tick
            s._away = away
            x, y = cursor()
            if s.drag:
                dx0, dy0, wx, wy = s.drag['start']
                nx, ny = wx + x - dx0, wy + y - dy0
                if abs(x - dx0) + abs(y - dy0) > 3:
                    if not s.drag['moved'] and s.dotmode(): s.pinned = False; s.close_panel(now=True)
                    s.drag['moved'] = True
                u32.SetWindowPos(s.hwnd, None, int(nx), int(ny), 0, 0, 0x1 | 0x4 | 0x10)
                s.drag['now'] = (nx, ny)
            elif s.dotmode():
                h = s.hit(x, y)
                if h != s.hover: s.hover = h
                # open while hovering the dot (if "info card on hover" is on) or after a click; stay open while
                # the mouse is on the panel itself; close a moment after it leaves both.
                want = s.pinned or (h is not None and s.st.get('hover_card', True)) or (s.pstate != 'closed' and s.over_panel(x, y))
                if want and s.pstate in ('closed', 'closing'): s.pstate = 'closed'; s.open_panel()
                elif not want and s.pstate in ('open', 'opening'): s.close_panel()
                s.step_anim(); s.render()
                if s.pstate == 'closed' and not away and getattr(s, '_pmin', None) != int(time.time() // 60):
                    s._pmin = int(time.time() // 60)  # keep a fresh panel ready (its clock and "updated" are per minute)
                    try: s.build_panel(reuse=True)
                    except Exception: log('panel', traceback.format_exc())
                if s.st.get('locked'):
                    ctrl = bool(u32.GetAsyncKeyState(0x11) & 0x8000) and h is not None
                    if ctrl != s.ctrl_unlock: s.ctrl_unlock = ctrl; s.apply_lock()
                if s.anim is not None: delay = ANIM_MS
                elif h is None and s.pstate == 'closed': delay = POLL_AWAY_MS if away else POLL_IDLE_MS
            else:
                h = s.hit(x, y)
                if h != s.hover:
                    s.hover = h
                    if h is None: s.hide_card()
                    else: s.show_card(h)
                s.render()  # cheap no-op once settled, drives the grow/shrink animation while easing
                if s.st.get('locked'):
                    ctrl = bool(u32.GetAsyncKeyState(0x11) & 0x8000) and h is not None
                    if ctrl != s.ctrl_unlock: s.ctrl_unlock = ctrl; s.apply_lock()
                # 20/12 perf: nothing hovered and no easing animation running -> back off to a slow idle
                # tick. This is most of the day; at 60ms it was waking up and re-checking ~16x/sec forever
                # for no visual change, which is the other half of what made the gadget feel heavy over time.
                if h is None and not s._moving: delay = POLL_AWAY_MS if away else POLL_IDLE_MS
        except Exception: log('poll', traceback.format_exc())
        s.root.after(delay, s.poll)
    def end_drag(s):
        dr = s.drag; s.drag = None
        if dr and not dr.get('moved') and s.dotmode():  # a click on the dot pins the panel open / closes it
            s.pinned = not s.pinned
            if s.pinned: s.pstate = 'closed' if s.pstate == 'closing' else s.pstate; s.open_panel()
            else: s.close_panel()
            return
        if not dr or not dr.get('moved'): return
        nx, ny = dr['now']; x, y, Wc, Hc, kind = s.frame
        cx, cy = nx + Wc / 2, ny + Hc / 2
        (ml, mt, mr, mb), _ = monitor(cx, cy); snap = int(40 * SCALE); edge = None
        dists = {'top': ny - mt, 'bottom': mb - (ny + Hc), 'left': nx - ml, 'right': mr - (nx + Wc)}
        e, dv = min(dists.items(), key=lambda t: t[1])
        if dv < snap: edge = e
        s.st['pos'] = {'cx': int(cx), 'cy': int(cy), 'edge': edge}; save_settings(s.st); s.st_mtime = os.path.getmtime(SETTINGS)
        s.cache = {}; s.render()
    def wndproc(s, hwnd, msg, wp, lp):
        try:
            if msg == WM_MOUSEACTIVATE: return 3  # MA_NOACTIVATE
            if msg == WM_LBUTTONDOWN:
                x, y = cursor(); fx, fy = s.frame[0], s.frame[1]
                s.drag = {'start': (x, y, fx, fy), 'now': (fx, fy), 'moved': False}
                if not s.dotmode(): s.hide_card()
                u32.SetCapture(hwnd); return 0
            if msg == WM_LBUTTONUP:
                u32.ReleaseCapture(); s.end_drag(); return 0
            if msg == WM_LBUTTONDBLCLK:
                log('double-click: refresh'); s.refresh_now(); return 0
            if msg == WM_RBUTTONUP:
                s.hide_card(); s.root.after(1, s.menu); return 0
            if msg == WM_TRAYICON and (lp & 0xFFFF) in (WM_LBUTTONUP, WM_RBUTTONUP, WM_LBUTTONDBLCLK):
                s.hide_card(); s.root.after(1, s.menu); return 0
            if (msg == WM_HOTKEY and wp == HOTKEY_ID) or msg == WM_SHOW_MENU:
                s.pinned = False; s.hide_card(); s.root.after(1, s.menu); return 0
        except Exception: log('wndproc', traceback.format_exc())
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    # ---------- settings menu ----------
    def menu(s):
        st = s.st; MF_STRING, MF_POPUP, MF_SEP, MF_CHECKED, MF_GRAY = 0, 0x10, 0x800, 0x8, 0x1
        def chk(v): return MF_CHECKED if v else 0
        m = u32.CreatePopupMenu(); subs = []
        def sub(title, items):
            h = u32.CreatePopupMenu(); subs.append(h)
            for name, label, on in items: u32.AppendMenuW(h, MF_STRING | chk(on), mid(name), label)
            u32.AppendMenuW(m, MF_POPUP, h, title)
        u32.AppendMenuW(m, MF_STRING | MF_GRAY, mid('title'), 'Usage Rings  ·  settings  (Ctrl+Alt+U)')
        u32.AppendMenuW(m, MF_SEP, 0, None)
        sub('Style', [(f'style:{z}', lab, st.get('style', 'rings') == z) for z, lab in
                      (('rings', 'Liquid glass rings'), ('dot', 'Dot  ·  hover or click it to open one panel'))])
        sub('Rings to show', [(f'prov:{k}', P.NAMES[k], st['providers'].get(k, True)) for k in ('claude', 'codex', 'antigravity', 'higgsfield')])
        sub('Size', [(f'size:{z}', lab, st.get('size') == z) for z, lab in (('S', 'Small'), ('M', 'Medium'), ('L', 'Large'))])
        sub('Arrange', [(f'layout:{z}', lab, st.get('layout', 'auto') == z) for z, lab in
                        (('auto', 'Auto (by screen position)'), ('horizontal', 'Row'), ('vertical', 'Column'), ('triangle', 'Triangle'))])
        sub('Glass', [(f'glass:{z}', lab, st.get('glass', 'clear') == z) for z, lab in (('clear', 'Clear'), ('frost', 'Frosted'))])
        sub('Refresh every', [(f'ref:{v}', lab, st.get('refresh_seconds') == v) for v, lab in ((60, '1 minute'), (120, '2 minutes'), (300, '5 minutes'), (900, '15 minutes'))])
        u32.AppendMenuW(m, MF_SEP, 0, None)
        for name, label in (('show_percent', 'Show % left inside rings'), ('show_time_ring', 'Show time-left ring and pace mark'),
                            ('hover_card', 'Show info card on hover'), ('locked', 'Lock: clicks pass through (hold Ctrl to move)')):
            u32.AppendMenuW(m, MF_STRING | chk(st.get(name)), mid('t:' + name), label)
        u32.AppendMenuW(m, MF_SEP, 0, None)
        u32.AppendMenuW(m, MF_STRING, mid('refresh'), 'Refresh now\tdouble-click')
        u32.AppendMenuW(m, MF_STRING, mid('home'), 'Move back to top-centre')
        u32.AppendMenuW(m, MF_STRING, mid('edit'), 'Subscriptions and settings file…')
        u32.AppendMenuW(m, MF_STRING, mid('folder'), 'Open folder')
        u32.AppendMenuW(m, MF_SEP, 0, None)
        u32.AppendMenuW(m, MF_STRING, mid('quit'), 'Quit')
        x, y = cursor(); u32.SetForegroundWindow(s.hwnd)
        cmd = u32.TrackPopupMenu(m, 0x100 | 0x2 | 0x80, x, y, 0, s.hwnd, None)  # RETURNCMD | RIGHTBUTTON | NONOTIFY
        u32.PostMessageW(s.hwnd, 0, 0, 0)
        for h in subs: u32.DestroyMenu(h)
        u32.DestroyMenu(m)
        name = next((n for n, i in MID.items() if i == cmd), None)
        if name: s.do(name)
    def do(s, name):
        st = s.st; k, _, v = name.partition(':')
        if k == 'prov':
            st['providers'][v] = not st['providers'].get(v, True)
            if not any(st['providers'].values()): st['providers'][v] = True
            if st['providers'][v]: s.work()
        elif k == 'style': s.pinned = False; s.close_panel(now=True); st['style'] = v
        elif k == 'size': st['size'] = v
        elif k == 'layout': st['layout'] = v
        elif k == 'glass': st['glass'] = v; liquid.MODE = v
        elif k == 'ref': st['refresh_seconds'] = int(v)
        elif k == 't': st[v] = not st.get(v); s.ctrl_unlock = False; s.apply_lock()
        elif name == 'refresh': return s.refresh_now()
        elif name == 'home': (ml, mt, mr, mb), _ = monitor(*cursor()); st['pos'] = {'cx': (ml + mr) // 2, 'cy': mt, 'edge': 'top'}
        elif name == 'edit': save_settings(st); os.startfile(SETTINGS); return
        elif name == 'folder': os.startfile(HERE); return
        elif name == 'quit':
            s.remove_tray()
            try: u32.UnregisterHotKey(s.hwnd, HOTKEY_ID)
            except Exception: pass
            u32.ShowWindow(s.hwnd, 0); u32.ShowWindow(s.card, 0); s.root.destroy(); return
        else: return
        save_settings(st); s.st_mtime = os.path.getmtime(SETTINGS); s.cache = {}; s.hover = None; s.render()
    def refresh_now(s):
        try: s.work()  # starts background fetches; returns at once
        except Exception: pass
    def watch_settings(s):
        try:
            mt = os.path.getmtime(SETTINGS)
            if mt != s.st_mtime:
                s.st_mtime = mt; s.pinned = False; s.close_panel(now=True)
                s.st = load_settings(); liquid.MODE = s.st.get('glass', 'clear'); s.apply_lock(); s.cache = {}; s.render()
        except Exception: pass
        s.root.after(2000, s.watch_settings)

if __name__ == '__main__':
    # only one copy may run (two copies fought over the window)
    _mtx = k32.CreateMutexW(None, False, 'Local\\OctagonUsageRings')
    if k32.GetLastError() == 183:
        if '--settings' in sys.argv:  # Start-menu "Usage Rings Settings": ask the running copy to open its menu
            u32.FindWindowW.restype = W.HWND; hw = u32.FindWindowW('OctagonUsageRings2', None)
            if hw:
                try: u32.AllowSetForegroundWindow(0xFFFFFFFF)  # ASFW_ANY: let the widget bring its menu to the front
                except Exception: pass
                u32.PostMessageW(hw, WM_SHOW_MENU, 0, 0)
        raise SystemExit
    # 20/12: pythonw has no console, so a hard crash (Python fatal error / Tcl panic -> abort) left no trace.
    # faulthandler writes the stack of every thread to rings_fault.log when that happens.
    try:
        import faulthandler
        _fault = open(os.path.join(HERE, 'rings_fault.log'), 'a', encoding='utf-8')
        _fault.write(time.strftime('--- start %d/%m %H:%M:%S pid ') + str(os.getpid()) + ' ' + sys.executable + '\n'); _fault.flush()
        faulthandler.enable(_fault, all_threads=True)
    except Exception: pass
    try:
        app = Rings()
        if '--settings' in sys.argv: app.root.after(1500, app.menu)  # was not running: start, then show settings
        app.root.mainloop()
    except Exception: log('fatal', traceback.format_exc()); raise
