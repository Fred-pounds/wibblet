"""Desktop detection and fallbacks that let Ricky run outside GNOME."""
import os
from unittest import mock

from tests.base import WibbletTest
from wibblet.pet import sensors


class TestSensors(WibbletTest):
    def test_session_names(self):
        cases = {"ubuntu:GNOME": "gnome", "KDE": "kde", "XFCE": "xfce", "X-Cinnamon": "cinnamon", "MATE": "mate",
                 "Unity": "gnome", "Hyprland": "hyprland", "": "unknown"}
        for desk, want in cases.items():
            with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": desk, "DESKTOP_SESSION": "",
                                              "XDG_SESSION_TYPE": "x11", "WAYLAND_DISPLAY": ""}):
                self.assertEqual(sensors.session()[0], want, desk)

    def test_terminal_uses_whatever_is_installed(self):
        with mock.patch("shutil.which", side_effect=lambda n: "/usr/bin/konsole" if n == "konsole" else None):
            self.assertEqual(sensors.terminal(["fun"]), ["konsole", "-e", "fun"])
        with mock.patch("shutil.which", return_value=None):
            self.assertIsNone(sensors.terminal(["fun"]))

    def test_missing_gnome_setting_is_none_not_a_crash(self):
        self.assertIsNone(sensors.gnome_setting("org.example.not.a.schema"))

    def test_clear_message_without_xwayland(self):
        with mock.patch.dict(os.environ, {"GDK_BACKEND": "x11", "DISPLAY": "", "WAYLAND_DISPLAY": "wayland-0"}):
            with self.assertRaises(SystemExit) as e:
                sensors.need_x11()
            self.assertIn("XWayland", str(e.exception.code))
