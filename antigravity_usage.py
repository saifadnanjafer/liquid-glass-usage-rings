# Antigravity quota (11/12, Saif). Read from the local Antigravity language server; token file never leaves this PC.
# Works only while Antigravity is open; otherwise the last good reading is returned (stale=True).
# 11/12 b: also keeps the plan name, the prompt/flow credits and every model pool (not only the lowest one).
import os, json, glob, time, urllib.request, datetime as dt
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'antigravity_cache.json')
def _hub():
    fs = glob.glob(os.path.expanduser(r'~\.gemini\antigravity\daemon\hub_*.json'))
    return json.load(open(max(fs, key=os.path.getmtime), encoding='utf-8')) if fs else None
def _get():
    h = _hub()
    if not h: raise RuntimeError('Antigravity not running')
    body = json.dumps({"metadata": {"ideName": "antigravity", "extensionName": "antigravity", "locale": "en"}}).encode()
    r = urllib.request.Request(f"http://127.0.0.1:{h['httpPort']}/exa.language_server_pb.LanguageServerService/GetUserStatus", data=body,
        headers={"Content-Type": "application/json", "Connect-Protocol-Version": "1", "X-Codeium-Csrf-Token": h['csrfToken']})
    return json.loads(urllib.request.urlopen(r, timeout=8).read())
def _parse(d):
    us = d.get('userStatus') or {}
    out = {}
    for m in (us.get('cascadeModelConfigData') or {}).get('clientModelConfigs', []):
        q = m.get('quotaInfo') or {}; lab = m.get('label') or ''
        if q.get('remainingFraction') is None: continue
        grp = 'claude' if lab.startswith('Claude') else 'gemini'
        fr = float(q['remainingFraction']); rs = q.get('resetTime')
        if grp not in out or fr < out[grp][0]: out[grp] = (fr, rs)
    ps = us.get('planStatus') or {}
    meta = {'plan': (us.get('userTier') or {}).get('name') or ((ps.get('planInfo') or {}).get('planName')),
            'prompt_credits': ps.get('availablePromptCredits'), 'flow_credits': ps.get('availableFlowCredits')}
    return out, meta
def fetch():
    meta = {}
    try:
        out, meta = _parse(_get())
        if out: json.dump({'t': time.time(), 'd': out, 'meta': meta}, open(CACHE, 'w', encoding='utf-8'))
        stale = False; age = 0
    except Exception:
        try:
            c = json.load(open(CACHE, encoding='utf-8')); out = c['d']; meta = c.get('meta') or {}; age = time.time() - c.get('t', 0)
        except Exception: return None
        stale = True
    res = {}
    for k, (fr, rs) in out.items():
        r = dt.datetime.fromisoformat(rs.replace('Z', '+00:00')) if rs else None
        if stale and r and r <= dt.datetime.now(dt.timezone.utc): fr = None  # window reset while closed -> unknown
        res[k] = (fr, r)
    res['stale'] = stale; res['age'] = age; res['meta'] = meta
    return res
if __name__ == '__main__':
    print(fetch())
