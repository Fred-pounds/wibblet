# Contributing to Wibblet

Thanks for wanting to make your wibblet better! 💙 Bug reports, ideas, art, translations and code are all
welcome. You don't need to be an expert: plenty of the tasks below are small.

## Run it from source without touching your own Wibblet

Wibblet keeps everything in `~/.wibblet`. Point it somewhere else while you work, and give your copy
its own port so it doesn't fight an installed Wibblet:

```bash
git clone https://github.com/Fred-pounds/wibblet.git && cd wibblet
export WIBBLET_HOME=/tmp/wibblet-dev WIBBLET_PORT=7790 WIBBLET_PET_URL=http://127.0.0.1:7790
python3 tools/demo_profile.py      # optional: a made-up user with to-dos, quests and a diary
bin/pet.py                         # your wibblet
bin/widgets.py                     # the desktop cards (in another terminal)
bin/fun.py                         # the CLI
```

## Tests

```bash
python3 -m unittest                         # the whole suite, a few seconds, no network
python3 tools/check_names.py $(git ls-files '*.py')   # catches undefined names and unused imports
```

Tests use the standard library only and never touch your real `~/.wibblet`, your desktop
settings or the network (providers are tested against a fake local server). GitHub runs the same
checks on every push and pull request (`.github/workflows/tests.yml`).

For README pictures, use `tools/demo_profile.py` and `tools/shoot.py` in a nested X server
(`Xephyr :7`), so no personal data ends up in a screenshot.

## Where things live

See the table in the [README](README.md#where-things-live). In short: all the code is in the `wibblet/`
package. `wibblet/pet/` is the pet, `wibblet/widgets/` the desktop cards, `wibblet/core.py` the
XP/quests/to-dos, `wibblet/ai/` the AI, `wibblet/agents/` the agent board and MCP server,
`wibblet/plugins.py` the add-on system and `wibblet/startpage/` the web pages and games.

The programs you run are in `bin/`, and each one only starts a `main()` from `wibblet/`. To add one,
write the `main()` in the package and copy any `bin/` file. The installer and uninstaller are in
`scripts/`, and the GNOME, VS Code and Chrome add-ons in `addons/`. Nothing else goes at the top of the
repo, and a test checks this.

Inside `wibblet/`, always import with the full name (`from wibblet import core`,
`from wibblet.pet.chat import ChatWindow`). The tests check that every import points at a real module
and that none is unused.

## The "safe paws" rules

Wibblet runs on people's own computers, so a few rules are not up for debate. Read the full
version in [VISION.md](docs/VISION.md#design-principles-the-safe-paws-rules).

- **Never delete for good.** Move to the Trash (`gio trash`) and keep an undo.
- **Ask before anything you can't take back.** Reading is fine; changing things needs a click.
- **Local first.** Data stays in `~/.wibblet`. The only thing that leaves is the prompt to the AI
  provider the user chose.
- **No secrets in URLs or logs.** API keys live in `~/.wibblet/secrets` (0600) and go in headers.
  Errors never print a key.
- **Never read window titles, file contents or screenshots** for activity tracking: only the
  *kind* of app.
- **Every desktop change is undoable.** Record the old value first (`wibblet/snapshot.py`) so the
  uninstaller can put it back.

## Style

- Python 3 standard library + GTK 3 (PyGObject) + cairo. Please don't add dependencies without
  opening an issue first; installing Wibblet should stay one command.
- Friendly, plain English in everything your wibblet says. Short sentences, an emoji or two at most.
- Keep functions small and comment the *why*, not the *what*.
- Add or update a test for anything you change in `wibblet/core.py`, `wibblet/ai/`,
  `wibblet/plugins.py`, `wibblet/sorter.py` or the local server.

## Pull request checklist

- [ ] `python3 -m unittest` passes
- [ ] New behaviour has a test (or a note on how you checked it by hand)
- [ ] Follows the safe paws rules above
- [ ] README / VISION updated if users will notice the change

## Write a plugin instead

Many ideas don't need to change Wibblet at all. A plugin can add quests, things your wibblet says,
desktop cards and reactions to events. Start from [examples/plugins/hello](examples/plugins/hello/plugin.py)
and read the top of [wibblet/plugins.py](wibblet/plugins.py). Share yours in an issue and we may list it.

## Good first tasks

| Task | Where | Size |
|---|---|---|
| Try Wibblet on KDE, XFCE, Cinnamon or MATE and report what works | issues | tiny |
| A flavour pack for your country (local slang + public holidays) | `wibblet/ai/brain.py` `FLAVOURS`, `wibblet/pet/config.py` `holiday()` | small |
| A plugin: football scores card, prayer times, water tracker, study timer stats... | `examples/plugins/` | small |
| A new mini-game | `wibblet/startpage/play/` (copy `bubble.html`) | medium |
| A new place on the Journey | `desktop/places.py` | medium |
| Your wibblet without a compositor: shape the window so there's no black box on plain X11 | `wibblet/pet/pet.py` | medium |
| Move your wibblet's lines into one file, ready for translations | `wibblet/pet/config.py` `LINES` | medium |
| Native Wayland on KDE / wlroots with gtk-layer-shell | `wibblet/pet/`, `wibblet/widgets/` | large |
| A new creature to choose (owl? hedgehog? snail?) | `wibblet/characters.py`, `wibblet/pet/look.py` `_creature_back` | small |
| Flatpak or Snap (Your wibblet floats over the desktop, so the sandbox needs care) | `packaging/` | large |

Not sure where to start? Open an issue and say hi. Your wibblet will be thrilled. 🫧
