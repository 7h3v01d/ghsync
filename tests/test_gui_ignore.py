# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
0.6.0 in the real window: CREATE / EDIT .GITIGNORE, and the project list's right-click menu.
"""
import os
import sys
import time
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_gui as tg  # noqa: E402 - module import, so its own tests aren't collected twice
from test_gui import HAVE_QT, ghsync  # noqa: E402

if HAVE_QT:
    from PyQt6.QtCore import QUrl
    from PyQt6.QtWidgets import QMessageBox


@unittest.skipUnless(HAVE_QT, "PyQt6 not installed")
class TestGuiIgnoreEditor(tg.TestGuiPlanBinding):
    test_deletion_appearing_after_review_is_not_executed = None
    test_confirmed_deletion_runs = None
    test_keep_github_resolution_is_bound = None
    test_held_files_are_logged = None

    def setUp(self):
        super().setUp()
        self.warned = []
        self._warn, self._info = QMessageBox.warning, QMessageBox.information
        QMessageBox.warning = lambda *a, **k: self.warned.append(a[2] if len(a) > 2 else "")
        QMessageBox.information = lambda *a, **k: self.warned.append(a[2] if len(a) > 2 else "")

    def tearDown(self):
        QMessageBox.warning, QMessageBox.information = self._warn, self._info
        super().tearDown()

    def editor(self, **kw):
        dlg = self.gui.IgnoreEditor(self.win, self.root, **kw)
        end = time.time() + 10
        while not dlg.b_tpl.isEnabled() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(dlg.b_tpl.isEnabled(), "template list never arrived")
        return dlg

    def test_button_says_create_or_edit(self):
        self.synced({"a.txt": "a"})
        self.open()
        self.assertEqual(self.win.b_ignore.text(), "CREATE .GITIGNORE")
        self.write(".gitignore", "*.log\n")
        self.win.refresh()
        self.wait_idle()
        self.assertEqual(self.win.b_ignore.text(), "EDIT .GITIGNORE")

    def test_create_from_github_template(self):
        self.synced({"a.txt": "a"})
        self.write("build/out.bin", "artifact")
        self.open()
        dlg = self.editor()
        self.assertEqual(dlg.tpl_src.text(), "from GitHub")
        self.assertEqual(dlg.tpl_box.currentText(), "Python")
        dlg.use_template()
        self.assertIn("__pycache__/", dlg.edit.toPlainText())
        self.assertIn("Thumbs.db", dlg.edit.toPlainText())
        self.answer = QMessageBox.StandardButton.Save
        dlg.save()
        self.assertEqual(dlg.saved, ".gitignore")
        text, _ = ghsync.read_ignore_text(self.root, ".gitignore")
        self.assertTrue(text.startswith("# Created by ghsync from GitHub's Python template."))
        self.assertIn("build/out.bin", self.asked[-1])          # the preview named what stops syncing
        self.assertIn("WILL STOP SYNCING", self.asked[-1])

    def test_offline_uses_built_in_templates(self):
        self.synced({"a.txt": "a"})
        self.gh.templates_down = True
        self.open()
        dlg = self.editor()
        self.assertIn("built-in", dlg.tpl_src.text())
        dlg.use_template()
        self.assertIn("ghsync's built-in Python template", dlg.edit.toPlainText())

    def test_unignoring_shows_what_will_upload_and_cancel_saves_nothing(self):
        self.synced({"a.txt": "a"})
        self.write(".gitignore", "*.log\n")
        self.write("server.log", "x")
        self.open()
        dlg = self.editor()
        dlg.edit.setPlainText("")
        self.answer = QMessageBox.StandardButton.Cancel
        dlg.save()
        self.assertIsNone(dlg.saved)
        self.assertIn("WILL BE SYNCED", self.asked[-1])
        self.assertIn("server.log", self.asked[-1])
        self.assertEqual(ghsync.read_ignore_text(self.root, ".gitignore")[0], "*.log\n")

    def test_github_only_wording_follows_protect_local(self):
        self.synced({"a.txt": "a"})
        self.gh.commit_files({"old.db": b"x"}, keep=True)
        self.write(".gitignore", "*.db\n")
        self.open()
        for protect, words in ((True, "remove them from GitHub"), (False, "download them")):
            dlg = self.editor(remote_files=list(self.win.plan["remote"]["files"]), protect=protect)
            dlg.edit.setPlainText("")
            self.answer = QMessageBox.StandardButton.Cancel
            dlg.save()
            self.assertIn("old.db", self.asked[-1])
            self.assertIn(words, self.asked[-1])

    def test_edit_made_elsewhere_is_not_overwritten(self):
        self.synced({"a.txt": "a"})
        self.write(".gitignore", "*.log\n")
        self.open()
        dlg = self.editor()
        self.write(".gitignore", "*.log\nprivate/\n")             # another editor saved meanwhile
        dlg.edit.setPlainText("*.log\n*.tmp\n")
        self.answer = QMessageBox.StandardButton.Save
        dlg.save()
        self.assertIsNone(dlg.saved)
        self.assertIn("after you opened it", self.warned[-1])
        self.assertEqual(ghsync.read_ignore_text(self.root, ".gitignore")[0], "*.log\nprivate/\n")

    def test_other_ignore_files_are_editable_too(self):
        self.synced({"a.txt": "a"})
        self.write(".packagerignore", "dist/\n")
        self.open()
        dlg = self.editor()
        self.assertEqual([dlg.file_box.itemText(i) for i in range(dlg.file_box.count())],
                         [".gitignore", ".packagerignore"])
        dlg.file_box.setCurrentText(".packagerignore")
        self.assertEqual(dlg.edit.toPlainText(), "dist/\n")

    def test_saving_from_the_window_refreshes_the_plan(self):
        self.synced({"a.txt": "a"})
        self.write("debug.log", "x")
        self.open()
        self.assertIn("debug.log", self.win.plan["push"])

        def drive(dlg):
            dlg.edit.setPlainText("*.log\n")
            dlg.save()
            return 1
        self.answer = QMessageBox.StandardButton.Save
        with unittest.mock.patch.object(self.gui.IgnoreEditor, "exec", drive):
            self.win.edit_ignore()
        self.wait_idle()
        self.assertNotIn("debug.log", self.win.plan["push"])
        self.assertIn(".gitignore", self.win.plan["push"])
        self.assertEqual(self.win.b_ignore.text(), "EDIT .GITIGNORE")


@unittest.skipUnless(HAVE_QT, "PyQt6 not installed")
class TestGuiProjectMenu(tg.TestGuiPlanBinding):
    test_deletion_appearing_after_review_is_not_executed = None
    test_confirmed_deletion_runs = None
    test_keep_github_resolution_is_bound = None
    test_held_files_are_logged = None

    def actions(self, root):
        return {a.text(): a for a in self.win.project_menu(root).actions()}

    def test_open_project_folder(self):
        self.synced({"a.txt": "a"})
        self.open()
        with unittest.mock.patch.object(self.gui.QDesktopServices, "openUrl", return_value=True) as m:
            self.actions(self.root)["Open project folder"].trigger()
        m.assert_called_once()
        self.assertEqual(m.call_args[0][0], QUrl.fromLocalFile(self.root))

    def test_open_on_github(self):
        self.synced({"a.txt": "a"})
        self.open()
        acts = self.actions(self.root)
        self.assertTrue(acts["Open on GitHub"].isEnabled())
        with unittest.mock.patch.object(self.gui.QDesktopServices, "openUrl", return_value=True) as m:
            acts["Open on GitHub"].trigger()
        self.assertEqual(m.call_args[0][0].toString(), "https://github.com/me/proj/tree/main")

    def test_menu_for_another_project_does_not_switch_to_it(self):
        self.synced({"a.txt": "a"})
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        self.open()
        self.win.add_project_path(self.root)
        self.win.add_project_path(other)
        self.wait_idle()
        acts = self.actions(other)
        self.assertFalse(acts["Open on GitHub"].isEnabled())      # not linked
        with unittest.mock.patch.object(self.gui.QDesktopServices, "openUrl", return_value=True) as m:
            acts["Open project folder"].trigger()
        self.assertEqual(m.call_args[0][0], QUrl.fromLocalFile(other))
        self.assertEqual(os.path.normcase(self.win.root), os.path.normcase(self.root))

    def test_missing_folder_is_not_opened(self):
        self.synced({"a.txt": "a"})
        self.open()
        gone = os.path.join(self.tmp, "gone")
        self.assertFalse(self.actions(gone)["Open project folder"].isEnabled())
        with unittest.mock.patch.object(self.gui.QDesktopServices, "openUrl") as m:
            self.win.open_project_folder(gone)
        m.assert_not_called()

    def test_right_click_is_wired_to_the_menu(self):
        self.synced({"a.txt": "a"})
        self.open()
        self.win.add_project_path(self.root)
        self.wait_idle()
        t = self.win.proj_table
        from PyQt6.QtCore import Qt
        self.assertEqual(t.contextMenuPolicy(), Qt.ContextMenuPolicy.CustomContextMenu)
        shown = []
        with unittest.mock.patch.object(self.gui.QMenu, "exec", lambda m, *a: shown.append(
                [x.text() for x in m.actions()])):
            t.customContextMenuRequested.emit(t.visualItemRect(t.item(0, 0)).center())
        self.assertEqual(shown, [["Open project folder", "Open on GitHub", "", "Change location…"]])


if __name__ == "__main__":
    unittest.main()
