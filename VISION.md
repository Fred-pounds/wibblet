# Where Wibblet is going: an agent-first desktop with a pet's face

> **Today:** your computer is a pile of folders and apps, and you dig through them.
> **Tomorrow:** you tell your wibblet what you want, and it does the digging, shows you what it did, and lets you undo it.

Wibblet started as a cartoon desktop with a pet. The interesting part turned out to be your wibblet
itself. It already knows your day, your to-dos, your deadlines and your mood, and other AI
agents can already send it work. The next step is to let it *act*.

## The idea in one line

**Your wibblet is the front door to your computer.** Instead of opening a file manager, a terminal
and five apps, you ask your wibblet:

- "Find the PDF my lecturer sent last week and open it."
- "Clean up my Downloads, but keep anything from this month."
- "Open my-app, pull, and run the tests."
- "What did I work on yesterday? Write my standup."
- "Remind me to submit the assignment on Friday, and block 2 hours tomorrow for it."
- "My laptop is slow, what's eating it?"

It answers like a pet (short, warm, a little silly), but under the hood it's an agent with tools.

## Why a pet, and not just another assistant window?

1. **Trust through visibility.** Your wibblet *walks over* to a folder, carries files, shows a little
   progress bubble. You can see what the agent is doing instead of it happening invisibly.
2. **Ambient, not a chat box.** Most of the time it's just there. It speaks up when something
   matters: a deadline, a failed build, a finished job, a file you'll need for the meeting in 10 min.
3. **A hub for other agents.** Claude Code, Cursor, CI and scripts already report to it
   (MCP + hooks). It becomes the one friendly place where all your agents' to-dos and
   notifications land, and where you answer them.
4. **Habits stick when there's a character.** Quests, XP, the diary and the journal keep people
   coming back, which is what makes a desktop agent actually get used.

## Design principles (the "safe paws" rules)

| Rule | What it means in practice |
|---|---|
| **Ask before anything you can't take back** | Reading, searching, opening: just do it. Moving, renaming, running commands, sending: show the plan and wait for a click. Deleting: only to Trash, never permanent. |
| **Everything is undoable** | Every action goes in a journal (`~/.wibblet/actions.log`) with an undo recipe, like the Downloads sorter already does. `fun undo` reverts the last job. |
| **Fenced playground** | Your wibblet only touches folders you allow (Home by default, never system folders, never `.ssh`, keyrings or password stores). |
| **Local first, private by default** | Activity data, diary and journal never leave the machine except in the prompt to the model you chose. Support local models (Ollama) so it can run fully offline. |
| **Bring your own brain** | Gemini, Claude, OpenAI, Groq, OpenRouter, Ollama, LM Studio or any OpenAI-compatible server, behind one interface, with the user's own key. |
| **No secrets, ever** | Your wibblet never types passwords, API keys or payment details. It asks you to. |

## How it works (architecture sketch)

```
 you ─┬─ talk / click ──► your wibblet (pet UI: desktop, top bar, chat, VS Code, browser)
      │                        │
      │                        ▼
      │                  Agent loop (plan → confirm → act → report)
      │                        │  uses a model with tool/function calling
      │                        ▼
      │          ┌──────── Tools (each with a risk level) ────────┐
      │          │ files: search, read, open, move→trash, rename  │
      │          │ apps: open app/url, focus window               │
      │          │ shell: run allow-listed commands (+ confirm)   │
      │          │ projects: git status/pull, run tests           │
      │          │ life: to-dos, calendar, reminders, focus timer │
      │          │ system: battery, disk, CPU hogs                │
      │          └────────────────────────────────────────────────┘
      │                        │
      │                  Action journal (undo) + permission fence
      │
 other agents ──► MCP server / hooks ──► your wibblet's inbox (to-dos, "needs you", "done")
```

## The board

Wibblet is **your personal desktop pet that gets things done**. Every card below either makes it more
*yours* (personal, private, fun to have around) or makes it better at *getting things done* (safely and
undoably). If an idea does neither, it waits.

### 🚀 Now: launch (this week)
- [ ] Push the dark-mode fix and point the `v1.0.0` tag at it (or release it as `v1.0.1`)
- [ ] Publish the GitHub release with the `.deb` and the wheel
- [ ] Put the launch video at the top of the README; set the social preview image and repo topics
- [ ] Try a clean install on a fresh Ubuntu VM, and on one non-GNOME desktop (KDE or XFCE)
- [ ] Discussions: welcome post, categories (Announcements, Ideas, Q&A, Show and tell), and a pinned
      "What should your wibblet do next?"
- [ ] Issue templates (bug report, idea), plus 5 labelled `good first issue`s for new contributors
- [ ] Pin an issue "Want Wibblet on Mac or Windows? 👍 this", so everyone who asks becomes the
      launch list for the port
- [ ] Post the launch (plan and captions in [docs/promo/LAUNCH.md](docs/promo/LAUNCH.md))

### 🔜 Next: Windows and macOS, then even more done (the next 1–2 months)
- [ ] **Windows and macOS, first.** Most people who want a wibblet aren't on Linux. Keep the Python
      core (agent loop, brains, reminders, study plans, voice, MCP: it already runs anywhere) and move the
      pet into a Qt (PySide6) window, which can float on top on all three systems; the pet's existing
      drawing code paints straight into it. In order:
  - [ ] The pet window, chat, to-dos, reminders and "do things" on Windows and macOS (start testing on
        Mac: it's strict about the mic and window permissions, and many Claude Code users are there)
  - [ ] Per-OS pieces: notifications, autostart, the talk hotkey, mic recording, which app is in front
  - [ ] Voice and the agent board
  - [ ] Installers: a signed `.dmg` and a Windows installer, plus the same first-run "pick and name your pet"
  - [ ] The desktop cards later; the full desktop makeover stays the Linux "deluxe" edition
- [ ] **Find that file, properly:** a local index of file names and text in Home (never uploaded), so
      "the PDF my lecturer sent last week" is found instantly, even with a fuzzy description
- [ ] **Project tools:** open a project, `git pull`, run the tests, summarise what changed since yesterday
- [ ] **More everyday jobs:** rename screenshots sensibly, find duplicates (to Trash, undoable),
      zip and unzip, "what's filling up my disk?"
- [ ] **`fun share`:** a cute card of your pet (name, creature, level) that people post, so every
      user spreads the word
- [ ] **Pick a good local model:** test which small models handle tool calling well on a normal laptop,
      and recommend one in setup
- [ ] **Translations** (left out of v1.0): start with the languages new users ask for
- [ ] **Easier to install:** AUR and a PPA first; Flathub only if the floating pet can live with the sandbox
- [ ] **Wayland-native windows** where the desktop allows it (today: XWayland plus a GNOME extension)

### 🌱 Later: everywhere, and more connected
- [ ] **Your wibblet as an MCP client:** it can use your other tools (calendar, email, GitHub), with the
      same ask-first and undo rules
- [ ] **Hand-off:** "this is big, let me ask Claude Code" starts a coding agent and tracks it on the board
- [ ] **Made by the community:** new creatures as small plugin files, plus skins, places and stories;
      a monthly creature contest
- [ ] **Streamer mode:** an OBS overlay where the pet reacts to chat and focus timers
- [ ] **Friends mode, polished:** visiting a friend's desktop as a highlight people talk about
- [ ] Optional, clearly opt-in screen-time insights

### ✅ Done in v1.0
- [x] Choose your pet (blob, cat, bunny, frog or sprout) and name it anything
- [x] Ask it to do things: a fenced agent loop with ask-first cards, Trash instead of delete, and `fun undo`
- [x] Voice: push-to-talk (Super+Alt+R) and "Hey <name>", offline speech-to-text, optional spoken replies
- [x] Reminders, including on your phone through ntfy (only when you're away; details can be hidden)
- [x] Study mode: exams become spaced revision plans with daily nudges
- [x] Weekly review every Sunday: wins, what slipped, one suggestion
- [x] Agent board: Claude Code, Codex and Gemini CLI report to your wibblet; MCP tools for agents
- [x] Your day at a glance: to-dos, deadlines, calendar (ICS link), quests, focus timer
- [x] Bring your own brain: Gemini, Claude, OpenAI-compatible, Groq, OpenRouter, Ollama, LM Studio
- [x] Install choices (pet, widgets, full) and an uninstall that restores the desktop exactly
- [x] `.deb` and pipx packages with a `wibblet` launcher; upgrade from Funbox keeps your pet
- [x] Settings window and first-run setup; dark mode by default
- [x] Launch video and launch plan

### 📈 How we'll know it's working
- 100 GitHub stars and 50 people who post their wibblet's name in Discussions
- The first pull request from someone else
- People asking for a feature we hadn't thought of (that's the next card on the board)

## Open questions
- Which model is "good enough" for local tool calling on a normal laptop?
- How chatty should your wibblet be by default? (Probably: very quiet, opt into more.)
- How do we show a multi-step plan in a way that's cute *and* clear?
