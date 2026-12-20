# Higgsfield credits + cashback: manual snapshot, never a live call.
# Higgsfield has no local login file like Claude/Codex/Antigravity, and its only public API
# (open.higgsfield.ai) is a separate paid wallet, not the real subscription balance. This tool uses a
# manual snapshot over handing the gadget a browser session cookie. Read-only by construction:
# this file never talks to Higgsfield, it only reads/writes a local cache.
# Refresh: ask Claude to recheck Higgsfield (balance + any live offer) and call write_snapshot().
import os, json, time
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'higgsfield_cache.json')

def write_snapshot(credits, plan=None, cashback=None, offers=None):
    """cashback = {'label': str, 'starts_at': iso str, 'ends_at': iso str} or None. offers = [str, ...]."""
    try: old = json.load(open(CACHE, encoding='utf-8'))
    except Exception: old = {}
    d = {'t': time.time(), 'credits': float(credits), 'plan': plan, 'cashback': cashback, 'offers': offers or []}
    d['cap'] = max(float(credits), float(old.get('cap') or 0))  # self-calibrating "full" baseline
    tmp = CACHE + '.tmp'; json.dump(d, open(tmp, 'w', encoding='utf-8'), indent=1); os.replace(tmp, CACHE)
    return d

def fetch():
    """The last manual snapshot, or None if never seeded."""
    try: d = json.load(open(CACHE, encoding='utf-8'))
    except Exception: return None
    d['age'] = max(0, time.time() - d.get('t', 0))
    return d

if __name__ == '__main__':
    print(fetch())
