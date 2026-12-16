"""The desktop pet: its window, looks, moods, menu, chat windows and the local web server.

Importing this package sets up GTK first, so every module can just `from gi.repository import ...`."""
import os

os.environ.setdefault("GDK_BACKEND", "x11")
os.environ["LC_TIME"] = "en_GB.UTF-8"  # English day/month names (calendar too)

import gi  # noqa: E402

gi.require_foreign("cairo")
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")

