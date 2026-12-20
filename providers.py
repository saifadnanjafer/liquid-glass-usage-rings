# One data shape for every service the rings show. Each provider -> dict:
#   key, name, plan, color, layers[ {label, left 0..1|None, resets datetime|None, window_s, color} ], notes[str], stale, error
# Layer 0 is the main (outer) ring. Everything is read locally; tokens never leave this PC.
import os, json, time, datetime as dt
import claude_usage, codex_usage, antigravity_usage, higgsfield_usage
HERE = os.path.dirname(os.path.abspath(__file__))
UTC = dt.timezone.utc
H, D = 3600, 86400

# 20/12: one color family per service, gradient of shades outer -> inner ring/layer.
PALETTE = {
    'claude': [(255, 140, 40), (255, 170, 80), (235, 110, 20), (255, 200, 130)],        # orange
    'codex': [(165, 95, 255), (195, 140, 255), (135, 60, 230), (210, 170, 255)],        # purple
    'antigravity': [(55, 125, 255), (100, 165, 255), (20, 90, 220), (150, 195, 255)],   # blue
    'higgsfield': [(60, 255, 90), (140, 255, 130), (20, 210, 60), (180, 255, 180)],     # fluorescent/neon green
}
NAMES = {'claude': 'Claude', 'codex': 'Codex', 'antigravity': 'Antigravity', 'higgsfield': 'Higgsfield'}

def now(): return dt.datetime.now(UTC)

def _blank(key):
    return dict(key=key, name=NAMES[key], plan=None, color=PALETTE[key][0], layers=[], notes=[], stale=False, error=None, age=0)

def _add(p, label, left, resets, window_s):
    i = len(p['layers']); pal = PALETTE[p['key']]
    p['layers'].append(dict(label=label, left=None if left is None else max(0.0, min(1.0, left)),
                            resets=resets, window_s=window_s, color=pal[min(i, len(pal) - 1)]))

def _iso(s):
    try: return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
    except Exception: return None

def claude():
    p = _blank('claude'); p['plan'] = claude_usage.plan()
    try:
        d = claude_usage.raw(); p['age'] = claude_usage.LAST_AGE; p['stale'] = p['age'] > 900
    except Exception as e:
        p['error'] = str(e)[:80]; d = None
    if d:
        kinds = set()
        for L in d.get('limits') or []:
            kind = L.get('kind') or ''; kinds.add(kind)
            pct = L.get('percent_precise', L.get('percent'))
            if pct is None: continue
            model = (((L.get('scope') or {}).get('model') or {}).get('display_name'))
            weekly = (L.get('group') == 'weekly') or kind.startswith('weekly')
            base = 'Weekly' if weekly else ('5-hour session' if ('five' in kind or 'session' in kind) else kind.replace('_', ' ').title())
            label = f'{base} · {model}' if model else (f'{base} · all models' if weekly else base)
            _add(p, label, 1 - float(pct) / 100, _iso(L.get('resets_at')), 7 * D if weekly else 5 * H)
        if not p['layers'] and (d.get('seven_day') or {}).get('utilization') is not None:
            w = d['seven_day']; _add(p, 'Weekly · all models', 1 - w['utilization'] / 100, _iso(w.get('resets_at')), 7 * D)
        fh = d.get('five_hour') or {}
        if fh.get('utilization') is not None and not any('five' in k or 'session' in k for k in kinds):
            _add(p, '5-hour session', 1 - fh['utilization'] / 100, _iso(fh.get('resets_at')), 5 * H)
        for k, lab in (('seven_day_opus', 'Weekly · Opus'), ('seven_day_sonnet', 'Weekly · Sonnet')):
            w = d.get(k) or {}
            if w.get('utilization') is not None and not any(lab.split('· ')[1] in L['label'] for L in p['layers']):
                _add(p, lab, 1 - w['utilization'] / 100, _iso(w.get('resets_at')), 7 * D)
        rows = ((d.get('seven_day_breakdown') or {}).get('rows')) or []
        rows = sorted([r for r in rows if (r.get('percent_of_limit') or 0) > 0], key=lambda r: -r['percent_of_limit'])
        if rows: p['notes'].append('Used by: ' + ' · '.join(f"{r['display_name']} {r['percent_of_limit']}%" for r in rows[:4]))
        ex = d.get('extra_usage') or {}
        if ex:
            if ex.get('is_enabled'):
                lim = ex.get('monthly_limit'); used = ex.get('used_credits')
                p['notes'].append('Extra usage: ON' + (f' · {used}/{lim}' if lim else ''))
            else: p['notes'].append('Extra usage: off')
    # Claude API (Console) budget, read from an optional local ROUTE_NOW.json {"claude_api": {credit_left_pct, spent_month_usd, budget_usd,
    # reset_baghdad 'YYYY-MM-DD HH:MM' UTC+3}} that your own script may write. Ignored when missing/old.
    try:
        rp = os.path.join(HERE, 'ROUTE_NOW.json')
        if time.time() - os.path.getmtime(rp) < D:
            api = json.load(open(rp, encoding='utf-8-sig')).get('claude_api') or {}
            if api.get('credit_left_pct') is not None:
                rs = None
                try: rs = dt.datetime.strptime(api.get('reset_baghdad', '')[:16], '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone(dt.timedelta(hours=3)))
                except Exception: pass
                _add(p, 'API budget · month', api['credit_left_pct'] / 100, rs, 30 * D)
                p['layers'][-1]['extra'] = f"${api.get('spent_month_usd', 0):.0f} of ${api.get('budget_usd', 0):.0f}"
                # 20/12 dot style: raw amounts for its Spent / Left numbers
                p['layers'][-1].update(amt_spent=float(api.get('spent_month_usd') or 0), amt_total=float(api.get('budget_usd') or 0), unit='$')
                L_ = p['layers'][-1]; L_['amt_left'] = max(0.0, L_['amt_total'] - L_['amt_spent'])
    except Exception: pass
    return p

def codex():
    p = _blank('codex')
    try:
        s = codex_usage.summary()
        p['plan'] = ('ChatGPT ' + s['plan'].title()) if s.get('plan') else None
        wins = [w for w in (s.get('secondary_window'), s.get('primary_window')) if w]
        wins.sort(key=lambda w: -(w.get('window_h') or 0))  # longest window = outer ring
        for w in wins:
            h = w.get('window_h') or 0
            lab = 'Weekly' if h >= 120 else ('5-hour' if 4 <= h <= 6 else f'{h:.0f}-hour')
            _add(p, lab, 1 - w['pct'] / 100, w.get('resets'), int(h * H) or 7 * D)
        cr = s.get('credits')
        if cr:
            msg = s.get('approx_local_messages') or []
            p['notes'].append(f'Credits: {float(cr):,.0f}' + (f' (~{msg[0]:,} local msgs)' if msg else ''))
        if s.get('reset_credits'): p['notes'].append(f"Limit resets available: {s['reset_credits']}")
        if s.get('limit_reached'): p['notes'].append('LIMIT REACHED')
    except Exception as e:
        p['error'] = str(e)[:80]
        try:  # fallback: last reading in local Codex session logs
            import usage_gadget as g
            x = g.codex_stats()
            if x:
                rs = (dt.datetime.now().astimezone() + x['left']).astimezone(UTC) if x.get('left') else None
                _add(p, 'Weekly', 1 - (x['pct'] or 0) / 100, rs, 7 * D); p['stale'] = True; p['error'] = None
        except Exception: pass
    return p

def antigravity():
    p = _blank('antigravity')
    try: a = antigravity_usage.fetch()
    except Exception as e: a = None; p['error'] = str(e)[:80]
    if not a:
        p['error'] = p['error'] or 'Antigravity not opened yet'; return p
    meta = a.get('meta') or {}; p['plan'] = meta.get('plan'); p['stale'] = bool(a.get('stale')); p['age'] = a.get('age') or 0
    for k, lab in (('gemini', 'Gemini models'), ('claude', 'Claude models')):
        if k not in a: continue
        fr, rs = a[k]
        # The local API only reports the active window. A reset far beyond 5 h means the weekly cap is hit.
        weekly = bool(rs and (rs - now()).total_seconds() > 6 * H)
        _add(p, f"{lab} · {'weekly cap' if weekly else '5-hour'}", fr, rs, 7 * D if weekly else 5 * H)
    c1, c2 = meta.get('prompt_credits'), meta.get('flow_credits')
    if c1 is not None or c2 is not None: p['notes'].append(f'Prompt credits {c1 if c1 is not None else "—"} · Flow credits {c2 if c2 is not None else "—"}')
    p['notes'].append('Weekly cap: Antigravity reports it only when hit')
    if p['stale']: p['notes'].append('Antigravity closed — showing last reading')
    return p

def higgsfield():
    # Read-only, manual snapshot (no live polling): since Higgsfield has no local login
    # file like the others, and its only public API is a separate paid wallet, not the real subscription
    # balance. Ask Claude to recheck Higgsfield and call higgsfield_usage.write_snapshot() to refresh.
    p = _blank('higgsfield')
    d = higgsfield_usage.fetch()
    if not d:
        p['error'] = 'No snapshot yet - ask Claude to check Higgsfield'; return p
    p['plan'] = d.get('plan'); p['age'] = d.get('age') or 0; p['stale'] = p['age'] > D
    credits = d.get('credits'); cap = 3000  # ring total is a fixed 3,000-credit allotment, not the balance itself
    frac = None if credits is None else max(0.0, min(1.0, credits / cap))
    _add(p, 'Credits', frac, None, None)
    if credits is not None:
        p['layers'][-1]['extra'] = f'{credits:,.0f} of {cap:,.0f} credits'
        p['layers'][-1].update(amt_spent=max(0.0, cap - float(credits)), amt_left=float(credits), amt_total=float(cap), unit='credits')  # dot style Spent / Left
    cb = d.get('cashback')
    if cb and cb.get('ends_at'):
        ends = _iso(cb['ends_at']); starts = _iso(cb.get('starts_at'))
        left_s = (ends - now()).total_seconds() if ends else -1
        total = (ends - starts).total_seconds() if (ends and starts) else None
        cfrac = (max(0.0, min(1.0, left_s / total)) if total else (1.0 if left_s > 0 else 0.0))
        if cfrac > 0: _add(p, cb.get('label', 'Cashback live'), cfrac, ends, int(total) if total else None)
    for o in d.get('offers') or []: p['notes'].append(o)
    p['notes'].append('Manual snapshot - ask Claude to recheck Higgsfield for a fresh reading')
    return p

FETCH = {'claude': claude, 'codex': codex, 'antigravity': antigravity, 'higgsfield': higgsfield}

def time_left_frac(L):
    if not L or not L.get('resets') or not L.get('window_s'): return None
    return max(0.0, min(1.0, (L['resets'] - now()).total_seconds() / L['window_s']))

def balance_index(p):
    """Balance rule: credit left % / time left % of the main ring. >1 = spare quota, use this one more."""
    if not p['layers']: return None
    L = p['layers'][0]; t = time_left_frac(L)
    if L['left'] is None or t is None: return None
    return L['left'] / max(t, 0.0001)

# ---- subscriptions (rings_settings.json -> "subscriptions") ----
def subs_for(key, settings):
    out = []
    for s in settings.get('subscriptions') or []:
        if (s.get('service') or '').lower() == key: out.append(s)
    return out

def other_subs_due(settings, days=7):
    out = []
    for s in settings.get('subscriptions') or []:
        if (s.get('service') or '').lower() in FETCH: continue
        n = days_to_renew(s)
        if n is not None and n <= days: out.append((n, s))
    return sorted(out, key=lambda t: t[0])

def days_to_renew(s):
    day = s.get('renews_day')
    if not day: return None
    today = dt.date.today()
    try:
        cand = today.replace(day=min(int(day), 28 if today.month == 2 else 30 if today.month in (4, 6, 9, 11) else 31))
    except Exception: return None
    if cand < today:
        y, m = (today.year + (today.month == 12), today.month % 12 + 1)
        cand = dt.date(y, m, min(int(day), 28))
    return (cand - today).days

def sub_line(s):
    price = s.get('price'); cur = (s.get('currency') or 'USD').upper()
    sym = '$' if cur == 'USD' else (cur + ' ')
    n = days_to_renew(s)
    parts = [s.get('name') or s.get('service', '').title()]
    if price: parts.append(f"{sym}{price}/{s.get('period', 'mo')}")
    if n is not None: parts.append('renews today' if n == 0 else f'renews in {n}d')
    return ' · '.join(parts), (n is not None and n <= 3)
