"""Choose your pet: kinds, names, colours, and the name showing up where the pet talks."""
from unittest import mock

from tests.base import WibbletTest
from wibblet import characters
from wibblet import core


class TestCharacters(WibbletTest):
    def test_default_is_ricky_with_old_skin_rules(self):
        ch = characters.current()
        self.assertEqual((ch["id"], ch["name"], ch["skin"]), ("ricky", "Ricky", "auto"))
        self.assertEqual(characters.named("Ricky says hi"), "Ricky says hi")

    def test_choose_kind_gets_its_name(self):
        ch = characters.choose(kind="cat")
        self.assertEqual((ch["id"], ch["name"], ch["skin"]), ("cat", "Mochi", "natural"))
        characters.choose(name="  Kofi   the  Cat ")
        self.assertEqual(characters.name(), "Kofi the Cat")
        characters.choose(kind="frog")  # a new kind brings its own name
        self.assertEqual(characters.name(), "Lily")
        characters.choose(kind="ricky", name="Blue")
        self.assertEqual(characters.name(), "Blue")

    def test_bad_input(self):
        for bad in ("", " ", "x" * 21, "<b>hi</b>", "{x}", "a\x00b"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                characters.choose(name=bad)
        with self.assertRaises(ValueError):
            characters.choose(kind="dragon")
        with self.assertRaises(ValueError):
            characters.choose(skin="gold")
        core.set_setting("pet", {"kind": "dragon", "skin": "gold"})  # a hand-edited file
        self.assertEqual(characters.current()["id"], "ricky")

    def test_named_everywhere(self):
        characters.choose(kind="bunny")
        self.assertEqual(characters.named("Ricky's diary. Bye Ricky! Rickyverse"),
                         "Pip's diary. Bye Pip! Rickyverse")
        core.set_setting("notify", True)
        with mock.patch.object(core, "_desktop_notify") as dn:
            core.notify("💙 Ricky", "Ricky finished your job")
        dn.assert_called_once_with("💙 Pip", "Pip finished your job")
        self.assertEqual(core.public_state()["pet_name"], "Pip")

    def test_brain_hears_the_name(self):
        from wibblet.ai import brain
        characters.choose(kind="frog", name="Kermie")
        self.assertIn("You are Kermie, a tiny round green cartoon frog", characters.named(brain.persona()))

    def test_skins_follow_level(self):
        self.assertEqual(characters.skins_for(1), ["natural"])
        self.assertEqual(characters.skins_for(8), ["natural", "bubblegum", "rainbow"])

    def test_every_kind_draws(self):
        import cairo
        import wibblet.pet  # noqa: F401
        from wibblet.pet.pick_ui import Preview
        im = cairo.ImageSurface(cairo.FORMAT_ARGB32, 130, 150)
        for k in characters.ORDER:
            for unl in ((), ("shades", "crown", "sparkles")):
                p = Preview(k)
                p.t = 1.3
                p.draw(cairo.Context(im), 130, 150, unl)
                p.mode = "sleep"
                p.draw(cairo.Context(im), 130, 150, unl)
