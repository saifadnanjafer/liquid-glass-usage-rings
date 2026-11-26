# Liquid Glass Usage Rings

Two tiny **liquid-glass** rings that sit at the top-centre of your Windows screen and show how much of your
**Claude (Max/Pro)** and **OpenAI Codex (ChatGPT plan)** weekly usage is left.

![demo](demo.png)

- **Orange** = Claude weekly limit · **Green** = Codex weekly limit
- The ring is full when the whole week is still available and shrinks as you use it.
- **Hover** the dots: they smoothly grow and show the time until reset and the % left.
- **Never blocks anything** — the window is click-through, always on top, no taskbar icon.
- **Real liquid glass**: the face is fully clear; only the curved bezel refracts what is behind it
  (with a hint of chromatic aberration), lit from the top-left. Optional `frost` mode adds blur.

## How it reads your usage
Everything runs locally; your tokens never leave your PC.

| Service | Source | Login used |
|---|---|---|
| Claude | `GET https://api.anthropic.com/api/oauth/usage` (same data as Claude Code `/usage`) | Claude Code login in `~/.claude/.credentials.json` |
| Codex | `GET https://chatgpt.com/backend-api/wham/usage` (same data the Codex app polls) | Codex login in `~/.codex/auth.json` |

These endpoints are undocumented and may change. If the Claude token has expired, the widget runs
`claude -p ok --model haiku` once (at most every 30 min) so Claude Code refreshes its own login.

## Requirements
- Windows 10/11, Python 3.10+
- `pip install -r requirements.txt`
- Claude Code CLI signed in (for Claude) and/or the Codex app/CLI signed in with ChatGPT (for Codex)

## Run
```
start.vbs        # starts it hidden
stop.bat         # stops it
```
To start with Windows, put a shortcut to `start.vbs` in `shell:startup`.

## Settings (`config.json`, optional)
```json
{ "mode": "clear" }   // "clear" (default, fully transparent) or "frost" (blurred glass)
```

## Files
- `rings.py` – the window (per-pixel alpha layered window, hover + grow animation)
- `liquid.py` – the liquid-glass renderer (screen capture behind the ring, bezel refraction, lighting)
- `claude_usage.py`, `codex_usage.py` – usage readers
- `usage_gadget.py` – helpers + local-log fallback for Codex

MIT licensed.
