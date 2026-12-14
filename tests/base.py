import os
import shutil
import unittest

from tests import _TMP  # noqa: F401  (sets up the throwaway folders first)

import core


class FunboxTest(unittest.TestCase):
    """Starts every test with an empty Funbox home, sounds and notifications off."""

    def setUp(self):
        for d in (os.environ["FUNBOX_HOME"], os.environ["FUNBOX_DOWNLOADS"]):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d)
        core.set_setting("sounds", False)
        core.set_setting("notify", False)
