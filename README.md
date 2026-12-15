# 🫧 Funbox: Ricky, the desktop pet your AI agents can talk to

**A cosy cartoon desktop for Linux, with a little pet who knows your day, cheers you on, and
takes to-dos from Claude and other AI agents.** Local-first, open source, bring your own AI.

![Ricky Land: a dark cartoon desktop with clock, quests, to-dos, games and Ricky the pet](docs/desktop.jpg)

```bash
git clone <this repo> funbox && cd funbox && ./install.sh
```

## Why Ricky?

**For you.** A tiny friend on your screen who makes the day feel lighter. Ricky perches on the
window you're working in, celebrates your commits, gasps when tests fail, reminds you to take
breaks, and turns your to-dos into quests with XP, trophies and a storybook adventure.

**For your AI agents.** Ricky is an [MCP](https://modelcontextprotocol.io) server. Ask Claude to
"plan my exam week" and the steps land on Ricky's to-do list, with due dates. Agents can check
your day (`get_my_day`), add and tick off to-dos, and ping you through Ricky when a long job
finishes. And with the **agent board**, Ricky keeps an eye on every coding agent you have running
(Claude Code, Codex, Gemini CLI): who's working on what, who needs your permission, and a
dance when a long job is done, so you can step away while they work.

<p align="center"><img src="docs/ricky.gif" width="520" alt="Ricky dancing: Claude added 3 to-dos for you!"></p>

**Private by design.** Everything lives in `~/.funbox` on your computer. The optional brain uses
*your* key (Gemini, Groq, OpenRouter, Claude, OpenAI) or a free local model (Ollama, LM Studio).
Ricky's local API only answers his own pages and programs holding a secret token. Uninstalling
puts your desktop back exactly as it was.

## What's inside

- **A real desktop pet.** Walks, perches, dances to your music, wears seasonal outfits, sleeps
  when you're away. Works on GNOME, KDE, XFCE, Cinnamon and more (see Requirements).
- **Your day at a glance.** Cartoon cards for the clock, quests, to-dos, deadlines, calendar,
  laptop health, music and a photo slideshow. Dark mode by default.
- **Quests, XP and a story.** Daily quests, a weekly boss, trophies, and *Ricky's Journey*, a
  storybook adventure that moves forward as you get things done.
- **A brain (optional, bring your own).** Chat, smart quests, one gentle question each evening
  and a diary Ricky writes about your day.
- **Little helpers.** Tidies your Downloads into folders (never deletes, always undoable),
  focus timer, terminal reactions, a VS Code buddy, Chrome new-tab page, mini-games.
- **Pick how much.** Just the pet, pet + widgets, or the full cartoon desktop makeover.

> **Where it's going:** an *agent-first* desktop where you ask Ricky to find files, run your
> project or tidy things up, and he does it safely, visibly and undoably.
> Read [VISION.md](VISION.md).

## Requirements

- Linux with Python 3 and GTK 3:
  - Ubuntu/Debian: `sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0`
  - Fedora: `sudo dnf install python3-gobject gtk3`
  - Arch: `sudo pacman -S python-gobject gtk3`
- X11, or Wayland with XWayland (installed by default on Ubuntu and Fedora).

| Desktop | Ricky + widgets | Which app is in front (quests, diary) | Full makeover |
|---|---|---|---|
| GNOME (X11 or Wayland) | ✅ | ✅ via the small Funbox GNOME extension | ✅ |
| KDE, XFCE, Cinnamon, MATE, i3… on X11 | ✅ | ✅ via X11 | skipped (GNOME only) |
| KDE / wlroots on Wayland | ✅ via XWayland | only for XWayland apps | skipped |

Developed on Ubuntu 24.04 (GNOME 46, Wayland). Other desktops are tested in a nested X server;
reports and fixes from real KDE/XFCE users are very welcome.

## Install

Pick one. All three end the same way: Ricky lives in your home folder (`~/.funbox`), so each
person on the computer gets their own.

```bash
# Ubuntu / Debian: download funbox_<version>_all.deb from Releases, then
sudo apt install ./funbox_*_all.deb
funbox                       # or open "Funbox" from the app menu

# Any distro, with pipx (Ricky uses your system's GTK: install python3-gi-cairo first)
pipx install ./funbox_ricky-*.whl
funbox

# From source
git clone <this repo> funbox && cd funbox && ./install.sh
```

The first `funbox` sets Ricky up (in a terminal it asks there, from the app menu it shows a
small window). After that it starts him, and updates him when the package is newer.
`funbox setup` changes how much you have, and `funbox uninstall` removes him. Build the
packages yourself with `python3 packaging/build.py` (they land in `dist/`).

The installer asks how much Funbox you want:

| Choice | What you get | Your desktop |
|---|---|---|
| `--pet` **Just Ricky** | the pet, chat, to-dos, quests, diary, the `fun` command | unchanged |
| `--widgets` **Ricky + widgets** | adds desktop cards, the fun terminal prompt, games in the app grid | wallpaper and theme unchanged |
| `--full` **Full fun desktop** | adds the Ricky Land wallpaper, cartoon cursor and folder icons, bubbly dock, VS Code buddy, Chrome new tab | made over (and fully restored on uninstall) |

Change your mind any time by running `./install.sh --pet`, `--widgets` or `--full` again;
moving to a smaller choice removes the extras. On first start Ricky opens a short setup window
(your name, city, look, brain); it's in the menu later as **⚙️ Settings**. Log out and back in
once so GNOME loads Ricky's small helper extension.

Optional extras for the full desktop (they need `sudo`, so you run them yourself):

```bash
sudo ~/.funbox/system/login-screen.sh     # Ricky on the login screen (--undo to revert)
sudo ~/.funbox/system/boot-animation.sh   # Ricky boot animation (--undo to revert)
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

### Talk to your pet (optional)

Three ways to start, no clicking needed for two of them:

- Say **"Hey Ricky"** (or your pet's name). Opt-in: `fun voice wake on`, or right-click → 👂. While it's
  on the mic stays open, but only on this computer: a tiny offline model checks short bursts of speech
  for the name and drops everything else. Nothing is saved or sent. Under 1% CPU in a quiet room.
  "Hey Ricky, remind me to …" in one breath works too.
- Press **Super+Alt+R** anywhere (`fun voice hotkey on` adds it to GNOME; elsewhere bind `fun listen`).
- Right-click → 🎤 **Talk to me**.

Your pet listens until you stop talking, or until you click it.

- "Remind me to call mum tomorrow" → a to-do, due tomorrow
- "Find my CV" / "tidy up my downloads" → a job (with the usual confirm cards and undo)
- anything else → the chat, and with `fun voice speak on` the reply is read aloud

```bash
fun voice setup        # free offline speech-to-text (faster-whisper); your voice stays on this computer
fun voice cloud on     # or use your Groq/OpenAI brain's Whisper (recordings go to that provider)
fun voice test
```

A whisper.cpp `whisper-cli` on your PATH with a `ggml-*.bin` model in `~/.funbox/voice/` works
too. Recordings are kept in memory; a local engine gets a temp file that is removed right away.

### Choose your pet

![Choose your pet](docs/choose-pet.png)

Ricky is a blob by default, but you can have a 🐱 cat, 🐰 bunny, 🐸 frog or 🌱 sprout instead, and
call it anything you like. Right-click → 🐾 **Choose your pet…** (or Settings → Your pet), or:

```bash
fun pet cat                 # Mochi the cat
fun pet name Kofi           # any name, up to 20 letters
fun pet colour bubblegum    # natural, or the skins you've unlocked (bubblegum at level 4, rainbow at 8)
```

It's the same buddy inside: XP, quests, chats and to-dos stay. Its speech, notifications and
brain use the new name. Hats, shades and holiday outfits fit every creature. A new creature is a
row in `characters.py` and a few lines of drawing in `ricky/look.py`: a nice first contribution.

### Reminders on your phone (optional)

```bash
fun phone setup      # makes your private channel; subscribe to it in the free ntfy app
fun phone test
fun phone details off   # the phone only gets "Ricky has a reminder for you"
fun phone off
```

Uses [ntfy](https://ntfy.sh), a free open-source push service (Android, iPhone, F-Droid), or
your own ntfy server (`fun phone setup --server https://...`, `fun phone token`). Only
reminders go to the phone: an agent needs you or finished a long job, today's study session,
focus timers, the weekly review, and messages agents send with `notify_me`. By default only
while you're away from the laptop (idle 5+ minutes or locked), at most 40 a day. The channel
name is random, but messages pass through the ntfy server and aren't end-to-end encrypted:
turn details off, or host your own. Also in right-click → ⚙️ Settings → Phone.

### Your week in review

Every Sunday evening (or Monday morning if your laptop was off) Ricky looks back at the last 7
days: the diary, minutes per kind of app, XP, quests, focus, breaks, the to-dos you finished and
the ones that slipped, and your study plans. He writes it up (what went well, what slipped, one
thing to try next week) and you can add that suggestion to Monday's to-dos in one click.
Right-click → **📜 My week in review**, `fun review`, or `fun review now` for the last 7 days.
With a brain it's written in Ricky's voice; without one, he writes a simpler version himself.
Agents can read it with the `get_week_review` tool.

### Study mode

Right-click Ricky → **📚 Make a study plan…**, or:

```bash
fun study plan "Algorithms exam" --date friday --topics "sorting, graphs, dynamic programming"
fun study                     # progress and today's sessions
fun study show algorithms     # the plan, day by day
fun study replan algorithms   # missed some? spread what's left over the days remaining
```

Each topic gets a learn session, then short reviews 1, 3 and 7 days later (spaced repetition),
and the day before is a full review. Sessions fit your minutes per day, busy calendar days get
half, and each one lands on your to-do list. Days with a session get a 📚 quest, and Ricky
reminds you in the morning and checks in in the evening. Leave out `--topics` and your brain
suggests some. Claude can make plans too, with the `make_study_plan` tool.

### Ask Ricky to do things

Right-click Ricky → **🐾 Do something for me…**, or in a terminal:

```bash
fun do "find my database assignment and open it"
fun do "put the PDFs in Downloads into Documents/School"
fun do "run the tests in my raven project and tell me if they pass"
fun undo            # put back everything the last job changed (fun undo list: what Ricky did)
```

Ricky's brain plans one step at a time. Looking around (find, list, read, open, git status) just
happens; anything that changes something (move, rename, new folder, Trash, to-dos) or runs a
command shows you a card first, and you choose **Do it**, **Skip this** or **Stop the job**.
The rules live in code, not in the prompt:

- **Fenced:** only your home folder (or the folders in the `agent_roots` setting); never hidden
  folders like `.ssh` or `.config`, never files that look like keys or passwords.
- **Nothing is deleted or overwritten:** "delete" means Trash, name clashes get a new name.
- **Undoable:** every change is written to `~/.funbox/actions.log` with how to reverse it.
- **Commands** are shown in full first, and ones that delete, need admin rights, force-push or
  pipe the internet into a shell are refused outright.
- **Your files are data:** text Ricky reads goes back to the model marked as data, and whatever
  it says, a change still needs your click.

File names and the parts of files Ricky reads during a job are sent to your brain provider;
use a local model (Ollama, LM Studio) to keep them on your computer.

### Connect your AI agents (optional)

```bash
fun agents connect            # every agent found: Claude Code, Codex, Gemini CLI, Cursor
fun agents connect codex      # or just some
fun agents                    # the agent board in your terminal
fun agents status             # what's connected
fun agents disconnect         # take Ricky out again (settings files are backed up first)
```

<p align="center"><img src="docs/agent-board.png" width="400" alt="The agent board: Codex needs you, Claude is working, Gemini finished"></p>

| Agent | Agent board (hooks) | Ricky's tools (MCP) |
|---|---|---|
| Claude Code + Claude desktop app | ✔ | ✔ |
| Codex | ✔ (Codex asks you to trust the hook once) | ✔ |
| Gemini CLI | ✔ | ✔ |
| Cursor | not yet | ✔ |

Only the first few words of each prompt are kept, only on your computer, and only for a day.
Any other MCP client can run Ricky's server over stdio: `python3 ~/.funbox/app/ricky_mcp.py`.
Its tools:

| Tool | What it does |
|---|---|
| `get_my_day` | your to-dos, deadlines, calendar and quests, so the agent can plan around them |
| `add_todos` | put a plan's steps on Ricky's list (with due dates) |
| `list_todos`, `complete_todo`, `remove_todo` | keep the list tidy |
| `get_week_review` | the week in review: wins, what slipped, one suggestion, the numbers |
| `make_study_plan` | turn an exam into a spaced revision plan on the to-do list |
| `notify_me` | Ricky says it on screen and sends a desktop notification |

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
~/.funbox/app/uninstall.sh           # remove Funbox, keep your XP, diary and to-dos (or: funbox uninstall)
~/.funbox/app/uninstall.sh --purge   # also move ~/.funbox (data and saved keys) to the Trash
```

Before Funbox changes your wallpaper, theme, dock or cursor it records how they were
(`~/.funbox/restore.json`), and the uninstaller puts every one back exactly. Nothing is deleted
for good: your data stays, or goes to the Trash with `--purge`.

## Contributing

Ideas, bug reports and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) for
how to run Funbox from source without touching your own Ricky, the "safe paws" rules, and a
list of good first tasks. The roadmap is in [VISION.md](VISION.md).

### Plugins

Add quests, things Ricky says, desktop cards and reactions without changing Funbox itself:

```bash
fun plugins add examples/plugins/hello    # copies it in and asks before turning it on
fun plugins                                # list · fun plugins on|off|remove NAME
```

A plugin is one `plugin.py` file; see [examples/plugins/hello](examples/plugins/hello/plugin.py)
and the notes at the top of [plugins.py](plugins.py). Plugins are code that runs as you, so
each one stays off until you turn it on, and a broken one is skipped and logged to
`~/.funbox/plugins.log`.

### Where things live

| Path | What it is |
|---|---|
| `ricky/` | Ricky the pet: `pet.py` (window, moods, timers), `look.py` (drawing), `smarts.py` (brain, diary), `menu.py`, `server.py` (local API + start page), `chat.py`, `music.py` |
| `ui/` | The desktop layer: one file per card in `ui/cards/`, plus `sky.py`, `popups.py`, `focus.py`, `manager.py` |
| `core.py` | XP, quests, to-dos, story, settings: the shared state |
| `brain.py` | persona, diary, journal, budget; calls the chosen model |
| `providers.py` | brain providers: Gemini, Claude (Anthropic SDK), OpenAI-compatible (OpenAI, Groq, OpenRouter, Ollama, LM Studio, custom) |
| `plugins.py` | the plugin loader (quests, lines, cards, events); examples in `examples/plugins/` |
| `sorter.py`, `friends.py`, `ricky_mcp.py` | Downloads tidy, friends mode, MCP server |
| `phone.py`, `ricky/phone_ui.py` | opt-in phone reminders through ntfy |
| `voice.py`, `voice_dsp.py`, `wake_listener.py`, `ricky/voice_ui.py` | push-to-talk: record, stop on silence, local or opt-in cloud speech-to-text |
| `characters.py`, `ricky/pick_ui.py` | choose your pet: blob, cat, bunny, frog or sprout, and its name |
| `review.py`, `ricky/review_ui.py` | the weekly review: gathers the week, writes it up |
| `study.py`, `ricky/study_ui.py` | study mode: spaced revision plans, sessions as to-dos |
| `doer.py`, `ricky/doer_ui.py` | Ricky's agent loop: fenced tools, confirm cards, journal and `fun undo` |
| `agents.py`, `agent_hook.py`, `connect_agents.py` | the agent board: hooks for Claude Code, Codex, Gemini CLI; connecting and undoing them |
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
