"""Old module names, kept working for plugins written before the code moved into the wibblet package.

A plugin from before the move may still say `from ui.card import Widget` or `import core`. Once install()
has run, each old name loads the module that replaced it (the very same module object, not a copy).
Only plugins need this: Wibblet's own code always uses the full `wibblet.` names."""
import importlib
import importlib.abc
import importlib.util
import sys

# old top-level name -> where it lives now; "ui.card" etc. follow from the package entries
MOVED = {
    "core": "wibblet.core", "characters": "wibblet.characters", "plugins": "wibblet.plugins",
    "friends": "wibblet.friends", "phone": "wibblet.phone", "review": "wibblet.review",
    "study": "wibblet.study", "sorter": "wibblet.sorter", "world": "wibblet.world",
    "writing": "wibblet.writing", "agents": "wibblet.agents", "gallery_sync": "wibblet.gallery_sync",
    "voice": "wibblet.voice", "voice_dsp": "wibblet.voice_dsp",
    "brain": "wibblet.ai.brain", "providers": "wibblet.ai.providers", "doer": "wibblet.ai.doer",
    "ui": "wibblet.widgets", "ricky": "wibblet.pet",
}


def new_name(old):
    """'ui.card' -> 'wibblet.widgets.card'; None for names that never moved."""
    top, _, rest = old.partition(".")
    if top not in MOVED:
        return None
    return MOVED[top] + ("." + rest if rest else "")


class _Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        new = new_name(name)
        if new is None or importlib.util.find_spec(new) is None:
            return None
        return importlib.util.spec_from_loader(name, self, is_package=name.split(".")[0] in ("ui", "ricky"))

    def create_module(self, spec):
        return importlib.import_module(new_name(spec.name))

    def exec_module(self, module):
        pass  # already loaded under its new name


_FINDER = _Finder()


def install():
    """Let old names resolve (safe to call more than once). It goes first in the search: otherwise Python
    would find ui/card.py's file inside the widgets folder and load a second, separate copy of it."""
    if _FINDER not in sys.meta_path:
        sys.meta_path.insert(0, _FINDER)
