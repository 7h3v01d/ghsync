# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
0.8.0: the project list can be sorted (order added, or A-Z), filtered, and the sidebar
resized. Display only: a row always opens the project it shows.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_gui_projects as tgp  # noqa: E402 - module import, so its tests aren't collected twice
import ghsync_projects as gp  # noqa: E402

HAVE_QT = tgp.HAVE_QT
if HAVE_QT:
    from PyQt6.QtCore import QSettings, Qt


@unittest.skipUnless(HAVE_QT, "PyQt6 not installed")
class TestProjectList(tgp.GuiBase):
    NAMES = ["zulu", "Alpha", "mike10", "mike2", "bravo"]

    def setup_list(self):
        roots = [self.project(n, {"f.txt": n}, sync=False) for n in self.NAMES]
        w = self.open(roots[0])
        for r in roots[1:]:
            w.add_project_path(r)
        self.wait_idle(w)
        return w, dict(zip(self.NAMES, roots))

    def shown(self, w):
        t = w.proj_table
        return [t.item(r, 0).text() for r in range(t.rowCount())]

    def test_default_is_the_order_added(self):
        w, _ = self.setup_list()
        self.assertEqual(self.shown(w), self.NAMES)
        self.assertTrue(w.sort_added.isChecked())

    def test_a_to_z_is_case_insensitive_and_natural(self):
        w, _ = self.setup_list()
        w.set_project_sort("name")
        self.assertEqual(self.shown(w), ["Alpha", "bravo", "mike2", "mike10", "zulu"])
        self.assertTrue(w.sort_name.isChecked())
        self.assertFalse(w.sort_added.isChecked())
        w.set_project_sort("added")
        self.assertEqual(self.shown(w), self.NAMES)

    def test_sorting_never_changes_the_saved_list(self):
        w, roots = self.setup_list()
        w.set_project_sort("name")
        self.assertEqual([e["name"] for e in gp.load_registry()], self.NAMES)

    def test_a_sorted_row_opens_the_project_it_shows(self):
        w, roots = self.setup_list()
        w.set_project_sort("name")
        row = self.shown(w).index("mike10")
        w._project_clicked(row, 0)
        self.wait_idle(w)
        self.assertEqual(os.path.normcase(w.root), os.path.normcase(os.path.realpath(roots["mike10"])))

    def test_right_click_on_a_sorted_row_targets_that_project(self):
        w, roots = self.setup_list()
        w.set_project_sort("name")
        t = w.proj_table
        row = self.shown(w).index("bravo")
        self.assertEqual(os.path.normcase(t.item(row, 0).data(Qt.ItemDataRole.UserRole)),
                         os.path.normcase(os.path.realpath(roots["bravo"])))

    def test_sort_choice_survives_a_restart(self):
        w, _ = self.setup_list()
        w.set_project_sort("name")
        w._quitting = True
        w.close()
        w2 = self.open()
        self.wait_idle(w2)
        self.assertTrue(w2.sort_name.isChecked())
        self.assertEqual(self.shown(w2)[0], "Alpha")

    def test_status_refresh_keeps_the_order(self):
        w, _ = self.setup_list()
        w.set_project_sort("name")
        w.check_all()
        self.wait_idle(w)
        self.assertEqual(self.shown(w), ["Alpha", "bravo", "mike2", "mike10", "zulu"])

    def test_filter_by_name_or_folder_and_count(self):
        w, roots = self.setup_list()
        w.proj_filter.setText("MIKE")
        self.assertEqual(self.shown(w), ["mike10", "mike2"])
        self.assertEqual(w.proj_count.text(), "2 OF 5")
        w.proj_filter.setText(os.path.basename(os.path.dirname(roots["zulu"])))   # folder path match
        self.assertEqual(len(self.shown(w)), 5)
        w.proj_filter.setText("nothing-matches")
        self.assertEqual(self.shown(w), [])
        self.assertEqual(w.proj_count.text(), "0 OF 5")
        w.proj_filter.clear()
        self.assertEqual(self.shown(w), self.NAMES)
        self.assertEqual(w.proj_count.text(), "5")

    def test_a_filtered_row_opens_the_project_it_shows(self):
        w, roots = self.setup_list()
        w.proj_filter.setText("bravo")
        w._project_clicked(0, 0)
        self.wait_idle(w)
        self.assertEqual(os.path.normcase(w.root), os.path.normcase(os.path.realpath(roots["bravo"])))

    def test_hidden_open_project_cannot_be_removed_by_accident(self):
        w, _ = self.setup_list()                       # zulu is open
        w.proj_filter.setText("alpha")
        self.assertFalse(w.b_remove.isEnabled())       # REMOVE acts on the selected visible row only

    def test_full_name_and_folder_in_the_tooltip(self):
        w, roots = self.setup_list()
        tip = w.proj_table.item(0, 0).toolTip().splitlines()
        self.assertEqual(tip[0], "zulu")                      # the full name, on its own line
        self.assertEqual(tip[1], os.path.realpath(roots["zulu"]))

    def shown_at(self, w, width):
        w.resize(width, 800)
        w.show()
        for _ in range(30):
            self.app.processEvents()

    def test_sidebar_is_resizable_and_remembered(self):
        w, _ = self.setup_list()
        self.shown_at(w, 1600)
        w.side_split.setSizes([520, 1000])
        w.side_split.splitterMoved.emit(520, 1)
        self.assertEqual(int(QSettings("ghsync", "gui").value("sidebar_width")), w.side_split.sizes()[0])
        saved = w.side_split.sizes()[0]
        self.assertGreater(saved, 300)
        w._quitting = True
        w.close()
        for width in (1100, 1400, 1920, 2400):
            w2 = self.open()
            self.shown_at(w2, width)
            sp = w2.side_split
            # Room the sidebar can have while the main panel keeps its minimum width. That
            # minimum depends on the platform's fonts (wider on Windows), so it's measured,
            # not assumed: the saved width comes back exactly when it fits, else the most that fits.
            main = sp.widget(1)
            room = sp.width() - sp.handleWidth() - max(main.minimumSizeHint().width(), main.minimumWidth())
            self.assertEqual(sp.sizes()[0], max(self.gui.SIDEBAR_MIN, min(saved, room)), width)
            w2._quitting = True
            w2.close()
        w3 = self.open()
        self.shown_at(w3, 2400)                      # plenty of room on any platform
        self.assertEqual(w3.side_split.sizes()[0], saved)

    def test_saved_width_is_kept_within_limits(self):
        QSettings("ghsync", "gui").setValue("sidebar_width", 99999)
        w = self.open(self.project("one", {"f.txt": "1"}, sync=False))
        self.assertLessEqual(w.side_split.sizes()[0], self.gui.SIDEBAR_MAX)
        QSettings("ghsync", "gui").setValue("sidebar_width", "junk")
        w2 = self.open()
        self.assertGreaterEqual(w2.side_split.sizes()[0], self.gui.SIDEBAR_MIN)

    def test_natural_key(self):
        key = self.gui.natural_key
        self.assertEqual(sorted(["p10", "P2", "p1", "a"], key=key), ["a", "p1", "P2", "p10"])


if __name__ == "__main__":
    unittest.main()
