# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
0.6.0: create and edit ignore files (.gitignore from GitHub's templates, with a built-in
fallback), and a preview of what an edit changes before it's saved.
"""
import os
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_ghsync import Base, HOLDER, ghsync  # noqa: E402


def raw(root, name):
    with open(os.path.join(root, name), "rb") as f:
        return f.read()


# ============================================================ reading and saving
class TestIgnoreFileSave(Base):
    def test_missing_file_reads_as_none(self):
        self.assertEqual(ghsync.read_ignore_text(self.root, ".gitignore"), (None, None))

    def test_create_new_file(self):
        sha = ghsync.save_ignore_file(self.root, ".gitignore", "*.log\nbuild/", None)
        self.assertEqual(raw(self.root, ".gitignore"), b"*.log\nbuild/\n")
        self.assertEqual(sha, ghsync.blob_sha_bytes(b"*.log\nbuild/\n"))
        self.assertIn("build/", ghsync.load_ignore(self.root))

    def test_edit_round_trip_keeps_crlf_and_bom(self):
        with open(self.path(".gitignore"), "wb") as f:
            f.write(b"\xef\xbb\xbf*.log\r\n# note\r\n")
        text, sha = ghsync.read_ignore_text(self.root, ".gitignore")
        self.assertEqual(text, "*.log\n# note\n")
        ghsync.save_ignore_file(self.root, ".gitignore", text + "dist/\n", sha)
        self.assertEqual(raw(self.root, ".gitignore"), b"\xef\xbb\xbf*.log\r\n# note\r\ndist/\r\n")
        self.assertIn("dist/", ghsync.load_ignore(self.root))

    def test_change_on_disk_after_opening_is_not_overwritten(self):
        self.write(".gitignore", "*.log\n")
        text, sha = ghsync.read_ignore_text(self.root, ".gitignore")
        self.write(".gitignore", "*.log\nsecret-notes/\n")       # edited in another editor meanwhile
        with self.assertRaises(ghsync.LocalChanged):
            ghsync.save_ignore_file(self.root, ".gitignore", "", sha)
        self.assertEqual(raw(self.root, ".gitignore"), b"*.log\nsecret-notes/\n")

    def test_file_created_meanwhile_is_not_overwritten(self):
        self.write(".gitignore", "mine/\n")
        with self.assertRaises(ghsync.LocalChanged):
            ghsync.save_ignore_file(self.root, ".gitignore", "template/\n", None)
        self.assertEqual(raw(self.root, ".gitignore"), b"mine/\n")

    def test_file_deleted_meanwhile_is_not_recreated(self):
        self.write(".gitignore", "a/\n")
        _, sha = ghsync.read_ignore_text(self.root, ".gitignore")
        os.remove(self.path(".gitignore"))
        with self.assertRaises(ghsync.LocalChanged):
            ghsync.save_ignore_file(self.root, ".gitignore", "a/\nb/\n", sha)
        self.assertFalse(os.path.lexists(self.path(".gitignore")))

    def test_only_ignore_files_can_be_written(self):
        for name in ("../escape.txt", ".ghsync/config.json", "config.json", "sub/.gitignore", ""):
            with self.assertRaises(ghsync.GhsyncError):
                ghsync.save_ignore_file(self.root, name, "x\n", None)
            with self.assertRaises(ghsync.GhsyncError):
                ghsync.read_ignore_text(self.root, name)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "escape.txt")))

    @unittest.skipIf(os.name == "nt", "needs POSIX symlinks")
    def test_symlinked_ignore_file_is_never_written_through(self):
        target = os.path.join(self.outside, "victim.txt")
        with open(target, "wb") as f:
            f.write(b"outside the project\n")
        os.symlink(target, self.path(".gitignore"))
        with self.assertRaises(ghsync.UnsafePath):
            ghsync.read_ignore_text(self.root, ".gitignore")
        sha = ghsync.blob_sha_bytes(b"outside the project\n")
        with self.assertRaises(ghsync.UnsafePath):
            ghsync.save_ignore_file(self.root, ".gitignore", "x\n", sha)
        self.assertEqual(raw(self.outside, "victim.txt"), b"outside the project\n")

    def test_failed_write_keeps_the_old_file_and_leaves_no_temp(self):
        self.write(".gitignore", "keep/\n")
        _, sha = ghsync.read_ignore_text(self.root, ".gitignore")
        real = ghsync._replace

        def boom(src, dst):
            raise OSError(28, "No space left on device")
        ghsync._replace = boom
        try:
            with self.assertRaises(OSError):
                ghsync.save_ignore_file(self.root, ".gitignore", "new/\n", sha)
        finally:
            ghsync._replace = real
        self.assertEqual(raw(self.root, ".gitignore"), b"keep/\n")
        self.assertEqual([n for n in os.listdir(self.root) if n.endswith(ghsync.TMP_SUFFIX)], [])

    def test_not_utf8_is_refused_not_mangled(self):
        with open(self.path(".gitignore"), "wb") as f:
            f.write(b"caf\xe9/\n")
        with self.assertRaises(ghsync.GhsyncError):
            ghsync.read_ignore_text(self.root, ".gitignore")

    def test_save_waits_its_turn_behind_a_running_sync(self):
        lock = os.path.join(self.root, ".ghsync", "lock")
        proc = subprocess.Popen([sys.executable, "-I", "-c", HOLDER, lock],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.assertEqual(proc.stdout.readline().strip(), "locked")
        try:
            with self.assertRaises(ghsync.LockBusy):
                ghsync.save_ignore_file(self.root, ".gitignore", "x/\n", None)
        finally:
            proc.stdin.close()
            proc.wait(10)
            proc.stdout.close()
        self.assertFalse(os.path.lexists(self.path(".gitignore")))

    def test_saved_gitignore_drives_the_next_sync(self):
        self.synced({"a.txt": "a"})
        self.write("debug.log", "noise")
        ghsync.save_ignore_file(self.root, ".gitignore", "*.log\n", None)
        self.sync()
        self.assertIn(".gitignore", self.gh.files())          # the rules themselves are synced
        self.assertNotIn("debug.log", self.gh.files())


# ============================================================ preview
class TestIgnorePreview(Base):
    def test_lists_what_starts_and_stops_syncing(self):
        self.write(".gitignore", "*.log\n")
        self.write("app.log", "x")
        self.write("src/main.py", "x")
        self.write("data/big.db", "x")
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "data/\n")
        self.assertEqual(pv["start"], ["app.log"])
        self.assertEqual(pv["stop"], ["data/big.db"])
        self.assertEqual(pv["github"], [])

    def test_github_only_files_that_would_become_visible(self):
        self.write(".gitignore", "*.db\n")
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "",
                                        remote_files=["old.db", "keep.txt", "../bad"])
        self.assertEqual(pv["github"], ["old.db"])

    def test_built_in_rules_cannot_be_undone_so_are_never_listed(self):
        self.write(".gitignore", ".venv/\n")
        self.write(".venv/lib/x.py", "x")
        self.write(".env", "SECRET=1")
        self.write("node_modules/pkg/index.js", "x")
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(pv["start"], [])

    def test_bang_lines_do_not_unignore_in_the_preview_either(self):
        self.write(".gitignore", "*.log\n")
        self.write("keep.log", "x")
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "*.log\n!keep.log\n")
        self.assertEqual(pv, {"stop": [], "start": [], "github": []})

    def test_other_ignore_files_still_count(self):
        self.write(".ghignore", "*.log\n")
        self.write(".gitignore", "*.log\n")
        self.write("app.log", "x")
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(pv["start"], [])           # .ghignore still ignores it

    def test_preview_writes_nothing(self):
        self.write(".gitignore", "*.log\n")
        before = sorted(os.listdir(self.root))
        ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(sorted(os.listdir(self.root)), before)
        self.assertEqual(raw(self.root, ".gitignore"), b"*.log\n")

    @unittest.skipIf(os.name == "nt", "needs POSIX symlinks")
    def test_preview_never_follows_links(self):
        self.write(".gitignore", "*.log\n")
        os.makedirs(os.path.join(self.outside, "deep"))
        with open(os.path.join(self.outside, "deep", "x.log"), "w") as f:
            f.write("x")
        os.symlink(self.outside, self.path("linked"))
        pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "")
        self.assertEqual(pv["start"], [])

    def test_unreadable_other_ignore_file_fails_closed(self):
        with open(self.path(".packagerignore"), "wb") as f:
            f.write(b"\xff\xfe broken")
        with self.assertRaises(ghsync.GhsyncError):
            ghsync.preview_ignore_edit(self.root, ".gitignore", "x/\n")


@unittest.skipUnless(sys.platform == "win32", "real NTFS junctions (Windows only)")
class TestIgnorePreviewJunction(Base):
    def test_preview_does_not_walk_into_a_junction(self):
        self.write(".gitignore", "*.log\n")
        os.makedirs(os.path.join(self.outside, "deep"))
        with open(os.path.join(self.outside, "deep", "x.log"), "w") as f:
            f.write("x")
        link = self.path("linked")
        r = subprocess.run(["cmd", "/c", "mklink", "/J", link, self.outside], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        try:
            pv = ghsync.preview_ignore_edit(self.root, ".gitignore", "")
            self.assertEqual(pv["start"], [])
        finally:
            os.rmdir(link)


# ============================================================ templates
class TestGitignoreTemplates(Base):
    def test_list_comes_from_github(self):
        names, source = ghsync.gitignore_templates()
        self.assertEqual(source, "github")
        self.assertEqual(names, ["C++", "Node", "Python"])

    def test_offline_falls_back_to_built_in(self):
        self.gh.templates_down = True
        names, source = ghsync.gitignore_templates()
        self.assertEqual(source, "built-in")
        self.assertEqual(names, ["Generic", "Node", "Python"])

    def test_template_text_from_github_and_names_needing_quoting(self):
        self.assertEqual(ghsync.gitignore_template("C++"), "*.o\n*.obj\n")
        self.assertIn(("GET", "/gitignore/templates/C%2B%2B"), self.gh.calls)

    def test_offline_template_uses_built_in_or_says_why(self):
        self.gh.templates_down = True
        self.assertIn("__pycache__/", ghsync.gitignore_template("Python"))
        with self.assertRaises(ghsync.GhsyncError):
            ghsync.gitignore_template("C++")

    def test_compose(self):
        text = ghsync.compose_gitignore("Python", "__pycache__/\n", extras=True)
        self.assertTrue(text.startswith("# Created by ghsync from GitHub's Python template."))
        self.assertIn("__pycache__/\n", text)
        self.assertIn("Thumbs.db", text)
        self.assertNotIn("Thumbs.db", ghsync.compose_gitignore("Python", "x/\n", extras=False))
        self.assertIn("built-in", ghsync.compose_gitignore("Node", "x/\n", source="built-in"))

    def test_built_in_templates_parse_and_hide_secrets(self):
        for name, text in ghsync._BUILTIN_TEMPLATES.items():
            pats = ghsync.ignore_patterns(text)
            self.assertTrue(pats, name)
            self.assertTrue(ghsync.ignored(".env.local", False, pats), name)

    def test_lookup_gives_up_quickly_when_offline(self):
        # The real one-shot GET (not the fake): an unreachable server must fail in seconds,
        # not the half minute api()'s retries would take.
        real_api = ghsync.API
        ghsync.API = "http://127.0.0.1:9"           # discard port: nothing listens
        t = time.time()
        try:
            with self.assertRaises(ghsync.ApiError):
                self._get_once("/gitignore/templates", timeout=3)
        finally:
            ghsync.API = real_api
        self.assertLess(time.time() - t, 5)


if __name__ == "__main__":
    unittest.main()
