# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
ghsync 0.6.1: native Windows checks for the reviewer's two hand-checks.

  1. GHS-019 in a real window, on a real permission-denied NTFS folder (no simulation):
     removing an ignore rule whose folder can't be read must show the
     "Can't show what this change does" warning, and Cancel must save nothing.
  2. GHS-020 in a real window: closing the ignore editor while a slow template lookup is
     still running must not freeze.

Usage (from the ghsync folder):   python manual_gui_check.py
       or from anywhere:          python manual_gui_check.py G:\\path\\to\\ghsync

It works in a temporary folder only: no GitHub requests, nothing in your projects or your
project list is touched. Check 1 needs one click (Cancel) on the warning it shows; add
--auto to answer it automatically. Results go to manual_gui_check.txt next to this script.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

AUTO = "--auto" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
SRC = os.path.abspath(args[0]) if args else os.path.dirname(os.path.abspath(__file__))
if not os.path.isfile(os.path.join(SRC, "ghsync_gui.py")):
    sys.exit(f"ghsync_gui.py not found in {SRC}. Run this from the ghsync folder or pass its path.")
sys.path.insert(0, SRC)

TMP = tempfile.mkdtemp(prefix="ghsync-guicheck-")
os.environ["GHSYNC_HOME"] = os.path.join(TMP, "home")         # never your real project list
os.environ.setdefault("XDG_CONFIG_HOME", os.path.join(TMP, "cfg"))

import ghsync  # noqa: E402
from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication(sys.argv[:1])
import ghsync_gui as g  # noqa: E402
app.setStyleSheet(g.QSS)

results = []
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual_gui_check.txt")
ghsync.gitignore_templates = lambda: (sorted(ghsync._BUILTIN_TEMPLATES), "built-in")   # offline


def report(name, ok, detail):
    line = f"[{'PASS' if ok else 'FAIL' if ok is False else 'SKIP'}] {name}: {detail}"
    print(line, flush=True)
    results.append(line)


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def make_project(name):
    root = os.path.join(TMP, name)
    os.makedirs(os.path.join(root, "private"))
    with open(os.path.join(root, ".gitignore"), "w", encoding="utf-8") as f:
        f.write("private/\n")
    with open(os.path.join(root, "private", "credential.txt"), "w", encoding="utf-8") as f:
        f.write("user=me\npassword=not-real\n")
    return root


# ------------------------------------------------------------------ check 1 (GHS-019)
def check_incomplete_preview():
    name = "GHS-019 real unreadable folder"
    if os.name != "nt":
        report(name, None, "Windows only (uses NTFS permissions)")
        return
    root = make_project("proj1")
    private = os.path.join(root, "private")
    user = os.environ.get("USERNAME") or os.getlogin()
    deny = subprocess.run(["icacls", private, "/deny", f"{user}:(RD)"], capture_output=True, text=True)
    try:
        if deny.returncode != 0:
            report(name, None, f"couldn't deny access with icacls: {deny.stdout.strip()} {deny.stderr.strip()}")
            return
        try:
            os.listdir(private)
            report(name, None, "the folder is still readable (administrator/backup rights?), so this "
                               "machine can't make the test case")
            return
        except PermissionError:
            pass
        # engine: must refuse, not return a partial "nothing changes"
        try:
            ghsync.preview_ignore_edit(root, ".gitignore", "")
            report(name + " (engine)", False, "preview returned a result although private/ can't be read")
        except ghsync.PreviewIncomplete as e:
            report(name + " (engine)", "private" in str(e), "PreviewIncomplete names: "
                   + ", ".join(p for p, _ in e.problems))
        # window: the real dialog and the real warning
        seen = {}
        real_exec = QMessageBox.exec

        def watch(box):
            seen["text"] = box.text()
            seen["default_is_cancel"] = box.defaultButton() is box.button(QMessageBox.StandardButton.Cancel)
            if AUTO:
                QTimer.singleShot(800, lambda: box.done(QMessageBox.StandardButton.Cancel))
            else:
                print("\n>>> A warning is on screen. Read it, then click CANCEL. <<<\n", flush=True)
            return real_exec(box)
        QMessageBox.exec = watch
        try:
            dlg = g.IgnoreEditor(None, root)
            dlg.show()
            pump(0.5)
            dlg.edit.setPlainText("")                    # remove the private/ rule
            dlg.save()
            pump(0.3)
        finally:
            QMessageBox.exec = real_exec
        text = seen.get("text", "")
        with open(os.path.join(root, ".gitignore"), encoding="utf-8") as f:
            unchanged = f.read() == "private/\n"
        ok = ("Can't show what this change does" in text and "private" in text
              and seen.get("default_is_cancel") and unchanged and dlg.saved is None)
        report(name + " (window)", ok,
               f"warning shown={'yes' if text else 'no'}, names private/={'private' in text}, "
               f"default=Cancel={seen.get('default_is_cancel')}, .gitignore unchanged={unchanged}"
               + ("" if unchanged else " (did you click Save anyway?)"))
        dlg.loaded_text = dlg.edit.toPlainText()         # close without the discard prompt
        dlg.close()
    finally:
        subprocess.run(["icacls", private, "/remove:d", user], capture_output=True)


# ------------------------------------------------------------------ check 2 (GHS-020)
def check_close_during_slow_lookup():
    name = "GHS-020 close during slow template lookup"
    root = make_project("proj2")
    release = threading.Event()
    fast = ghsync.gitignore_templates

    def slow():
        release.wait(8)                       # like GitHub hanging until the 8 s timeout
        return fast()
    ghsync.gitignore_templates = slow
    try:
        dlg = g.IgnoreEditor(None, root)
        dlg.show()
        pump(1.0)                             # the window is up, the lookup is hanging
        running = dlg.loader.isRunning()
        t = time.time()
        dlg.reject()
        took = time.time() - t
        pump(0.2)
        report(name, running and took < 1.0 and not dlg.isVisible(),
               f"lookup was running={running}, editor closed in {took * 1000:.0f} ms")
        release.set()
        end = time.time() + 10
        while g._LIVE_LOADERS and time.time() < end:
            pump(0.05)
        report(name + " (cleanup)", not g._LIVE_LOADERS and dlg.tpl_box.currentText() == "loading…",
               "background lookup finished and released; its late result didn't touch the closed editor")
    finally:
        ghsync.gitignore_templates = fast
        release.set()


try:
    print(f"ghsync {ghsync.__version__}  ({SRC})\nPlatform: {QApplication.platformName()}\n", flush=True)
    check_incomplete_preview()
    check_close_during_slow_lookup()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
    failed = [r for r in results if r.startswith("[FAIL]")]
    summary = (f"ghsync {ghsync.__version__} native GUI check, platform {QApplication.platformName()}, "
               f"{time.strftime('%Y-%m-%d %H:%M')}\n" + "\n".join(results)
               + f"\n\n{'ALL CHECKS PASSED' if results and not failed else f'{len(failed)} FAILED'}\n")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(summary)
    print("\n" + summary.splitlines()[-1] + f"\nResults saved to {OUT}")
