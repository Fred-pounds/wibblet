# 🎮 Funbox: meet Ricky, your desktop pet

Funbox turns an Ubuntu desktop into a cosy cartoon world with **Ricky**, a little blue blob who
lives on your screen, knows your day, and cheers you on.

- **A real desktop pet.** Ricky walks along the bottom of your screen, dances to your music,
  gasps when your tests fail and celebrates your commits.
- **Your day at a glance.** Cartoon cards for the clock, quests, to-dos, deadlines, calendar,
  laptop health, music and a photo slideshow. Dark mode by default.
- **Quests, XP and a story.** Daily quests, a weekly boss, trophies, and *Ricky's Journey*, a
  storybook adventure that moves forward as you get things done.
- **A brain (optional, bring your own).** Connect Gemini, Claude, OpenAI, Groq, OpenRouter, or a
  free local model (Ollama, LM Studio), and Ricky can chat, suggest smart quests, ask you one
  question each evening and write a diary about your day.
- **Works with your AI agents.** Claude (and any MCP client) can add to-dos to Ricky's list and
  ping you through him. Claude Code tells him when a long job is done.
- **Little helpers.** Tidies your Downloads into folders (never deletes, always undoable),
  focus timer, terminal reactions, a VS Code buddy, Chrome new-tab page, mini-games.

> **Where it's going:** an *agent-first* desktop where you ask Ricky to find files, run your
> project or tidy things up, and he does it safely, visibly and undoably.
> Read [VISION.md](VISION.md).

## Requirements

- Ubuntu 24.04 (GNOME 46). Other GNOME distros may work; others are untested.
- Python 3 with GTK: `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0`

## Install

```bash
git clone <this repo> funbox
cd funbox
./install.sh
```

Then log out and back in (for the GNOME extension), and set a few things:

```bash
fun place "Your City"     # real weather on the desktop
fun about "a CS student who loves football"   # optional, helps Ricky's chat
fun flavour ghana         # optional local flavour + holidays (or: none)
```

Optional extras (they need `sudo`, so you run them yourself):

```bash
sudo ~/.funbox/system/login-screen.sh     # Ricky on the login screen (--undo to revert)
sudo ~/.funbox/system/boot-animation.sh   # Ricky boot animation
```

### Connect the brain (optional)

Right-click Ricky → **🧠 Connect a brain**, pick a provider and paste your key. Or use the terminal:

```bash
fun brain                 # which brain Ricky uses, and every provider you can pick
fun brain use ollama      # free, private, offline (install Ollama, then: ollama pull qwen3:1.7b)
fun brain use gemini      # free key from aistudio.google.com/apikey
fun brain use groq        # free tier, very fast
fun brain use claude      # needs: pip install --user anthropic
fun brain use custom --url http://HOST:PORT/v1   # any OpenAI-compatible server
fun brain model NAME      # choose a different model
fun brain test
```

| Provider | Cost | Key from |
|---|---|---|
| Ollama / LM Studio | free, runs on your computer | no key |
| Gemini | free tier | aistudio.google.com/apikey |
| Groq | free tier | console.groq.com/keys |
| OpenRouter | some free models | openrouter.ai/keys |
| Claude | paid | platform.claude.com (or `ant auth login`) |
| OpenAI | paid | platform.openai.com/api-keys |

Keys are typed into a hidden field (never as a command argument), saved one per provider in
`~/.funbox/secrets/` (readable only by you), sent only to that provider, and only in a request
header. Local models keep everything on your computer.

### Connect Claude (optional)

```bash
python3 ~/.funbox/app/connect_claude.py      # adds Ricky's MCP server + Claude Code hooks
python3 ~/.funbox/app/connect_claude.py --undo
```

## Everyday commands

```
fun              your status          fun todo add "..." --due fri
fun chat         talk to Ricky        fun focus           25-min focus
fun journal      tonight's question   fun tidy            sort Downloads
fun dark on|off  dark mode            fun story           Ricky's Journey
fun arcade       mini-games           fun help            everything else
```

## Privacy

Everything lives in `~/.funbox` on your machine. Funbox tracks which *kind* of app is in front
(coding, browsing, chatting…) to power quests, nudges and the diary; it never records what's
on screen or what you type. With the brain connected, a short summary of your day is sent to
the model you chose when Ricky writes or chats. Friends mode only works on your local network
and needs a shared friend code.

## Uninstall

```bash
~/.funbox/app/uninstall.sh
```

Your XP is kept in `~/.funbox/state.json` in case you come back.

## Contributing

Ideas, bug reports and pull requests are welcome. Good first areas: new mini-games
(`startpage/play/`), new story places (`desktop/places.py`), and the roadmap in
[VISION.md](VISION.md).

### Where things live

| Path | What it is |
|---|---|
| `ricky/` | Ricky the pet: `pet.py` (window, moods, timers), `look.py` (drawing), `smarts.py` (brain, diary), `menu.py`, `server.py` (local API + start page), `chat.py`, `music.py` |
| `ui/` | The desktop layer: one file per card in `ui/cards/`, plus `sky.py`, `popups.py`, `focus.py`, `manager.py` |
| `core.py` | XP, quests, to-dos, story, settings: the shared state |
| `brain.py` | persona, diary, journal, budget; calls the chosen model |
| `providers.py` | brain providers: Gemini, Claude (Anthropic SDK), OpenAI-compatible (OpenAI, Groq, OpenRouter, Ollama, LM Studio, custom) |
| `sorter.py`, `friends.py`, `ricky_mcp.py`, `claude_hook.py` | Downloads tidy, friends mode, MCP server, Claude Code hooks |
| `fun.py` | the `fun` command |
| `desktop/`, `system/`, `extension/`, `vscode/`, `chrome/` | wallpapers and art, login/boot theming, GNOME extension, editor and browser add-ons |

### Tests

```bash
python3 -m unittest -v
```

Tests use throwaway folders (`FUNBOX_HOME`, `FUNBOX_DOWNLOADS`) and never touch your real
Funbox data. `tools/check_names.py` catches names used without being imported.

## License

MIT. Ricky is an original character made for this project.
