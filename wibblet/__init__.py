"""Wibblet: the desktop pet's code.

    bin/                the programs you run (pet.py, widgets.py, fun.py, the agent hooks...): each only
                        starts a main() from here
    wibblet/            what the app is made of
      core.py           XP, quests, to-dos, settings: the shared state everything else uses
      characters.py     the pet you chose and the name you gave it
      writing.py        My Writing (diary, poems, blog drafts), private and optionally locked
      study.py, review.py, sorter.py, phone.py, friends.py, plugins.py, world.py, ...
      cli.py            the `fun` command;  arcade.py, the terminal game;  launcher.py, the `wibblet` command
      snapshot.py       remembers your desktop look so uninstalling puts it back
      voice.py          speech to text and back; voice_dsp.py is the audio maths wake_listener.py shares
      agents/           the agent board, the agents' hook, connecting them, and the MCP server
      ai/               the brain: providers.py (which AI), brain.py (chat), doer.py (jobs it does for you)
      pet/              the pet window, its looks, menu, chat and the local web server
      widgets/          the desktop cards, the sky layer and pop-ups
      startpage/        the start page, My Writing and the Fun Zone games (served by pet/server.py)

Keep this file light: the wake-word listener imports wibblet.voice_dsp on a separate Python."""
import os

PACKAGE_DIR = os.path.dirname(os.path.realpath(__file__))  # VERSION and startpage/ live here
APP_DIR = os.path.dirname(PACKAGE_DIR)                    # bin/ and scripts/ live here
