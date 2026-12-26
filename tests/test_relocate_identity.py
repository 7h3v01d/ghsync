# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
0.7.1: GHS-021 (a missing folder can only be relocated to one that syncs to the repo and
branch on record) and GHS-022 (a dashboard status computed for a project's old location is
discarded).
"""
import json
import os
import shutil
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_projects import RegBase, ghsync, gp  # noqa: E402
from test_relocate import forget_recorded_destinations  # noqa: E402
import test_gui_projects as tgp  # noqa: E402 - module import, so its tests aren't collected twice

HAVE_QT = tgp.HAVE_QT
if HAVE_QT:
    import unittest.mock
    from PyQt6.QtWidgets import QMessageBox


def registry_json():
    with open(gp.registry_path(), encoding="utf-8") as f:
        return json.load(f)


# ================================================================ GHS-021 (registry)
class TestGHS021RecordedIdentity(RegBase):
    def test_reviewers_reproduction(self):
        original = self.folder("original", "important-project")
        entry = gp.add_project(original)
        shutil.rmtree(original)                                  # the original folder is gone
        unrelated = self.folder("unrelated", "other-project")
        with self.assertRaises(gp.RegistryError) as cm:
            gp.relocation_check(entry["id"], unrelated)
        self.assertIn("important-project", str(cm.exception))
        self.assertIn("other-project", str(cm.exception))
        self.assertEqual(gp.load_registry()[0]["root"], entry["root"])

    def test_moved_folder_matching_the_record_is_verified(self):
        old = self.folder("proj", "proj")
        entry = gp.add_project(old)
        new = os.path.join(self.tmp, "elsewhere")
        shutil.move(old, new)
        info = gp.relocation_check(entry["id"], new)
        self.assertTrue(info["verified"])
        gp.relocate_project(entry["id"], new, info["dest"])
        self.assertEqual(registry_json()["projects"][0]["dest"], ["me", "proj", "main"])

    def test_record_follows_a_relink_while_the_folder_exists(self):
        old = self.folder("proj", "first")
        entry = gp.add_project(old)
        ghsync.write_json(os.path.join(old, ".ghsync", "config.json"),
                          {"owner": "me", "repo": "second", "branch": "main"})
        self.assertTrue(gp.record_destinations())
        self.assertFalse(gp.record_destinations())               # nothing new: no write
        new = os.path.join(self.tmp, "moved")
        shutil.move(old, new)
        self.assertTrue(gp.relocation_check(entry["id"], new)["verified"])

    def test_missing_folder_keeps_its_record(self):
        old = self.folder("proj", "proj")
        gp.add_project(old)
        shutil.rmtree(old)
        gp.record_destinations()
        self.assertEqual(registry_json()["projects"][0]["dest"], ["me", "proj", "main"])

    def test_no_record_is_allowed_but_flagged_unverified(self):
        old = self.folder("proj", "proj")
        entry = gp.add_project(old)
        forget_recorded_destinations()                            # listed before 0.7.1
        shutil.rmtree(old)
        other = self.folder("other", "anything")
        info = gp.relocation_check(entry["id"], other)
        self.assertFalse(info["verified"])
        self.assertFalse(info["known"])

    def test_unlinked_project_on_record(self):
        old = self.folder("plain")
        entry = gp.add_project(old)
        self.assertIsNone(registry_json()["projects"][0]["dest"])
        shutil.rmtree(old)
        info = gp.relocation_check(entry["id"], self.folder("plain2"))
        self.assertFalse(info["verified"])
        self.assertTrue(info["known"])
        with self.assertRaises(gp.RegistryError):                # recorded as not linked
            gp.relocation_check(entry["id"], self.folder("linked", "some-repo"))

    def test_registry_from_070_still_loads(self):
        a = self.folder("a", "ra")
        gp.add_project(a)
        forget_recorded_destinations()
        self.assertEqual([e["name"] for e in gp.load_registry()], ["a"])

    def test_malformed_record_fails_closed(self):
        gp.add_project(self.folder("a", "ra"))
        data = registry_json()
        for bad in (["me", "ra"], "me/ra", ["me", "", "main"], [1, 2, 3]):
            data["projects"][0]["dest"] = bad
            ghsync.write_json(gp.registry_path(), data)
            with self.assertRaises(gp.RegistryError, msg=repr(bad)):
                gp.load_registry()


# ================================================================ window
@unittest.skipUnless(HAVE_QT, "PyQt6 not installed")
class TestRelocateIdentityGui(tgp.GuiBase):
    def setUp(self):
        super().setUp()
        self.calls = []

        def question(*a, **k):
            self.calls.append(a)
            self.asked.append(a[2])
            return QMessageBox.StandardButton.Yes
        QMessageBox.question = question

    def move(self, src, name):
        dst = os.path.join(self.tmp, "relocated", name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        return dst

    def pick(self, path):
        return unittest.mock.patch.object(self.gui.QFileDialog, "getExistingDirectory", return_value=path)

    def test_verified_move_defaults_to_yes(self):
        a = self.project("alpha", {"f.txt": "a"})
        w = self.open(a)
        self.wait_idle(w)
        new = self.move(a, "alpha2")
        with self.pick(new):
            self.assertTrue(w.relocate_project_root(a))
        args = self.calls[-1]
        self.assertIn("Verified", args[2])
        self.assertEqual(args[4], QMessageBox.StandardButton.Yes)

    def test_unverifiable_move_says_so_and_defaults_to_no(self):
        a = self.project("alpha", {"f.txt": "a"})
        b = self.project("bravo", {"f.txt": "b"})
        w = self.open(a)
        w.add_project_path(b)
        self.wait_idle(w)
        new = self.move(b, "bravo2")
        forget_recorded_destinations()              # as if listed before 0.7.1...
        with unittest.mock.patch.object(gp, "record_destinations", lambda: False):  # ...and not refreshed since
            w.reload_projects()
            with self.pick(new):
                w.relocate_project_root(b)
        args = self.calls[-1]
        self.assertIn("CAN'T VERIFY", args[2])
        self.assertEqual(args[4], QMessageBox.StandardButton.No)

    def test_reloading_the_list_records_destinations(self):
        a = self.project("alpha", {"f.txt": "a"})
        w = self.open(a)
        self.wait_idle(w)
        forget_recorded_destinations()
        w.reload_projects()
        self.assertEqual(registry_json()["projects"][0]["dest"], ["me", "alpha", "main"])

    # ---------------------------------------------------------- GHS-022
    def test_status_computed_for_the_old_location_is_discarded(self):
        a = self.project("alpha", {"f.txt": "a"})
        b = self.project("bravo", {"f.txt": "b"})
        w = self.open(a)
        w.add_project_path(b)
        self.wait_idle(w)
        pid = gp.find(w.projects, b)["id"]
        new = self.move(b, "bravo2")
        with self.pick(new):
            self.assertTrue(w.relocate_project_root(b))
        self.wait_idle(w)
        w.statuses.pop(pid, None)
        stale = {"state": "error", "error": "folder not found", "repo": "", "root": b}
        w._status_result(pid, stale)                     # the old scan finishing late
        self.assertNotIn(pid, w.statuses)
        fresh = dict(gp.project_status(new), root=new)
        w._status_result(pid, fresh)
        self.assertEqual(w.statuses[pid]["root"], new)

    def test_status_for_a_removed_project_is_ignored(self):
        a = self.project("alpha", {"f.txt": "a"})
        w = self.open(a)
        self.wait_idle(w)
        w._status_result("no-such-id", {"state": "clean", "root": a})
        self.assertNotIn("no-such-id", w.statuses)


if __name__ == "__main__":
    unittest.main()
