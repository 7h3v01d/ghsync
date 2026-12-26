# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
0.7.0: follow a project folder the user moved ("Change location…"). ghsync moves nothing;
only its list entry changes, and only to a folder that is verifiably the same project.
"""
import os
import shutil
import sys
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_projects import RegBase, ghsync, gp  # noqa: E402
import test_gui_projects as tgp  # noqa: E402 - module import, so its tests aren't collected twice

HAVE_QT = tgp.HAVE_QT
if HAVE_QT:
    from PyQt6.QtWidgets import QMessageBox


def forget_recorded_destinations():
    """Make the registry look like one written before 0.7.1 (no recorded repo per project)."""
    import json
    with open(gp.registry_path(), encoding="utf-8") as f:
        data = json.load(f)
    for p in data["projects"]:
        p.pop("dest", None)
    ghsync.write_json(gp.registry_path(), data)


def tree(root):
    out = {}
    for d, _, fs in os.walk(root):
        for n in fs:
            p = os.path.join(d, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root)] = f.read()
    return out


# ================================================================ registry (engine)
class TestRelocateRegistry(RegBase):
    def moved(self, name="proj", link="proj"):
        old = self.folder(name, link)
        with open(os.path.join(old, "notes.txt"), "w") as f:
            f.write("keep me")
        entry = gp.add_project(old)
        new = os.path.join(self.tmp, "moved", "proj-new")
        os.makedirs(os.path.dirname(new))
        shutil.move(old, new)                      # the user moves it; ghsync is not involved
        return entry, old, new

    def test_follow_a_moved_folder(self):
        entry, old, new = self.moved()
        before = tree(new)
        info = gp.relocation_check(entry["id"], new)
        self.assertEqual(info["dest"], ("me", "proj", "main"))
        self.assertFalse(info["old_exists"])
        got = gp.relocate_project(entry["id"], new, info["dest"])
        self.assertEqual(got["id"], entry["id"])                       # same project, same id
        self.assertEqual(os.path.normcase(got["root"]), os.path.normcase(os.path.realpath(new)))
        self.assertEqual(got["name"], "proj-new")
        reg = gp.load_registry()
        self.assertEqual([(e["id"], e["name"]) for e in reg], [(entry["id"], "proj-new")])
        self.assertEqual(tree(new), before)                            # nothing touched
        self.assertFalse(os.path.exists(old))

    def test_copied_folder_with_the_same_repo_is_allowed_and_old_is_left_alone(self):
        old = self.folder("proj", "proj")
        entry = gp.add_project(old)
        new = os.path.join(self.tmp, "copy")
        shutil.copytree(old, new)
        before_old = tree(old)
        info = gp.relocation_check(entry["id"], new)
        self.assertTrue(info["old_exists"])
        gp.relocate_project(entry["id"], new, info["dest"])
        self.assertEqual(tree(old), before_old)
        # the old copy is no longer listed, and the engine refuses to sync it
        with self.assertRaises(ghsync.DestinationClash):
            ghsync.destination_guard(old, "me", "proj", "main")
        ghsync.destination_guard(new, "me", "proj", "main")            # the new place is fine

    def test_old_folder_still_there_and_different_repo_is_refused(self):
        old = self.folder("proj", "proj")
        entry = gp.add_project(old)
        other = self.folder("other", "something-else")
        with self.assertRaises(gp.RegistryError) as cm:
            gp.relocation_check(entry["id"], other)
        self.assertIn("same project", str(cm.exception))
        unlinked = self.folder("blank")
        with self.assertRaises(gp.RegistryError):
            gp.relocation_check(entry["id"], unlinked)
        self.assertEqual(gp.load_registry()[0]["root"], entry["root"])

    def test_repo_owned_by_another_listed_project_is_refused(self):
        entry, _old, new = self.moved()
        gp.add_project(self.folder("twin", "taken"))
        forget_recorded_destinations()             # no record: the clash rule is what refuses
        ghsync.write_json(os.path.join(new, ".ghsync", "config.json"),
                          {"owner": "me", "repo": "taken", "branch": "main"})
        with self.assertRaises(gp.RegistryError) as cm:
            gp.relocation_check(entry["id"], new)
        self.assertIn("already syncs to", str(cm.exception))

    def test_nesting_and_duplicates_are_refused(self):
        entry, _old, new = self.moved()
        other = gp.add_project(self.folder("other", "other"))
        inside = self.folder("other/sub")
        for bad in (other["root"], inside, os.path.dirname(other["root"])):
            with self.assertRaises(gp.RegistryError, msg=bad):
                gp.relocation_check(entry["id"], bad)

    def test_same_place_missing_folder_and_unknown_project_are_refused(self):
        old = self.folder("proj", "proj")
        entry = gp.add_project(old)
        with self.assertRaises(gp.RegistryError):
            gp.relocation_check(entry["id"], old)
        with self.assertRaises(gp.RegistryError):
            gp.relocation_check(entry["id"], os.path.join(self.tmp, "nope"))
        with self.assertRaises(gp.RegistryError):
            gp.relocation_check("not-an-id", old)

    def test_change_after_confirmation_is_refused(self):
        entry, _old, new = self.moved()
        forget_recorded_destinations()             # no record: only the confirm binding can catch it
        info = gp.relocation_check(entry["id"], new)
        ghsync.write_json(os.path.join(new, ".ghsync", "config.json"),     # changed meanwhile
                          {"owner": "me", "repo": "elsewhere", "branch": "main"})
        with self.assertRaises(gp.RegistryError) as cm:
            gp.relocate_project(entry["id"], new, info["dest"])
        self.assertIn("changed after you confirmed", str(cm.exception))
        self.assertEqual(gp.load_registry()[0]["root"], entry["root"])

    def test_unlinked_project_can_follow_an_unlinked_folder(self):
        old = self.folder("plain")
        entry = gp.add_project(old)
        new = os.path.join(self.tmp, "plain2")
        shutil.move(old, new)
        info = gp.relocation_check(entry["id"], new)
        self.assertIsNone(info["dest"])
        gp.relocate_project(entry["id"], new, None)
        self.assertEqual(gp.load_registry()[0]["name"], "plain2")

    def test_damaged_registry_fails_closed(self):
        entry, _old, new = self.moved()
        with open(gp.registry_path(), "w") as f:
            f.write("{not json")
        with self.assertRaises(gp.RegistryError):
            gp.relocation_check(entry["id"], new)
        with self.assertRaises(gp.RegistryError):
            gp.relocate_project(entry["id"], new, ("me", "proj", "main"))
        with open(gp.registry_path()) as f:
            self.assertEqual(f.read(), "{not json")


# ================================================================ window
@unittest.skipUnless(HAVE_QT, "PyQt6 not installed")
class TestRelocateGui(tgp.GuiBase):
    def move(self, src, name):
        dst = os.path.join(self.tmp, "relocated", name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        return dst

    def pick(self, path):
        return unittest.mock.patch.object(self.gui.QFileDialog, "getExistingDirectory", return_value=path)

    def test_missing_folder_is_shown(self):
        a = self.project("alpha", {"f.txt": "a"})
        b = self.project("bravo", {"f.txt": "b"})
        w = self.open(a)
        w.add_project_path(b)
        self.wait_idle(w)
        self.move(b, "bravo")
        w._render_projects()
        self.assertEqual(self.rows(w)["bravo"], "FOLDER MISSING")

    def test_change_location_of_the_open_project(self):
        a = self.project("alpha", {"f.txt": "a", "src/x.py": "x"})
        w = self.open(a)
        self.wait_idle(w)
        new = self.move(a, "alpha-moved")
        with self.pick(new):
            self.assertTrue(w.relocate_project_root(a))
        self.wait_idle(w)
        self.assertEqual(os.path.normcase(w.root), os.path.normcase(os.path.realpath(new)))
        self.assertIn("alpha-moved", self.rows(w))
        self.assertIn("Nothing is moved", self.asked[-1])
        # state moved with the folder: nothing to re-upload, nothing to pull
        self.assertFalse(w.plan["push"] or w.plan["pull"] or w.plan["conflict"])

    def test_clicking_a_missing_project_offers_to_locate_it(self):
        a = self.project("alpha", {"f.txt": "a"})
        b = self.project("bravo", {"f.txt": "b"})
        w = self.open(a)
        w.add_project_path(b)
        self.wait_idle(w)
        new = self.move(b, "bravo2")
        with self.pick(new):
            w.select_project_root(b)
        self.wait_idle(w)
        self.assertIn("isn't at", self.asked[0])
        self.assertIn("bravo2", self.rows(w))
        self.assertEqual(os.path.normcase(w.root), os.path.normcase(os.path.realpath(a)))   # not switched

    def test_wrong_folder_is_refused_with_a_message(self):
        a = self.project("alpha", {"f.txt": "a"})
        other = self.project("other", {"f.txt": "o"})          # a different repo, not listed
        w = self.open(a)
        self.wait_idle(w)
        with self.pick(other):
            self.assertFalse(w.relocate_project_root(a))
        self.assertIn("same project", self.asked[-1])
        self.assertEqual(os.path.normcase(gp.load_registry()[0]["root"]), os.path.normcase(os.path.realpath(a)))

    def test_declining_changes_nothing(self):
        a = self.project("alpha", {"f.txt": "a"})
        w = self.open(a)
        self.wait_idle(w)
        new = self.move(a, "alpha2")
        QMessageBox.question = lambda *a_, **k: (self.asked.append(a_[2]), QMessageBox.StandardButton.No)[1]
        with self.pick(new):
            self.assertFalse(w.relocate_project_root(a))
        self.assertEqual(os.path.normcase(gp.load_registry()[0]["root"]), os.path.normcase(os.path.realpath(a)))

    def test_cancelled_folder_picker_changes_nothing(self):
        a = self.project("alpha", {"f.txt": "a"})
        w = self.open(a)
        self.wait_idle(w)
        with self.pick(""):
            self.assertFalse(w.relocate_project_root(a))
        self.assertEqual(self.asked, [])

    def test_refused_while_a_sync_runs(self):
        a = self.project("alpha", {"f.txt": "a"})
        w = self.open(a)
        self.wait_idle(w)
        new = self.move(a, "alpha3")
        w.busy = True
        try:
            with self.pick(new) as m:
                self.assertFalse(w.relocate_project_root(a))
            m.assert_not_called()
        finally:
            w.busy = False


if __name__ == "__main__":
    unittest.main()
