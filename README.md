# Liquid Glass Usage Rings — Claude, Codex & Antigravity usage limit tracker for Windows

**See how much of your Claude (Max / Pro), OpenAI Codex (ChatGPT Plus / Pro) and Google Antigravity limits is left — always on screen, without opening anything.**

One small **liquid-glass** drop per service sits on your desktop. Each drop has **layered inner rings**, one per limit.
Hover a drop and an info card shows every limit, when it resets, your pace and your subscription.

![Liquid Glass Usage Rings demo](demo.png)

> Keywords: Claude usage tracker, Claude Code usage limit, Claude Max weekly limit, Claude rate limit monitor,
> Codex usage limit, ChatGPT Pro Codex quota, Antigravity quota, Gemini usage limit, AI token usage widget, Windows desktop widget, liquid glass UI.

## Why
Claude, Codex and Antigravity all have **5-hour and weekly limits** that reset at fixed times. The only way to see them
is to open each app's settings. If you forget, you either run out mid-task or waste the week's quota. These rings keep
every number visible all day so you can **pace your usage** and **balance work between services**.

## What it shows
| Part | Meaning |
|---|---|
| Big number | % left of the main (weekly) limit |
| Thick outer ring | main limit left — orange Claude, green Codex, blue Antigravity |
| Thinner inner rings | every other limit the service reports: per-model weekly (e.g. Fable / Opus), 5-hour session, Antigravity Gemini and Claude pools |
| White notch + thin white ring | **time left** in the window. Coloured arc past the notch = quota to spare |
| Green ▲ badge | the service with the most spare quota for its time left — use it more |
| Grey drop | old reading (e.g. Antigravity is closed) |
| Hover card | each limit with bar, reset time, pace (`+20% spare` / `-8% fast`), plan name, credits, where the usage went, and your subscriptions with renewal date |

## Move it, arrange it
- **Drag** a drop anywhere (any monitor). Near an edge it snaps to it.
- The group arranges itself by position: **left/right edge = column**, **top/bottom = row**, **middle of the screen = triangle**.
- **Right-click** for settings: rings to show, size (S/M/L), arrangement (auto/row/column/triangle), clear or frosted glass,
  refresh interval, show % / time ring / hover card, lock (clicks pass through; hold **Ctrl** to move), back to top-centre,
  open the settings file, quit. **Double-click** = refresh now.

## Subscriptions
Right-click → *Subscriptions and settings file…* opens `rings_settings.json`. Add your plans:
```json
"subscriptions": [
  {"service": "claude", "name": "Claude Max 20x", "price": 200, "currency": "USD", "renews_day": 5},
  {"service": "codex", "name": "ChatGPT Pro", "price": 200, "renews_day": 17},
  {"service": "midjourney", "name": "Midjourney", "price": 30, "renews_day": 22}
]
```
A subscription for `claude`, `codex` or `antigravity` shows in that service's card. Any other service shows in every card
during the 7 days before it renews (amber in the last 3 days). Changes apply as soon as you save the file.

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
- You can use any subset; turn rings off from the right-click menu.

## Use
- It starts by itself with Windows and never takes focus.
- Hover a drop for details, drag it to move, right-click for settings.
- Stop: run `stop.bat` (or right-click → Quit). Start again: `start.vbs`.

## Privacy
Everything runs on your PC. The tool reads your existing local logins
(`~/.claude/.credentials.json`, `~/.codex/auth.json`, Antigravity's local server) only to ask the official usage endpoints for **your own**
numbers. Nothing is sent anywhere else, nothing is logged, no telemetry.

## How it works (for developers)
| Service | Endpoint | Fields |
|---|---|---|
| Claude | `GET https://api.anthropic.com/api/oauth/usage` (header `anthropic-beta: oauth-2025-04-20`) | `limits[]` (weekly all-models + per-model), `five_hour`, `seven_day_breakdown` |
| Codex | `GET https://chatgpt.com/backend-api/wham/usage` (header `ChatGPT-Account-Id`) | `rate_limit.primary_window.used_percent`, `reset_at`, `credits.balance` |
| Antigravity | local `LanguageServerService/GetUserStatus` (port + CSRF token from `~/.gemini/antigravity/daemon/hub_*.json`) | `clientModelConfigs[].quotaInfo.remainingFraction`, `resetTime`, `userTier.name` |

Both endpoints are **undocumented** and may change. If the Claude token is expired, the tool runs
`claude -p ok --model haiku` once (max every 30 min) so Claude Code refreshes its own login.

The glass is rendered with real screen refraction: the window is excluded from capture
(`SetWindowDisplayAffinity`), the pixels behind each ring are bent through a bezel lens with slight chromatic
aberration, lit, and drawn with per-pixel alpha (`UpdateLayeredWindow`) — crisp, no box, fully click-through.

## Files
`rings.py` window, drag, menu · `liquid.py` glass renderer · `card.py` hover card · `providers.py` one data shape for all services ·
`claude_usage.py` / `codex_usage.py` / `antigravity_usage.py` readers · `usage_gadget.py` helpers ·
`install.ps1` · `start.vbs` · `stop.bat` · `AGENTS.md` (instructions for AI coding agents) · `llms.txt`

## Contributing
Issues and PRs welcome: macOS menu-bar port, Linux, more providers (Cursor, Copilot, Gemini CLI).
If this saved your week's quota, a ⭐ helps others find it.

MIT License.
