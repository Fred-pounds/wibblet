import os
import time

from tests.base import WibbletTest
from wibblet import sorter


def make(name, age=600):
    p = os.path.join(os.environ["WIBBLET_DOWNLOADS"], name)
    with open(p, "w") as f:
        f.write("x")
    t = time.time() - age
    os.utime(p, (t, t))
    return p


class TestSorter(WibbletTest):
    def setUp(self):
        super().setUp()
        self._settle = sorter.SETTLE
        sorter.SETTLE = 0  # a test can't backdate a file's change time, so skip the 2-minute wait

    def tearDown(self):
        sorter.SETTLE = self._settle

    def test_folder_for(self):
        self.assertEqual(sorter.folder_for("Notes.PDF"), "Documents")
        self.assertEqual(sorter.folder_for("song.mp3"), "Audio")
        self.assertEqual(sorter.folder_for("backup.tar.gz"), "Archives")
        self.assertIsNone(sorter.folder_for("movie.mp4.crdownload"))  # still downloading
        self.assertIsNone(sorter.folder_for(".hidden.pdf"))
        self.assertIsNone(sorter.folder_for("README"))

    def test_tidy_and_undo_put_everything_back(self):
        a, b = make("a.pdf"), make("b.png")
        make("c.pdf.part")
        counts = sorter.tidy(new_only=False)
        self.assertEqual(counts, {"Documents": 1, "Images": 1})
        self.assertFalse(os.path.exists(a))
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(a), "Documents", "a.pdf")))
        self.assertEqual(sorter.undo(), 2)
        self.assertTrue(os.path.exists(a) and os.path.exists(b))

    def test_fresh_files_are_left_alone(self):
        sorter.SETTLE = 120
        make("new.pdf", age=5)  # may still be downloading
        self.assertEqual(sorter.tidy(new_only=False), {})

    def test_name_clash_gets_a_number(self):
        d = os.environ["WIBBLET_DOWNLOADS"]
        os.makedirs(os.path.join(d, "Documents"))
        open(os.path.join(d, "Documents", "a.pdf"), "w").close()
        make("a.pdf")
        sorter.tidy(new_only=False)
        self.assertTrue(os.path.exists(os.path.join(d, "Documents", "a (2).pdf")))

    def test_never_deletes(self):
        for i in range(5):
            make(f"f{i}.zip")
        sorter.tidy(new_only=False)
        found = sum(len(fs) for _, _, fs in os.walk(os.environ["WIBBLET_DOWNLOADS"]))
        self.assertEqual(found, 5)
