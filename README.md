# Liquid Glass Usage Rings — Claude, Codex, Antigravity & Higgsfield usage/credit tracker for Windows

**See how much of your Claude (Max / Pro), OpenAI Codex (ChatGPT Plus / Pro), Google Antigravity limits — and your Higgsfield credits — is left, always on screen, without opening anything.**

One small **liquid-glass** drop per service sits on your desktop. Each drop has **layered inner rings**, one per limit
(or, for Higgsfield, credits on the outer ring and any live cashback offer as a middle ring). Drops sit small and
**grow when you hover them, shrinking back the moment you move away** — hover one to open its full info card.
Prefer something quieter? Switch the **style** to **Dot**: a small black tab on the screen edge (with a white dot in
it) that grows into a black column of rings when you hover it.
**Settings:** right-click the rings or the column, the gear under the column, click the tray icon, press **Ctrl+Alt+U** anywhere, or open
**Start → Usage Rings Settings**.

![Liquid Glass Usage Rings demo](demo.png)

> Keywords: Claude usage tracker, Claude Code usage limit, Claude Max weekly limit, Codex usage limit, ChatGPT Pro Codex
> quota, Antigravity quota, Gemini usage limit, Higgsfield credits, Higgsfield cashback, AI token usage widget,
> Windows desktop widget, liquid glass UI.

## Why
Claude, Codex and Antigravity all have **5-hour and weekly limits** that reset at fixed times, and Higgsfield spends
down a credit wallet with occasional cashback/discount windows. The only way to see any of this is to open each
app's own settings. If you forget, you either run out mid-task or miss a live offer. These rings keep every number
visible all day so you can **pace your usage**, **balance work between services**, and **catch a live Higgsfield
offer while it lasts**.

## What it shows
| Part | Meaning |
|---|---|
| Big number | % left of the main limit (for Higgsfield: % of the 3,000-credit total) |
| Thick outer ring | main limit/credits left — orange Claude, purple Codex, blue Antigravity, fluorescent green Higgsfield; each ring is a gradient of its service colour (lighter at 12 o'clock, full colour at the tip) |
| Thinner inner rings | every other limit the service reports: per-model weekly (e.g. Fable / Opus), 5-hour session, Antigravity Gemini and Claude pools, Higgsfield's lighter-green cashback-window ring (only drawn while a cashback offer is live) |
| White notch + thin white ring | **time left** in the window. Coloured arc past the notch = quota to spare |
| Green ▲ badge | the service with the most spare quota for its time left — use it more (Claude/Codex only) |
| Grey drop | old reading (e.g. Antigravity is closed, or the Higgsfield snapshot is over a day old) |
| Hover card | each limit with bar, reset time, pace (`+20% spare` / `-8% fast`), plan name, credits, where the usage went, any live Higgsfield offers, and your subscriptions with renewal date |

## Light on the PC
Drawing is cached: a drop is redrawn only when its numbers, its size or the screen behind it change. The screen behind
the widget is read with one small capture at most every 2 seconds, all network reads run in background threads (one per
service, so a slow one never holds up the rest), and the widget checks the mouse less often when nothing is hovered,
and less often again after 5 minutes without keyboard or mouse input.

## Grow on hover
Drops idle at a reduced size so they stay unobtrusive, and smoothly grow to full size only while your cursor is over
them (the hit area is the full tile, so you don't need to land exactly on the small idle circle) — then ease back
down once you move away.

## Two styles
Right-click → **Style**:
- **Liquid glass rings** (default): one glass drop per service, as above.
- **Dot**: a flat black tab glued to the left or right screen edge, like part of the bezel, with a white dot in it
  (the dot takes a service's colour if that service drops under 15% left). Hover it (or click, if you choose that) and
  it grows down into a black column: one ring per service with the % under it, rings fading in one after another,
  then a round gear. Hover a ring and a black flyout slides out beside it: plan name, two big numbers (used / left,
  or money / credits where the service gives them: Claude API budget, Higgsfield credits of 3,000), when it resets,
  and a pin that keeps it open. Click the column to keep it open; drag it up/down or to the other edge.
  The gear opens a black settings card: **Sidebar** (style, hover or click, % left / used / nothing, which rings,
  size, edge, refresh) with **Save changes**, and **Usage & costs**: a table of every limit (used, spent, left,
  resets), a total, all notes and credits, and your subscriptions. No glass or blur in this style.

![Dot style](demo_dot.png)

## Open the settings
Right-click a drop or the column · the gear under the column (Dot style) · click the tray icon (four coloured arcs) · **Ctrl+Alt+U** from anywhere ·
**Start → Usage Rings Settings**. If the saved position is on a monitor that is no longer there, the rings move back
to the top-centre by themselves.

## Tool panel
A small tray icon ("Usage Rings") lives in the notification area — click it any time for the same settings menu as
right-clicking a drop, even if the drops themselves are off-screen or hard to reach.

## Move it, arrange it
- **Drag** a drop anywhere (any monitor). Near an edge it snaps to it.
- The group arranges itself by position: **left/right edge = column**, **top/bottom = row**, **middle of the screen = triangle**.
- **Right-click** a drop, or click the tray icon, for settings: rings to show, size (S/M/L), arrangement (auto/row/column/triangle),
  clear or frosted glass, refresh interval, show % / time ring / hover card, lock (clicks pass through; hold **Ctrl** to move),
  back to top-centre, open the settings file, quit. **Double-click** = refresh now.

## Subscriptions
Right-click → *Subscriptions and settings file…* opens `rings_settings.json`. Add your plans:
```json
"subscriptions": [
  {"service": "claude", "name": "Claude Max 20x", "price": 200, "currency": "USD", "renews_day": 5},
  {"service": "codex", "name": "ChatGPT Pro", "price": 200, "renews_day": 17},
  {"service": "midjourney", "name": "Midjourney", "price": 30, "renews_day": 22}
]
```
A subscription for `claude`, `codex`, `antigravity` or `higgsfield` shows in that service's card. Any other service
shows in every card during the 7 days before it renews (amber in the last 3 days). Changes apply as soon as you save the file.

## Install (Windows 10 / 11) — one command
Open **PowerShell** and run:

```powershell
irm https://raw.githubusercontent.com/saifadnanjafer/liquid-glass-usage-rings/main/install.ps1 | iex
```

This downloads the tool to `%LOCALAPPDATA%\liquid-glass-usage-rings`, installs the two Python packages it needs
(`pillow`, `numpy`), adds it to Windows startup and starts it. Nothing else is changed.

Manual install:
```powershell
git clone https://github.com/saifadnanjafer/liquid-glass-usage-rings
cd liquid-glass-usage-rings
pip install -r requirements.txt
wscript start.vbs
```

### Requirements
- Windows 10/11 and Python 3.10+
- **Claude**: the Claude Code CLI signed in once (`claude` → login). The rings read the same usage data as `/usage`.
- **Codex**: the Codex app or CLI signed in with your ChatGPT account.
- **Antigravity**: Antigravity open and signed in (it is read from its local language server, nothing leaves the PC).
  When it is closed the drop shows the last reading in grey. Antigravity reports the weekly cap only once it is hit.
- **Higgsfield**: no login needed, by design — Higgsfield has no local token file like the others, and its only public
  API is a separate pay-per-use developer wallet, not your real subscription balance. This ring shows a **manual
  snapshot** instead (see below), so it never touches your Higgsfield account.
- You can use any subset; turn rings off from the right-click menu or the tray icon.

### Refreshing the Higgsfield snapshot
The Higgsfield ring is read-only and never calls Higgsfield itself. Refresh its numbers whenever you like:
```python
import higgsfield_usage as H
H.write_snapshot(credits=1500, plan='YOUR_PLAN',
                  cashback={'label': 'Example cashback', 'starts_at': '2027-01-01T00:00:00+00:00', 'ends_at': '2027-01-31T00:00:00+00:00'},
                  offers=['Example offer text'])
```
Pass `cashback=None` and `offers=[]` when nothing is live. The outer ring tracks your credits against the highest
balance ever recorded (so it reads 100% right after a top-up or monthly refill, and drains from there); the middle
ring, when present, drains as the cashback/offer window runs out.

## Use
- It starts by itself with Windows and never takes focus.
- Hover a drop for details (it grows while hovered), drag it to move, right-click or use the tray icon for settings.
- Stop: run `stop.bat` (or right-click/tray → Quit). Start again: `start.vbs`.

## For AI agents
Exact steps an assistant can run for a user (Windows, PowerShell):
```powershell
# install (or update) and start
irm https://raw.githubusercontent.com/saifadnanjafer/liquid-glass-usage-rings/main/install.ps1 | iex
# run from a clone instead
pip install -r requirements.txt ; pythonw rings.py
# open the settings of the running widget
pythonw rings.py --settings
# stop
.\stop.bat
```
- Settings live in `rings_settings.json` next to `rings.py` (created on first run, never committed).
  `rings_settings.example.json` shows every key with placeholder values. Keys: `style` (`rings`/`dot`),
  `dot_percent` (`left`/`used`), `size` (`S`/`M`/`L`), `layout` (`auto`/`horizontal`/`vertical`/`triangle`),
  `glass` (`clear`/`frost`), `providers` (`claude`, `codex`, `antigravity`, `higgsfield` → true/false),
  `show_percent`, `show_time_ring`, `hover_card`, `locked`, `pos` (null or `{cx, cy, edge}`), `refresh_seconds`,
  `subscriptions` (list of `{service, name, price, currency, period, renews_day}`). Changes apply when the file is saved.
- Higgsfield is never contacted: refresh its ring with `higgsfield_usage.write_snapshot(...)` (see above).
- Logs: `rings.log` next to `rings.py`. More detail for coding agents is in `AGENTS.md`.

## بالعربي (مختصر)
أداة صغيرة لويندوز تعرض كم باقي من حدود الاستخدام مال Claude و Codex و Antigravity ورصيد Higgsfield، على شكل حلقات زجاجية
أو بشكل «Dot» على حافة الشاشة. كلشي يشتغل على جهازك وما يرسل أي بيانات لأي مكان.
- **التنصيب:** افتح PowerShell وشغّل السطر اللي بقسم *Install* فوق.
- **الإعدادات:** كلك يمين على الحلقات، أو أيقونة التراي، أو **Ctrl+Alt+U**، أو زر الترس تحت العمود بستايل Dot.
- **الإيقاف:** `stop.bat`. **التشغيل:** `start.vbs`.
- الملف `rings_settings.example.json` مثال للإعدادات بقيم وهمية.

## Privacy
Everything runs on your PC. The tool reads your existing local logins
(`~/.claude/.credentials.json`, `~/.codex/auth.json`, Antigravity's local server) only to ask the official usage endpoints for **your own**
numbers. Higgsfield is never contacted at all — its ring only reads a local snapshot file you (or an assistant you
authorize) write yourself. Nothing is sent anywhere else, nothing is logged, no telemetry.

## How it works (for developers)
| Service | Endpoint | Fields |
|---|---|---|
| Claude | `GET https://api.anthropic.com/api/oauth/usage` (header `anthropic-beta: oauth-2025-04-20`) | `limits[]` (weekly all-models + per-model), `five_hour`, `seven_day_breakdown` |
| Codex | `GET https://chatgpt.com/backend-api/wham/usage` (header `ChatGPT-Account-Id`) | `rate_limit.primary_window.used_percent`, `reset_at`, `credits.balance` |
| Antigravity | local `LanguageServerService/GetUserStatus` (port + CSRF token from `~/.gemini/antigravity/daemon/hub_*.json`) | `clientModelConfigs[].quotaInfo.remainingFraction`, `resetTime`, `userTier.name` |
| Higgsfield | none — local `higgsfield_cache.json`, written only by `higgsfield_usage.write_snapshot(...)` | `credits`, `plan`, `cashback {label, starts_at, ends_at}`, `offers[]` |

Both live endpoints are **undocumented** and may change. If the Claude token is expired, the tool runs
`claude -p ok --model haiku` once (max every 30 min) so Claude Code refreshes its own login.

The glass is rendered with real screen refraction: the window is excluded from capture
(`SetWindowDisplayAffinity`), the pixels behind each ring are bent through a bezel lens with slight chromatic
aberration, lit, and drawn with per-pixel alpha (`UpdateLayeredWindow`) — crisp, no box, fully click-through.
The grow/shrink-on-hover animation eases each drop's diameter toward its target every poll tick; the tray icon is a
standard `Shell_NotifyIconW` notification-area icon wired to the same settings menu as a right-click.

## Files
`rings.py` window, drag, menu, hover animation, tray icon, hotkey · `liquid.py` glass renderer · `card.py` hover card ·
`dot.py` / `dotdraw.py` the Dot style (motion and input / drawing) · `settings.vbs` opens settings (Start-menu shortcut) ·
`providers.py` one data shape for all services · `claude_usage.py` / `codex_usage.py` / `antigravity_usage.py` live
readers · `higgsfield_usage.py` manual-snapshot reader/writer (no network calls) · `usage_gadget.py` helpers ·
`install.ps1` · `start.vbs` · `stop.bat` · `rings_settings.example.json` sample settings · `AGENTS.md` (instructions for AI coding agents) · `llms.txt`

## Contributing
Issues and PRs welcome: macOS menu-bar port, Linux, more providers (Cursor, Copilot, Gemini CLI).
If this saved your week's quota, a ⭐ helps others find it.

MIT License.
