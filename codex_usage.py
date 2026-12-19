# Official Codex (ChatGPT plan) usage, same source the Codex app polls. Token never leaves this PC.
import os, json, urllib.request, datetime as dt
AUTH = os.path.join(os.environ.get('CODEX_HOME') or os.path.expanduser(r'~\.codex'), 'auth.json')
def fetch():
    t = json.load(open(AUTH, encoding='utf-8')).get('tokens') or {}
    h = {'Authorization': 'Bearer ' + t['access_token'], 'User-Agent': 'codex-cli', 'Accept': 'application/json'}
    if t.get('account_id'): h['ChatGPT-Account-Id'] = t['account_id']
    req = urllib.request.Request('https://chatgpt.com/backend-api/wham/usage', headers=h)
    # 20/12: chatgpt.com answers this in ~19 s from the HP; 20 s timed out and fell back to stale log data.
    # Safe to wait: the rings fetch every service in its own background thread, never on the UI thread.
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode('utf-8'))
def summary():
    d = fetch(); rl = d.get('rate_limit') or {}
    out = {}
    for k in ('primary_window', 'secondary_window'):
        w = rl.get(k)
        if w:
            secs = w.get('limit_window_seconds') or 0
            rs = w.get('reset_at'); rs = dt.datetime.fromtimestamp(rs, dt.timezone.utc) if rs else None
            out[k] = dict(pct=float(w.get('used_percent') or 0), window_h=secs / 3600, resets=rs)
    cr = d.get('credits') or {}
    out['credits'] = cr.get('balance')
    out['approx_local_messages'] = cr.get('approx_local_messages')
    out['plan'] = d.get('plan_type')
    out['limit_reached'] = bool(rl.get('limit_reached'))
    out['reset_credits'] = (d.get('rate_limit_reset_credits') or {}).get('available_count')
    return out
if __name__ == '__main__':
    try: print(json.dumps(fetch(), indent=1, default=str)[:1500]); print(summary())
    except Exception as e: print('ERR', e)
