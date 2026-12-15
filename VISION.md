# Where Ricky is going: an agent-first desktop with a pet's face

> **Today:** your computer is a pile of folders and apps, and you dig through them.
> **Tomorrow:** you tell Ricky what you want, and he does the digging, shows you what he did, and lets you undo it.

Funbox started as a cartoon desktop with a pet. The interesting part turned out to be Ricky
himself. He already knows your day, your to-dos, your deadlines and your mood, and other AI
agents can already send him work. The next step is to let him *act*.

## The idea in one line

**Ricky is the front door to your computer.** Instead of opening a file manager, a terminal
and five apps, you ask Ricky:

- "Find the PDF my lecturer sent last week and open it."
- "Clean up my Downloads, but keep anything from this month."
- "Open my-app, pull, and run the tests."
- "What did I work on yesterday? Write my standup."
- "Remind me to submit the assignment on Friday, and block 2 hours tomorrow for it."
- "My laptop is slow, what's eating it?"

He answers like a pet (short, warm, a little silly), but under the hood he's an agent with tools.

## Why a pet, and not just another assistant window?

1. **Trust through visibility.** Ricky *walks over* to a folder, carries files, shows a little
   progress bubble. You can see what the agent is doing instead of it happening invisibly.
2. **Ambient, not a chat box.** Most of the time he's just there. He speaks up when something
   matters: a deadline, a failed build, a finished job, a file you'll need for the meeting in 10 min.
3. **A hub for other agents.** Claude Code, Cursor, CI and scripts already report to him
   (MCP + hooks). He becomes the one friendly place where all your agents' to-dos and
   notifications land, and where you answer them.
4. **Habits stick when there's a character.** Quests, XP, the diary and the journal keep people
   coming back, which is what makes a desktop agent actually get used.

## Design principles (the "safe paws" rules)

| Rule | What it means in practice |
|---|---|
| **Ask before anything you can't take back** | Reading, searching, opening: just do it. Moving, renaming, running commands, sending: show the plan and wait for a click. Deleting: only to Trash, never permanent. |
| **Everything is undoable** | Every action goes in a journal (`~/.funbox/actions.log`) with an undo recipe, like the Downloads sorter already does. `fun undo` reverts the last job. |
| **Fenced playground** | Ricky only touches folders you allow (Home by default, never system folders, never `.ssh`, keyrings or password stores). |
| **Local first, private by default** | Activity data, diary and journal never leave the machine except in the prompt to the model you chose. Support local models (Ollama) so it can run fully offline. |
| **Bring your own brain** | Gemini, Claude, OpenAI, Groq, OpenRouter, Ollama, LM Studio or any OpenAI-compatible server, behind one interface, with the user's own key. |
| **No secrets, ever** | Ricky never types passwords, API keys or payment details. He asks you to. |

## How it works (architecture sketch)

```
 you ─┬─ talk / click ──► Ricky (pet UI: desktop, top bar, chat, VS Code, browser)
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
 other agents ──► MCP server / hooks ──► Ricky's inbox (to-dos, "needs you", "done")
```

## Roadmap

### Phase 0: make it shareable (now)
- [x] No personal data in the code; city, local flavour and "about me" are settings
- [x] Single `install.sh`, `uninstall.sh`
- [ ] Fresh screenshots + a 60-second demo video
- [x] Settings window (city, brain, dark mode, privacy) instead of only `fun` commands
- [ ] Optional, clearly opt-in screen-time tracking

### Phase 1: fix the gaps
- [x] Split `widgets.py` (3,000 lines) and `pet.py` into the `ui/` and `ricky/` packages; add a test suite
- [x] One brain interface with Gemini, Claude, OpenAI-compatible and Ollama backends
- [ ] Wayland-native windows where possible (today: XWayland + a GNOME extension)
- [x] Packaging: `.deb` and `pipx` (a `funbox` launcher that sets each user up). Flatpak later: a pet that floats over the desktop fights its sandbox
- [x] First-run setup wizard (name, city, brain, which features to turn on)
- [x] Install choices (pet / widgets / full) and an uninstall that restores the desktop exactly

### Phase 2: the agentic pet
- [x] Opt-in phone reminders through ntfy (only reminders, only when away, details can be hidden)
- [x] Weekly review every Sunday: wins, what slipped, one suggestion (`fun review`, `get_week_review`)
- [x] Study mode: exams become spaced revision plans (to-dos, 📚 quest, nudges, `make_study_plan` for agents)
- [x] Agent board: Claude Code, Codex and Gemini CLI report to Ricky (working / needs you / done)
- [x] Agent loop with tool calling, a confirmation card for risky steps, and live progress on the pet
- [ ] File tools: semantic "find that file" over Home (local index, no upload)
- [ ] Project tools: open, pull, test, summarise what changed
- [x] Action journal + `fun undo` for every tool
- [ ] Ricky as an MCP *client* too: he can call your other MCP servers (calendar, email, GitHub)
- [ ] Hand-off: "this is big, let me ask Claude Code" → starts a coding agent and tracks it

### Phase 3: everywhere
- [ ] Cross-platform core (Tauri or similar) so Ricky runs on Windows and macOS
- [ ] Keep the full Funbox desktop theme as the Linux "deluxe" experience
- [x] Voice: push-to-talk, offline speech-to-text (or your brain's Whisper), replies read aloud
- [x] Choose your pet: blob, cat, bunny, frog or sprout, with any name
- [ ] Skins, places and stories made by the community

## Open questions
- Which model is "good enough" for local tool calling on a normal laptop?
- How chatty should Ricky be by default? (Probably: very quiet, opt into more.)
- How do we show a multi-step plan in a way that's cute *and* clear?
