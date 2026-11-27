# Liquid Glass Usage Rings — Claude & Codex usage limit tracker for Windows

**See how much of your Claude (Max / Pro) and OpenAI Codex (ChatGPT Plus / Pro) weekly limit is left — always on screen, without opening anything.**

Two tiny, click-through **liquid-glass** rings sit at the top of your Windows desktop.
Hover them and they smoothly grow to show **% left** and **time until reset**.

![Liquid Glass Usage Rings demo](demo.png)

> Keywords: Claude usage tracker, Claude Code usage limit, Claude Max weekly limit, Claude rate limit monitor,
> Codex usage limit, ChatGPT Pro Codex quota, AI token usage widget, Windows desktop widget, liquid glass UI.

## Why
Claude and Codex both have **weekly limits** that reset at a fixed time. The only way to see them is to open
the app's settings. If you forget, you either run out mid-task or waste the week's quota. These rings keep both
numbers visible all day so you can **pace your usage** and **balance work between Claude and Codex**.

## What it shows
| Ring | Meaning |
|---|---|
| Orange (outer) | Claude weekly limit **left** (official %, from your Claude login) |
| Green (outer) | Codex weekly limit **left** (official %, from your ChatGPT/Codex login) |
| Thin white (inner) | **Time left** in the week until that limit resets |
| Text (on hover) | e.g. `1d 12h` and `70% left` |

If the coloured ring is fuller than the white ring, you have quota to spare — use it before it resets.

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
- You can use only one of them; the other ring shows `—`.

## Use
- It starts by itself with Windows. It never takes focus and clicks pass straight through it.
- Hover the two dots at the top-centre of the screen to see the details.
- Stop: run `stop.bat`. Start again: `start.vbs`.
- Optional `config.json` next to the scripts: `{ "mode": "frost" }` for a blurred glass look (default `"clear"`).

## Privacy
Everything runs on your PC. The tool reads your existing local logins
(`~/.claude/.credentials.json`, `~/.codex/auth.json`) only to ask the official usage endpoints for **your own**
numbers. Nothing is sent anywhere else, nothing is logged, no telemetry.

## How it works (for developers)
| Service | Endpoint | Fields |
|---|---|---|
| Claude | `GET https://api.anthropic.com/api/oauth/usage` (header `anthropic-beta: oauth-2025-04-20`) | `seven_day.utilization`, `seven_day.resets_at`, `five_hour` |
| Codex | `GET https://chatgpt.com/backend-api/wham/usage` (header `ChatGPT-Account-Id`) | `rate_limit.primary_window.used_percent`, `reset_at`, `credits.balance` |

Both endpoints are **undocumented** and may change. If the Claude token is expired, the tool runs
`claude -p ok --model haiku` once (max every 30 min) so Claude Code refreshes its own login.

The glass is rendered with real screen refraction: the window is excluded from capture
(`SetWindowDisplayAffinity`), the pixels behind each ring are bent through a bezel lens with slight chromatic
aberration, lit, and drawn with per-pixel alpha (`UpdateLayeredWindow`) — crisp, no box, fully click-through.

## Files
`rings.py` window · `liquid.py` renderer · `claude_usage.py` / `codex_usage.py` readers · `usage_gadget.py` helpers ·
`install.ps1` · `start.vbs` · `stop.bat` · `AGENTS.md` (instructions for AI coding agents) · `llms.txt`

## Contributing
Issues and PRs welcome: macOS menu-bar port, Linux, more providers (Gemini, Cursor, Copilot).
If this saved your week's quota, a ⭐ helps others find it.

MIT License.
