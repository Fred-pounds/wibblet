import os
import shutil
import unittest

from tests import _TMP  # noqa: F401  (sets up the throwaway folders first)

from wibblet import core


class WibbletTest(unittest.TestCase):
    """Starts every test with an empty Wibblet home, sounds and notifications off."""

    def setUp(self):
        for d in (os.environ["WIBBLET_HOME"], os.environ["WIBBLET_DOWNLOADS"]):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d)
        core.set_setting("sounds", False)
        core.set_setting("notify", False)
