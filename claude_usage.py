# Official Claude subscription usage (same source as Claude Code /usage). Token never leaves this PC.
import os, json, time, subprocess, urllib.request, urllib.error, datetime as dt
CRED = os.path.expanduser(r'~\.claude\.credentials.json')
CLI = os.path.expanduser(r'~\.local\bin\claude.exe')
_last_refresh = 0
def _get():
    tok = json.load(open(CRED, encoding='utf-8'))['claudeAiOauth']['accessToken']
    req = urllib.request.Request('https://api.anthropic.com/api/oauth/usage', headers={
        'Authorization': 'Bearer ' + tok, 'anthropic-beta': 'oauth-2025-04-20', 'User-Agent': 'claude-code/2.0'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode('utf-8'))
def _refresh():
    # Claude Code renews its own login token when it runs; a one-word Haiku call is enough.
    global _last_refresh
    if time.time() - _last_refresh < 1800 or not os.path.exists(CLI): return False
    _last_refresh = time.time()
    try:
        subprocess.run([CLI, '-p', 'ok', '--model', 'haiku'], stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
                       creationflags=0x08000000, cwd=os.path.dirname(__file__))
        return True
    except Exception: return False
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'claude_usage_cache.json')
def _cached(max_age):
    try:
        c = json.load(open(CACHE, encoding='utf-8'))
        if time.time() - c['t'] < max_age: return c['d']
    except Exception: pass
    return None
LAST_AGE = 0  # seconds since the reading we returned was taken (0 = fresh)
def raw():
    """Full oauth/usage response (cached, 429-safe). Sets LAST_AGE."""
    global LAST_AGE
    LAST_AGE = 0
    d = _fetch_raw()
    try: LAST_AGE = max(0, time.time() - json.load(open(CACHE, encoding='utf-8'))['t'])
    except Exception: pass
    return d
def plan():
    """Plan name from the local login, e.g. 'Max 20x'. Nothing is sent anywhere."""
    try:
        o = json.load(open(CRED, encoding='utf-8'))['claudeAiOauth']
        sub = (o.get('subscriptionType') or '').title(); tier = o.get('rateLimitTier') or ''
        m = [p for p in tier.split('_') if p.endswith('x') and p[:-1].isdigit()]
        return (sub + (' ' + m[0] if m else '')).strip() or None
    except Exception: return None
def fetch():
    d = _fetch_raw()
    out = {}
    for k in ('five_hour', 'seven_day', 'seven_day_opus', 'seven_day_sonnet'):
        w = d.get(k)
        if w and w.get('utilization') is not None:
            out[k] = (float(w['utilization']), dt.datetime.fromisoformat(w['resets_at']) if w.get('resets_at') else None)
    return out
def _fetch_raw():
    # 03/12: shared cache — several tools polled this endpoint and got HTTP 429. Reuse a reading < 5 min old;
    # on 429/network error fall back to the last good reading (< 6 h) instead of crashing.
    d = _cached(300)
    # 05/12: an EXPIRED/revoked login token makes oauth/usage answer 429 (not 401) forever. Detect it locally
    # and stop polling the endpoint; Saif must run `claude` then /login once on the HP.
    if d is None:
        try:
            exp = json.load(open(CRED, encoding='utf-8'))['claudeAiOauth'].get('expiresAt', 0) / 1000
        except Exception: exp = 0
        if exp and exp < time.time():
            _refresh()
            exp2 = json.load(open(CRED, encoding='utf-8'))['claudeAiOauth'].get('expiresAt', 0) / 1000
            if exp2 < time.time():
                d = _cached(21600)
                if d is None: raise RuntimeError('Claude login expired on HP - run claude /login')
    if d is None:
        try:
            d = _get()
        except urllib.error.HTTPError as e:
            if e.code == 401 and _refresh(): d = _get()
            elif e.code == 429: d = _cached(21600)
            else: d = None
            if d is None: raise
        except Exception:
            d = _cached(21600)
            if d is None: raise
        else:
            try: json.dump({'t': time.time(), 'd': d}, open(CACHE, 'w', encoding='utf-8'))
            except Exception: pass
    return d
if __name__ == '__main__':
    print(fetch())
