# Contributing to Funbox

Thanks for wanting to make Ricky better! 💙 Bug reports, ideas, art, translations and code are all
welcome. You don't need to be an expert: plenty of the tasks below are small.

## Run it from source without touching your own Ricky

Funbox keeps everything in `~/.funbox`. Point it somewhere else while you work, and give your copy
its own port so it doesn't fight an installed Ricky:

```bash
git clone <this repo> funbox && cd funbox
export FUNBOX_HOME=/tmp/funbox-dev FUNBOX_PORT=7790 FUNBOX_PET_URL=http://127.0.0.1:7790
python3 tools/demo_profile.py      # optional: a made-up user with to-dos, quests and a diary
python3 pet.py                     # Ricky
python3 widgets.py                 # the desktop cards (in another terminal)
python3 fun.py                     # the CLI
```

## Tests

```bash
python3 -m unittest                         # the whole suite, a few seconds, no network
python3 tools/check_names.py $(git ls-files '*.py')   # catches undefined names
```

Tests use the standard library only and never touch your real `~/.funbox`, your desktop
settings or the network (providers are tested against a fake local server). GitHub runs the same
checks on every push and pull request (`.github/workflows/tests.yml`).

For README pictures, use `tools/demo_profile.py` and `tools/shoot.py` in a nested X server
(`Xephyr :7`), so no personal data ends up in a screenshot.

## Where things live

See the table in the [README](README.md#where-things-live). In short: `ricky/` is the pet,
`ui/` the desktop cards, `core.py` the XP/quests/to-dos, `brain.py` + `providers.py` the AI,
`plugins.py` the add-on system, `startpage/` the web pages and games.

## The "safe paws" rules

Funbox runs on people's own computers, so a few rules are not up for debate. Read the full
version in [VISION.md](VISION.md#design-principles-the-safe-paws-rules).

- **Never delete for good.** Move to the Trash (`gio trash`) and keep an undo.
- **Ask before anything you can't take back.** Reading is fine; changing things needs a click.
- **Local first.** Data stays in `~/.funbox`. The only thing that leaves is the prompt to the AI
  provider the user chose.
- **No secrets in URLs or logs.** API keys live in `~/.funbox/secrets` (0600) and go in headers.
  Errors never print a key.
- **Never read window titles, file contents or screenshots** for activity tracking: only the
  *kind* of app.
- **Every desktop change is undoable.** Record the old value first (`snapshot.py`) so the
  uninstaller can put it back.

## Style

- Python 3 standard library + GTK 3 (PyGObject) + cairo. Please don't add dependencies without
  opening an issue first; installing Funbox should stay one command.
- Friendly, plain English in everything Ricky says. Short sentences, an emoji or two at most.
- Keep functions small and comment the *why*, not the *what*.
- Add or update a test for anything you change in `core.py`, `brain.py`, `providers.py`,
  `plugins.py`, `sorter.py` or the local server.

## Pull request checklist

- [ ] `python3 -m unittest` passes
- [ ] New behaviour has a test (or a note on how you checked it by hand)
- [ ] Follows the safe paws rules above
- [ ] README / VISION updated if users will notice the change

## Write a plugin instead

Many ideas don't need to change Funbox at all. A plugin can add quests, things Ricky says,
desktop cards and reactions to events. Start from [examples/plugins/hello](examples/plugins/hello/plugin.py)
and read the top of [plugins.py](plugins.py). Share yours in an issue and we may list it.

## Good first tasks

| Task | Where | Size |
|---|---|---|
| Try Funbox on KDE, XFCE, Cinnamon or MATE and report what works | issues | tiny |
| A flavour pack for your country (local slang + public holidays) | `brain.py` `FLAVOURS`, `ricky/config.py` `holiday()` | small |
| Ship the Fredoka font with the app instead of loading it from Google Fonts (privacy) | `startpage/` | small |
| A plugin: football scores card, prayer times, water tracker, study timer stats... | `examples/plugins/` | small |
| A new mini-game | `startpage/play/` (copy `bubble.html`) | medium |
| A new place on Ricky's Journey | `desktop/places.py` | medium |
| Ricky without a compositor: shape the window so there's no black box on plain X11 | `ricky/pet.py` | medium |
| Move Ricky's lines into one file, ready for translations | `ricky/config.py` `LINES` | medium |
| Native Wayland on KDE / wlroots with gtk-layer-shell | `ricky/`, `ui/` | large |
| A new creature to choose (owl? hedgehog? snail?) | `characters.py`, `ricky/look.py` `_creature_back` | small |
| Flatpak or Snap (Ricky floats over the desktop, so the sandbox needs care) | `packaging/` | large |

Not sure where to start? Open an issue and say hi. Ricky will be thrilled. 🫧
