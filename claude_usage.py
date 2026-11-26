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
def fetch():
    try: d = _get()
    except urllib.error.HTTPError as e:
        if e.code == 401 and _refresh(): d = _get()
        else: raise
    out = {}
    for k in ('five_hour', 'seven_day', 'seven_day_opus', 'seven_day_sonnet'):
        w = d.get(k)
        if w and w.get('utilization') is not None:
            out[k] = (float(w['utilization']), dt.datetime.fromisoformat(w['resets_at']) if w.get('resets_at') else None)
    return out
if __name__ == '__main__':
    print(fetch())
