"""Wibblet: the desktop pet's code.

    wibblet/            what the app is made of (imported, never run directly)
      core.py           XP, quests, to-dos, settings: the shared state everything else uses
      characters.py     the pet you chose and the name you gave it
      writing.py        My Writing (diary, poems, blog drafts), private and optionally locked
      study.py, review.py, sorter.py, phone.py, friends.py, agents.py, plugins.py, world.py, ...
      voice.py          speech to text and back; voice_dsp.py is the audio maths the wake word shares
      ai/               the brain: providers.py (which AI), brain.py (chat), doer.py (jobs it does for you)
      pet/              the pet window, its looks, menu, chat and the local web server
      widgets/          the desktop cards, the sky layer and pop-ups

The programs you run (pet.py, widgets.py, fun.py, ...) sit next to this folder.
Keep this file light: the wake-word listener imports wibblet.voice_dsp on a separate Python."""
import os

APP_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))  # pet.py, startpage/, VERSION live here
