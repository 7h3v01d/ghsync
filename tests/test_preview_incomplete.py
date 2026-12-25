# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
0.6.1: GHS-019 (an ignore-edit preview that couldn't list the whole folder must never look
complete) and GHS-020 (closing the editor never waits for the template lookup).
"""
import os
import sys
import threading
import time
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_ghsync import Base, ghsync  # noqa: E402
import test_gui as tg  # noqa: E402 - module import, so its own tests aren't collected twice
from test_gui import HAVE_QT  # noqa: E402

if HAVE_QT:
    from PyQt6.QtWidgets import QMessageBox


def failing_scandir(fail_rel_dirs, root):
    """os.scandir that raises PermissionError for the given project folders."""
    real = os.scandir
    bad = {os.path.normcase(os.path.join(root, *r.split("/")) if r else root) for r in fail_rel_dirs}

    def scandir(path="."):
        if os.path.normcase(os.fspath(path)) in bad:
            raise PermissionError(13, "Access is denied")
        return real(path)
    return unittest.mock.patch("os.scandir", scandir)


# ================================================================ GHS-019 (engine)
class TestGHS019PreviewFailsClosed(Base):
    def setup_reviewer_case(self):
        self.write(".gitignore", "private/\n")
        self.write("private/credential.txt", "user=me\npassword=hunter2\n")

    def test_reviewers_reproduction(self):
        self.setup_reviewer_case()
        with failing_scandir(["private"], self.root):
            with self.assertRaises(ghsync.PreviewIncomplete) as cm:
                ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(cm.exception.problems[0][0], "private")
        self.assertIn("private", str(cm.exception))
        # access restored: the complete preview names the file
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(pv["start"], ["private/credential.txt"])

    def test_unreadable_entry_fails_closed(self):
        self.setup_reviewer_case()
        real = os.lstat
        target = os.path.normcase(self.path("private/credential.txt"))

        def lstat(path, *a, **k):
            if os.path.normcase(os.fspath(path)) == target:
                raise PermissionError(13, "Access is denied")
            return real(path, *a, **k)
        with unittest.mock.patch("os.lstat", lstat):
            with self.assertRaises(ghsync.PreviewIncomplete) as cm:
                ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(cm.exception.problems[0][0], "private/credential.txt")

    def test_unreadable_project_root_fails_closed(self):
        self.setup_reviewer_case()
        with failing_scandir([""], self.root):
            with self.assertRaises(ghsync.PreviewIncomplete):
                ghsync.preview_ignore_edit(self.root, ".gitignore", "")

    def test_too_large_to_list_fails_closed(self):
        self.setup_reviewer_case()
        self.write("a.txt", "a")
        self.write("b.txt", "b")
        with unittest.mock.patch.object(ghsync, "_PREVIEW_MAX_ENTRIES", 2):
            with self.assertRaises(ghsync.PreviewIncomplete) as cm:
                ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertIn("too large", str(cm.exception))

    def test_every_unreadable_place_is_named(self):
        self.write(".gitignore", "a/\nb/\n")
        self.write("a/x.txt", "x")
        self.write("b/y.txt", "y")
        with failing_scandir(["a", "b"], self.root):
            with self.assertRaises(ghsync.PreviewIncomplete) as cm:
                ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(sorted(p for p, _ in cm.exception.problems), ["a", "b"])

    def test_unreadable_built_in_ignored_folder_is_irrelevant(self):
        # node_modules/ is ignored by a built-in rule no edit can undo: never listed, so
        # its being unreadable can't make the preview incomplete.
        self.write(".gitignore", "*.log\n")
        self.write("node_modules/pkg/index.js", "x")
        self.write("app.log", "x")
        with failing_scandir(["node_modules"], self.root):
            pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(pv["start"], ["app.log"])

    def test_incomplete_preview_is_a_ghsync_error(self):
        self.assertTrue(issubclass(ghsync.PreviewIncomplete, ghsync.GhsyncError))


# ================================================================ GHS-019 / 020 (window)
@unittest.skipUnless(HAVE_QT, "PyQt6 not installed")
class TestGuiIncompletePreview(tg.TestGuiPlanBinding):
    test_deletion_appearing_after_review_is_not_executed = None
    test_confirmed_deletion_runs = None
    test_keep_github_resolution_is_bound = None
    test_held_files_are_logged = None

    def setUp(self):
        super().setUp()
        self._warn = QMessageBox.warning
        QMessageBox.warning = lambda *a, **k: self.asked.append(a[2] if len(a) > 2 else "")
        self.boxes = []
        real_exec = QMessageBox.exec

        def record(box):
            self.boxes.append(box)
            return real_exec(box)               # the harness' patched exec (records + answers)
        self._exec2 = real_exec
        QMessageBox.exec = record

    def tearDown(self):
        QMessageBox.warning = self._warn
        QMessageBox.exec = self._exec2
        super().tearDown()

    def editor(self):
        dlg = self.gui.IgnoreEditor(self.win, self.root)
        end = time.time() + 10
        while not dlg.b_tpl.isEnabled() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        return dlg

    def prepare(self):
        self.synced({"a.txt": "a"})
        self.write(".gitignore", "private/\n")
        self.write("private/credential.txt", "secret")
        self.open()
        dlg = self.editor()
        dlg.edit.setPlainText("")
        return dlg

    def test_incomplete_preview_warns_and_defaults_to_cancel(self):
        dlg = self.prepare()
        self.answer = QMessageBox.StandardButton.Cancel
        with failing_scandir(["private"], self.root):
            dlg.save()
        self.assertIsNone(dlg.saved)
        self.assertIn("Can't show what this change does", self.asked[-1])
        self.assertIn("private", self.asked[-1])
        box = self.boxes[-1]
        self.assertEqual(box.defaultButton(), box.button(QMessageBox.StandardButton.Cancel))
        self.assertEqual(box.button(QMessageBox.StandardButton.Save).text(), "Save anyway")
        self.assertEqual(ghsync.read_ignore_text(self.root, ".gitignore")[0], "private/\n")
        self.assertNotIn("WILL BE SYNCED", "".join(self.asked))       # no partial list shown as complete

    def test_save_anyway_is_a_deliberate_choice(self):
        dlg = self.prepare()
        self.answer = QMessageBox.StandardButton.Save
        with failing_scandir(["private"], self.root):
            dlg.save()
        self.assertEqual(dlg.saved, ".gitignore")
        self.assertEqual(ghsync.read_ignore_text(self.root, ".gitignore")[0], "")

    def test_closing_the_editor_never_waits_for_the_template_lookup(self):
        # GHS-020: a slow lookup (GitHub hanging) must not freeze closing the editor.
        self.synced({"a.txt": "a"})
        self.open()
        release = threading.Event()
        real = ghsync.gitignore_templates

        def slow():
            release.wait(10)
            return real()
        with unittest.mock.patch.object(ghsync, "gitignore_templates", slow):
            dlg = self.gui.IgnoreEditor(self.win, self.root)
            self.app.processEvents()
            self.assertTrue(dlg.loader.isRunning())
            t = time.time()
            dlg.reject()
            self.assertLess(time.time() - t, 1.0)
            self.assertIn(dlg.loader, self.gui._LIVE_LOADERS)
            release.set()
            end = time.time() + 10
            while self.gui._LIVE_LOADERS and time.time() < end:
                self.app.processEvents()
                time.sleep(0.01)
        self.assertEqual(self.gui._LIVE_LOADERS, set())
        self.assertEqual(dlg.tpl_box.currentText(), "loading…")       # late result never reached it


if __name__ == "__main__":
    unittest.main()
