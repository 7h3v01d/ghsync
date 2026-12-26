#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright (c) Leon Priest (GitHub: 7h3v01d)
"""
ghsync_gui - dark industrial GUI for ghsync.py.

Keep this file in the same folder as ghsync.py.   Needs:  pip install PyQt6
Run:   python ghsync_gui.py [project_folder]
"""
import argparse
import contextlib
import io
import os
import re
import sys
import threading
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ghsync  # noqa: E402
import ghsync_projects as gp  # noqa: E402

APP_VERSION = "0.8.1"      # GUI and engine share the version from 0.4.1

from PyQt6.QtCore import QEvent, QPointF, QSettings, Qt, QThread, QTimer, QUrl, pyqtSignal  # noqa: E402
from PyQt6.QtGui import (QColor, QDesktopServices, QFont, QIcon, QKeySequence, QPainter, QPixmap,  # noqa: E402
                         QPolygonF, QShortcut, QTextCharFormat, QTextCursor)
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,  # noqa: E402
                             QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                             QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
                             QProgressBar, QPushButton, QSplitter,
                             QStackedWidget, QSystemTrayIcon, QTableWidget,
                             QTableWidgetItem, QTableWidgetSelectionRange, QSizePolicy,
                             QTabWidget, QVBoxLayout, QWidget, QAbstractItemView)

# ------------------------------------------------------------------ palette
BG, PANEL, PANEL2, LINE = "#121416", "#1a1d21", "#22262c", "#2d3239"
TEXT, MUTED, DIM = "#d7dbe0", "#7d8590", "#4d545d"
AMBER, BLUE, RED, GREEN = "#ffb000", "#5aa9e6", "#ff5c5c", "#4ecb8d"
MONO = '"Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", monospace'
UI = '"Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", sans-serif'

QSS = """
QWidget { background: %(BG)s; color: %(TEXT)s; font-family: %(UI)s; font-size: 13px; }
QLabel { background: transparent; }
QToolTip { background: %(PANEL2)s; color: %(TEXT)s; border: 1px solid %(LINE)s; }

QLineEdit { background: %(PANEL)s; border: 1px solid %(LINE)s; padding: 7px 10px;
            selection-background-color: %(AMBER)s; selection-color: #000; font-family: %(MONO)s; }
QLineEdit:focus { border-color: %(AMBER)s; }
QLineEdit:read-only { color: %(MUTED)s; }
QComboBox { background: %(PANEL)s; border: 1px solid %(LINE)s; padding: 5px 10px; min-height: 18px; }
QComboBox:focus, QComboBox:on { border-color: %(AMBER)s; }
QComboBox:disabled { color: %(DIM)s; }
QComboBox QAbstractItemView { background: %(PANEL)s; border: 1px solid %(LINE)s;
    selection-background-color: %(PANEL2)s; selection-color: %(AMBER)s; outline: 0; }

QPushButton { background: %(PANEL2)s; border: 1px solid %(LINE)s; padding: 8px 16px;
              font-weight: 600; font-size: 11px; letter-spacing: 1px; }
QPushButton:hover { border-color: %(MUTED)s; background: #292e35; }
QPushButton:pressed { background: %(PANEL)s; }
QPushButton:disabled { color: %(DIM)s; background: %(PANEL)s; border-color: #23272d; }
QPushButton[kind="primary"] { background: %(AMBER)s; color: #111; border: 1px solid %(AMBER)s; }
QPushButton[kind="primary"]:hover { background: #ffc233; border-color: #ffc233; }
QPushButton[kind="primary"]:disabled { background: #3a3220; color: #6e6446; border-color: #3a3220; }
QPushButton[kind="warn"] { color: %(RED)s; border-color: #5a2f31; }
QPushButton[kind="warn"]:hover { border-color: %(RED)s; background: #2a1d1f; }
QPushButton[kind="warn"]:disabled { color: %(DIM)s; border-color: #23272d; }

QTableWidget { background: %(PANEL)s; border: 1px solid %(LINE)s; gridline-color: transparent;
               alternate-background-color: #1d2024; outline: 0; font-family: %(MONO)s; font-size: 12px; }
QTableWidget::item { padding: 3px 8px; border: none; }
QTableWidget::item:selected { background: #2c323a; color: #fff; }
QHeaderView { background: %(BG)s; }
QHeaderView::section { background: %(BG)s; color: %(MUTED)s; border: none; border-bottom: 2px solid %(LINE)s;
                       padding: 7px 8px; font-size: 10px; font-weight: 700; letter-spacing: 2px;
                       font-family: %(UI)s; }

QPlainTextEdit { background: #0e1012; border: 1px solid %(LINE)s; padding: 8px;
                 font-family: %(MONO)s; font-size: 12px; selection-background-color: %(AMBER)s;
                 selection-color: #000; }

QTabWidget::pane { border: 1px solid %(LINE)s; top: -1px; }
QTabBar::tab { background: %(BG)s; color: %(MUTED)s; padding: 7px 18px; border: 1px solid transparent;
               font-size: 10px; font-weight: 700; letter-spacing: 2px; }
QTabBar::tab:selected { color: %(AMBER)s; background: %(PANEL)s; border: 1px solid %(LINE)s; border-bottom-color: %(PANEL)s; }
QTabBar::tab:hover:!selected { color: %(TEXT)s; }

QScrollBar:vertical { background: %(BG)s; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #333941; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(DIM)s; }
QScrollBar:horizontal { background: %(BG)s; height: 10px; margin: 0; }
QScrollBar::handle:horizontal { background: #333941; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QSplitter::handle { background: %(BG)s; }
QSplitter::handle:vertical { height: 6px; }
QSplitter::handle:horizontal { width: 8px; }
QSplitter::handle:horizontal:hover { background: %(LINE)s; }
QPushButton[seg="true"] { color: %(MUTED)s; }
QPushButton[seg="true"]:checked { color: %(AMBER)s; border: 1px solid %(AMBER)s; }

QProgressBar { background: %(PANEL)s; border: none; max-height: 3px; min-height: 3px; }
QProgressBar::chunk { background: %(AMBER)s; }

QCheckBox { spacing: 8px; color: %(MUTED)s; background: transparent; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid %(MUTED)s; background: %(PANEL)s; }
QCheckBox::indicator:checked { background: %(AMBER)s; border-color: %(AMBER)s; }
QMessageBox { background: %(PANEL)s; }

QMenu { background: %(PANEL)s; border: 1px solid %(LINE)s; padding: 4px; }
QMenu::item { padding: 7px 28px 7px 14px; background: transparent; }
QMenu::item:selected { background: %(PANEL2)s; color: %(AMBER)s; }
QMenu::item:disabled { color: %(DIM)s; }
QMenu::separator { height: 1px; background: %(LINE)s; margin: 4px 8px; }
""" % dict(BG=BG, PANEL=PANEL, PANEL2=PANEL2, LINE=LINE, TEXT=TEXT, MUTED=MUTED, DIM=DIM,
           AMBER=AMBER, BLUE=BLUE, RED=RED, GREEN=GREEN, MONO=MONO, UI=UI)


# ------------------------------------------------------------ small widgets
class HazardBar(QWidget):
    """Thin diagonal hazard stripe used as the top edge of the window."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(5)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0b0c0e"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(AMBER))
        h, w, x = self.height(), self.width(), -self.height()
        while x < w:
            p.drawPolygon(QPolygonF([QPointF(x, h), QPointF(x + 9, h),
                                     QPointF(x + 9 + h, 0), QPointF(x + h, 0)]))
            x += 18


class Stat(QFrame):
    def __init__(self, caption, color):
        super().__init__()
        self.setObjectName("stat")
        self.setStyleSheet(f"#stat{{background:{PANEL};border:1px solid {LINE};"
                           f"border-left:3px solid {color};}}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 9, 14, 9)
        lay.setSpacing(0)
        cap = QLabel(caption)
        cap.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:700;letter-spacing:2px;")
        self.num = QLabel("-")
        self.num.setStyleSheet(f"color:{color};font-size:26px;font-weight:600;font-family:{MONO};")
        lay.addWidget(cap)
        lay.addWidget(self.num)
        self.color = color

    def set(self, n):
        self.num.setText(str(n))
        self.num.setStyleSheet(f"color:{self.color if n else DIM};font-size:26px;"
                               f"font-weight:600;font-family:{MONO};")


def button(text, kind=None, tip=None):
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if kind:
        b.setProperty("kind", kind)
    if tip:
        b.setToolTip(tip)
    return b


def caption(text, color=MUTED):
    l = QLabel(text)
    l.setStyleSheet(f"color:{color};font-size:10px;font-weight:700;letter-spacing:2px;")
    return l


# ------------------------------------------------------------ worker thread
class Emitter(io.TextIOBase):
    def __init__(self, sig, kind):
        self.sig, self.kind = sig, kind

    def write(self, s):
        if s:
            self.sig.emit(s, self.kind)
        return len(s or "")

    def flush(self):
        pass


class OutputRouter(io.TextIOBase):
    """Stands in for sys.stdout/sys.stderr and sends each thread's text to that thread's
    own target. 0.3.4 swapped the process-wide stream for the duration of a job, so text
    printed by any other thread at the same time landed in that job's log (or vanished)."""

    def __init__(self, fallback):
        self.fallback = fallback
        self._tls = threading.local()

    def write(self, s):
        target = getattr(self._tls, "target", None)
        if target is None:
            target = self.fallback
        if target is None:                     # pythonw: no console at all
            return len(s or "")
        try:
            return target.write(s)
        except Exception:                      # noqa: BLE001 - output must never break a job
            return len(s or "")

    def flush(self):
        target = getattr(self._tls, "target", None) or self.fallback
        try:
            if target is not None:
                target.flush()
        except Exception:                      # noqa: BLE001
            pass

    @contextlib.contextmanager
    def capture(self, target):
        prev = getattr(self._tls, "target", None)
        self._tls.target = target
        try:
            yield
        finally:
            self._tls.target = prev


class _Discard(io.TextIOBase):
    def write(self, s):
        return len(s or "")


_ROUTED = {}


def routers():
    """Install the per-thread routers (idempotent; call from the GUI thread)."""
    for name in ("stdout", "stderr"):
        cur = getattr(sys, name)
        if not isinstance(cur, OutputRouter):
            cur = OutputRouter(cur)
            setattr(sys, name, cur)
        _ROUTED[name] = cur
    return _ROUTED["stdout"], _ROUTED["stderr"]


@contextlib.contextmanager
def thread_output(out, err):
    o, e = _ROUTED.get("stdout"), _ROUTED.get("stderr")
    if o is None or e is None:                 # not installed: fall back to the old behaviour
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            yield
        return
    with o.capture(out), e.capture(err):
        yield


class Worker(QThread):
    out = pyqtSignal(str, str)
    result = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        so, se = Emitter(self.out, "out"), Emitter(self.out, "err")
        try:
            with thread_output(so, se):
                res = self.fn()
            self.result.emit(res)
        except SystemExit:
            self.failed.emit("")          # ghsync.die() already wrote the message to stderr
        except Exception as e:            # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


def compute_plan(root):
    root, cfg = ghsync.load_cfg(argparse.Namespace(dir=root))
    snap = ghsync.gather(root, cfg)
    protect = ghsync.protect_enabled(cfg)
    push, pull, conflict, same = ghsync.plan_actions(snap, "sync", protect=protect)
    # What a two-way pull would do: only reachable through the explicit override.
    _, locked_pull, _, _ = ghsync.plan_actions(snap, "pull") if protect else ({}, {}, {}, [])
    mirror = (ghsync.drift(snap) & set(push)) if protect else set()
    # Every local file that differs from GitHub could be uploaded by some action: scan them
    # all (cached by content, so only new or changed files cost anything).
    rfiles = snap["remote"]["files"]
    outgoing = {p: sha for p, sha in snap["local"].items()
                if rfiles.get(p) != sha and p not in snap["held"]}
    secret_findings = ghsync.find_secrets(root, outgoing)
    return dict(secrets=secret_findings, clean=ghsync.clean_targets(snap),
                root=root, cfg=cfg, snap=snap, base=snap["base"], local=snap["local"], remote=snap["remote"],
                push=push, pull=pull, conflict=conflict, same=len(same),
                held=ghsync.held_to_show(snap), protect=protect, mirror=mirror,
                locked_pull=locked_pull)


def same_root(a, b):
    return bool(a) and bool(b) and gp.canonical(a)[1] == gp.canonical(b)[1]


def bound_actions(plan, mode, only=None, resolve=None, allow=False):
    """What a run would execute from this plan, plus the digest that binds the run to it.
    allow=True is the one-time Protect local override."""
    protect = plan.get("protect", False) and not allow
    push, pull, _, _ = ghsync.plan_actions(plan["snap"], mode, only=only, resolve=resolve, protect=protect)
    return push, pull, ghsync.plan_digest(mode, push, pull)


class StatusWorker(QThread):
    """Dashboard status sweep: one project at a time, read-only, output discarded."""
    status = pyqtSignal(str, object)

    def __init__(self, items):
        super().__init__()
        self.items = items

    def run(self):
        with thread_output(_Discard(), _Discard()):
            for i, (pid, root) in enumerate(self.items):
                st = gp.project_status(root)
                st["root"] = root              # GHS-022: which folder this result describes
                self.status.emit(pid, st)
                if i < len(self.items) - 1:
                    time.sleep(0.2)            # gentle on GitHub's rate limit


class WatchWorker(QThread):
    """Background poll for the tray watcher. No stdout redirection, never overlaps a real job."""
    done = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            with thread_output(_Discard(), _Discard()):
                res = self.fn()
            self.done.emit(res)
        except SystemExit:
            self.failed.emit("not signed in, or folder not linked")
        except Exception as e:            # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}")


STATE_COLOR = {"ok": GREEN, "pending": AMBER, "conflict": RED,
               "error": "#8a929c", "paused": "#5c636c", "unknown": "#5c636c"}
_ICONS = {}


def make_icon(state):
    """Square status icon: up arrow (push) + down arrow (pull), coloured by state."""
    if state not in _ICONS:
        pm = QPixmap(128, 128)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(STATE_COLOR.get(state, MUTED)))
        p.drawRoundedRect(6, 6, 116, 116, 16, 16)
        p.setBrush(QColor("#111315"))
        p.drawPolygon(QPolygonF([QPointF(42, 22), QPointF(18, 56), QPointF(66, 56)]))
        p.drawRect(33, 56, 18, 48)
        p.drawPolygon(QPolygonF([QPointF(86, 106), QPointF(62, 72), QPointF(110, 72)]))
        p.drawRect(77, 24, 18, 48)
        p.end()
        _ICONS[state] = QIcon(pm)
    return _ICONS[state]


# -------------------------------------------------------------- main window
SIDEBAR_MIN, SIDEBAR_DEFAULT, SIDEBAR_MAX = 220, 300, 760


def natural_key(text):
    """Sort key: case-insensitive, with digit runs compared as numbers (proj2 < proj10)."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part)
            for part in re.split(r"(\d+)", text.casefold()) if part]


_LIVE_LOADERS = set()        # template lookups still running after their editor closed (GHS-020)


class TemplateLoader(QThread):
    done = pyqtSignal(object)

    def run(self):
        try:
            self.done.emit(ghsync.gitignore_templates())
        except Exception:                 # noqa: BLE001 - never let a lookup break the editor
            self.done.emit((sorted(ghsync._BUILTIN_TEMPLATES), "built-in"))


class IgnoreEditor(QDialog):
    """Create or edit a project's ignore file. Shows what the edit changes before saving."""

    def __init__(self, parent, root, remote_files=(), protect=True, name=".gitignore"):
        super().__init__(parent)
        self.root, self.remote_files, self.protect = root, list(remote_files), protect
        self.saved = None                 # name of the file written, once saved
        self.loaded_text = ""
        self.expect = None
        self.source = None
        self.setWindowTitle("Ignore rules")
        self.resize(760, 620)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(caption("FILE"))
        self.file_box = QComboBox()
        names = [".gitignore"] + [n for n in (".ghignore", ".packagerignore")
                                  if os.path.lexists(os.path.join(root, n))]
        self.file_box.addItems(names)
        top.addWidget(self.file_box)
        self.file_state = QLabel("")
        self.file_state.setStyleSheet(f"color:{MUTED};")
        top.addWidget(self.file_state, 1)
        lay.addLayout(top)

        trow = QHBoxLayout()
        trow.addWidget(caption("TEMPLATE"))
        self.tpl_box = QComboBox()
        self.tpl_box.setMinimumWidth(200)
        self.tpl_box.addItem("loading…")
        self.tpl_box.setEnabled(False)
        trow.addWidget(self.tpl_box)
        self.extras = QCheckBox("ADD OS AND EDITOR FILES")
        self.extras.setChecked(True)
        self.extras.setToolTip("Also ignore .DS_Store, Thumbs.db, desktop.ini, .vscode/, .idea/ and similar")
        self.extras.setStyleSheet("font-size:10px;font-weight:700;letter-spacing:2px;")
        trow.addWidget(self.extras)
        self.b_tpl = button("USE TEMPLATE", tip="Fill the editor from the selected template")
        self.b_tpl.setEnabled(False)
        self.b_tpl.clicked.connect(self.use_template)
        trow.addWidget(self.b_tpl)
        self.tpl_src = QLabel("")
        self.tpl_src.setStyleSheet(f"color:{MUTED};")
        trow.addWidget(self.tpl_src, 1)
        lay.addLayout(trow)

        self.edit = QPlainTextEdit()
        self.edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.edit.setStyleSheet(f"font-family:{MONO};font-size:12px;")
        lay.addWidget(self.edit, 1)
        hint = QLabel("One pattern per line, # for comments. Patterns ending in / match folders. "
                      "Lines starting with ! are skipped: ghsync never un-ignores. Built-in rules "
                      "(.git/, .ghsync/, caches, .env, venvs) always apply.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED};font-size:11px;")
        lay.addWidget(hint)

        brow = QHBoxLayout()
        brow.addStretch(1)
        self.b_cancel = button("CANCEL")
        self.b_save = button("SAVE", "primary")
        self.b_cancel.clicked.connect(self.reject)
        self.b_save.clicked.connect(self.save)
        brow.addWidget(self.b_cancel)
        brow.addWidget(self.b_save)
        lay.addLayout(brow)

        if name in names:
            self.file_box.setCurrentText(name)
        self.load_file(self.file_box.currentText())
        self.file_box.currentTextChanged.connect(self._switch_file)
        self.loader = TemplateLoader(self)
        self.loader.done.connect(self._templates_ready)
        self.loader.start()

    # ---- loading
    def name(self):
        return self.file_box.currentText()

    def _switch_file(self, name):
        if self.dirty() and QMessageBox.question(
                self, "Ignore rules", "Discard your changes to the other file?") != QMessageBox.StandardButton.Yes:
            self.file_box.blockSignals(True)
            self.file_box.setCurrentText(self._current)
            self.file_box.blockSignals(False)
            return
        self.load_file(name)

    def load_file(self, name):
        self._current = name
        try:
            text, sha = ghsync.read_ignore_text(self.root, name)
        except ghsync.GhsyncError as e:
            self.edit.setPlainText("")
            self.edit.setReadOnly(True)
            self.b_save.setEnabled(False)
            self.file_state.setText(f"can't edit: {e}")
            self.loaded_text, self.expect = "", None
            return
        self.edit.setReadOnly(False)
        self.b_save.setEnabled(True)
        self.expect = sha
        self.loaded_text = text or ""
        self.edit.setPlainText(self.loaded_text)
        if text is None:
            self.file_state.setText("doesn't exist yet: pick a template or type rules, then SAVE")
        else:
            rules = len(ghsync.ignore_patterns(text))
            self.file_state.setText(f"{rules} rule{'s' if rules != 1 else ''}")

    def _templates_ready(self, res):
        names, self.source = res
        self.tpl_box.clear()
        self.tpl_box.addItems(names)
        for pick in ("Python", "Node", "Generic"):
            if pick in names:
                self.tpl_box.setCurrentText(pick)
                break
        self.tpl_box.setEnabled(True)
        self.b_tpl.setEnabled(True)
        self.tpl_src.setText("from GitHub" if self.source == "github"
                             else "built-in (GitHub couldn't be reached)")

    def use_template(self):
        name = self.tpl_box.currentText()
        try:
            body = ghsync.gitignore_template(name, self.source)
        except ghsync.GhsyncError as e:
            QMessageBox.warning(self, "Template", str(e))
            return
        src = self.source if (self.source == "github" or name not in ghsync._BUILTIN_TEMPLATES) else "built-in"
        current = self.edit.toPlainText()
        if not current.strip():
            self.edit.setPlainText(ghsync.compose_gitignore(name, body, self.extras.isChecked(), src))
            return
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Use template")
        box.setText(f"The editor already has rules. Add the {name} template to the end, or replace "
                    "everything with it?")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                               | QMessageBox.StandardButton.Cancel)
        box.button(QMessageBox.StandardButton.Yes).setText("Add to end")
        box.button(QMessageBox.StandardButton.No).setText("Replace")
        box.setDefaultButton(QMessageBox.StandardButton.Yes)
        ans = box.exec()
        if ans == QMessageBox.StandardButton.Cancel:
            return
        extra = ghsync.GITIGNORE_EXTRAS if self.extras.isChecked() else ""
        if ans == QMessageBox.StandardButton.Yes:
            self.edit.setPlainText(current.rstrip("\n") + f"\n\n# --- {name} template ---\n"
                                   + body.strip("\n") + "\n" + ("\n" + extra if extra else ""))
        else:
            self.edit.setPlainText(ghsync.compose_gitignore(name, body, self.extras.isChecked(), src))

    # ---- saving
    def dirty(self):
        return self.edit.toPlainText() != self.loaded_text

    def _summary(self, pv):
        def lst(paths):
            shown = "\n".join(f"    {p}" for p in paths[:8])
            return shown + (f"\n    ... and {len(paths) - 8} more" if len(paths) > 8 else "")
        parts = []
        if pv["start"]:
            parts.append(f"WILL BE SYNCED ({len(pv['start'])}): ignored now, uploaded on the next "
                         f"PUSH or SYNC (the secrets check still applies):\n{lst(pv['start'])}")
        if pv["github"]:
            act = ("SYNC will remove them from GitHub, because Protect local mirrors this folder"
                   if self.protect else "SYNC will download them into this folder")
            parts.append(f"ON GITHUB ONLY ({len(pv['github'])}): ignored now, not after this. "
                         f"{act}:\n{lst(pv['github'])}")
        if pv["stop"]:
            parts.append(f"WILL STOP SYNCING ({len(pv['stop'])}): your copies are kept; any copies "
                         f"on GitHub stay until you use CLEAN UP:\n{lst(pv['stop'])}")
        return "\n\n".join(parts)

    def save(self):
        name, text = self.name(), self.edit.toPlainText()
        if self.expect is None and not text.strip():
            QMessageBox.information(self, "Ignore rules", f"{name} is empty, so nothing was saved.")
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        incomplete = None
        try:
            pv = ghsync.preview_ignore_edit(self.root, name, text, self.remote_files)
        except ghsync.PreviewIncomplete as e:
            pv, err, incomplete = None, str(e), e
        except ghsync.GhsyncError as e:
            pv, err = None, str(e)
        finally:
            QApplication.restoreOverrideCursor()
        if incomplete is not None:
            # GHS-019: never present a partial preview as complete. Saving is still the user's
            # call (it uploads nothing by itself), but it takes a deliberate choice.
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle(f"Save {name}")
            box.setText(f"Can't show what this change does: {err}\n\nFiles in those places could "
                        "start syncing after you save, without being listed here. Fix access to them "
                        "and try again, or save anyway and check the change list carefully before "
                        "your next PUSH or SYNC.")
            box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel)
            box.button(QMessageBox.StandardButton.Save).setText("Save anyway")
            box.setDefaultButton(QMessageBox.StandardButton.Cancel)
            if box.exec() != QMessageBox.StandardButton.Save:
                return
            self._write(name, text)
            return
        if pv is None:
            QMessageBox.warning(self, "Ignore rules", f"Can't check this change:\n\n{err}")
            return
        summary = self._summary(pv)
        if summary:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle(f"Save {name}")
            box.setText(f"Saving {name} changes what gets synced:\n\n{summary}\n\nNothing is synced "
                        "until you press PUSH or SYNC, and you'll see the full list first.")
            box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel)
            box.setDefaultButton(QMessageBox.StandardButton.Save)
            if box.exec() != QMessageBox.StandardButton.Save:
                return
        self._write(name, text)

    def _write(self, name, text):
        try:
            ghsync.save_ignore_file(self.root, name, text, self.expect)
        except ghsync.GhsyncError as e:
            QMessageBox.warning(self, "Ignore rules", f"{name} was not saved:\n\n{e}")
            return
        self.saved = name
        self.loaded_text = text
        self.accept()

    def reject(self):
        if self.dirty() and self.saved is None:
            if QMessageBox.question(self, "Ignore rules", "Discard your changes?") != QMessageBox.StandardButton.Yes:
                return
        super().reject()

    def done(self, r):
        # GHS-020: never wait for the template lookup on the GUI thread. A lookup still
        # running is detached from this dialog and kept alive until it finishes.
        if self.loader.isRunning():
            loader = self.loader
            with contextlib.suppress(TypeError, RuntimeError):
                loader.done.disconnect(self._templates_ready)
            loader.setParent(None)
            _LIVE_LOADERS.add(loader)
            # wait() here returns at once: 'finished' is the thread's last act
            loader.finished.connect(lambda: (loader.wait(), _LIVE_LOADERS.discard(loader)))
        super().done(r)


class Main(QMainWindow):
    LOCAL_POLL_MS = 5000      # how often the folder is checked for edits
    REMOTE_EVERY = 12         # check GitHub every N local polls (12 x 5 s = once a minute)
    STATUS_EVERY_MS = 5 * 60 * 1000   # dashboard sweep of the other projects

    def __init__(self, folder=None):
        super().__init__()
        routers()
        self.setWindowTitle("GHSYNC")
        self.setWindowIcon(make_icon("pending"))
        self.resize(1280, 760)
        self.setMinimumHeight(560)          # width: the layout decides, so no button is ever clipped
        self.settings = QSettings("ghsync", "gui")
        self.root = None
        self.projects = []              # registry entries
        self.statuses = {}              # project id -> project_status() result
        self._status_busy = False
        self._status_again = False
        self.plan = None
        self.cfg = None
        self.busy = False
        self.last_refresh = 0.0
        self._workers = set()
        self._queued_action = False     # a confirmed action waiting for a running job
        self._confirming = False        # a confirmation dialog is open
        # watcher state
        self.watch_on = self.settings.value("watch", True, type=bool)
        self.watch_busy = False
        self.watch_error = None
        self.last_local = None
        self.local_dirty = False
        self.last_sig = None
        self.last_held = None
        self.tick_n = 0
        self.tray_state = "unknown"
        self._quitting = False
        self._told_tray = False
        self._build()
        self._build_tray()
        QShortcut(QKeySequence("F5"), self, activated=self.refresh)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.watch_tick)
        self.timer.start(self.LOCAL_POLL_MS)
        self.status_timer = QTimer(self)
        self.status_timer.timeout.connect(self.check_all)
        self.status_timer.start(self.STATUS_EVERY_MS)
        self.load_folder(self._initial_root(folder))
        self.check_all()

    # ---- layout
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(HazardBar())

        body = QVBoxLayout()
        body.setContentsMargins(20, 16, 20, 12)
        body.setSpacing(12)
        outer.addLayout(body, 1)

        # header
        head = QHBoxLayout()
        mark = QLabel("GH<span style='color:%s'>SYNC</span>" % AMBER)
        mark.setTextFormat(Qt.TextFormat.RichText)
        mark.setStyleSheet("font-size:20px;font-weight:800;letter-spacing:5px;")
        self.repo_lbl = QLabel("")
        self.repo_lbl.setStyleSheet(f"color:{MUTED};font-family:{MONO};font-size:12px;")
        self.pill = QLabel("")
        head.addWidget(mark)
        head.addStretch(1)
        head.addWidget(self.repo_lbl)
        head.addSpacing(12)
        head.addWidget(self.pill)
        body.addLayout(head)

        # sidebar | main panel, with a draggable divider (0.8); the width is remembered
        self.side_split = QSplitter(Qt.Orientation.Horizontal)
        self.side_split.setChildrenCollapsible(False)
        self.side_split.setHandleWidth(8)
        body.addWidget(self.side_split, 1)
        self.side_split.addWidget(self._sidebar())
        main_w = QWidget()
        right = QVBoxLayout(main_w)
        right.setContentsMargins(8, 0, 0, 0)
        right.setSpacing(12)
        self.side_split.addWidget(main_w)
        self.side_split.setStretchFactor(0, 0)
        self.side_split.setStretchFactor(1, 1)
        self._sidebar_applied = False
        self._apply_sidebar_width()            # provisional; exact once the window has its size
        self.side_split.splitterMoved.connect(
            lambda *_: self.settings.setValue("sidebar_width", self.side_split.sizes()[0]))

        # folder bar
        frow = QHBoxLayout()
        frow.setSpacing(8)
        self.folder_edit = QLineEdit()
        self.folder_edit.setReadOnly(True)
        self.folder_edit.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        frow.addWidget(caption("FOLDER"))
        frow.addWidget(self.folder_edit, 1)
        self.b_ignore = button("EDIT .GITIGNORE", tip="Create or edit this project's ignore rules")
        self.b_ignore.setMinimumWidth(self.b_ignore.sizeHint().width() + 2 * len("CREATE .GITIGNORE") + 30)
        self.b_ignore.clicked.connect(self.edit_ignore)
        self.b_ignore.setEnabled(False)
        frow.addWidget(self.b_ignore)
        right.addLayout(frow)

        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        self.stack.addWidget(self._connect_page())
        self.stack.addWidget(self._main_page())

        # footer
        foot = QVBoxLayout()
        foot.setContentsMargins(0, 0, 0, 0)
        foot.setSpacing(0)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        foot.addWidget(self.progress)
        sb = QWidget()
        sbl = QHBoxLayout(sb)
        sbl.setContentsMargins(20, 6, 20, 8)
        self.status = QLabel("READY")
        self.status.setStyleSheet(f"color:{MUTED};font-size:10px;font-weight:700;letter-spacing:2px;")
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        sbl.addWidget(self.status, 1)
        sbl.addStretch(1)
        self.watch_chk = QCheckBox("WATCH FOLDER")
        self.watch_chk.setChecked(self.watch_on)
        self.watch_chk.setToolTip("Poll the folder and GitHub in the background and notify you "
                                  "when changes are waiting. Closing the window keeps watching in the tray.")
        self.watch_chk.setStyleSheet("font-size:10px;font-weight:700;letter-spacing:2px;")
        self.watch_chk.toggled.connect(self.set_watch)
        sbl.addWidget(self.watch_chk)
        sbl.addSpacing(18)
        self.protect_chk = QCheckBox("PROTECT LOCAL")
        self.protect_chk.setChecked(True)
        self.protect_chk.setEnabled(False)
        self.protect_chk.setToolTip("This folder is the source of truth. Nothing in it is replaced or "
                                    "deleted; SYNC makes GitHub mirror it. PULL and KEEP GITHUB ask first "
                                    "and back files up to .ghsync/backup/.")
        self.protect_chk.setStyleSheet("font-size:10px;font-weight:700;letter-spacing:2px;")
        self.protect_chk.toggled.connect(self.set_protect)
        sbl.addWidget(self.protect_chk)
        sbl.addSpacing(18)
        hint = QLabel("F5 REFRESH")
        hint.setStyleSheet(f"color:{DIM};font-size:10px;font-weight:700;letter-spacing:2px;")
        sbl.addWidget(hint)
        foot.addWidget(sb)
        outer.addLayout(foot)

    def _sidebar(self):
        box = QWidget()
        box.setMinimumWidth(SIDEBAR_MIN)
        box.setMaximumWidth(SIDEBAR_MAX)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(caption("PROJECTS"))
        self.proj_count = QLabel("")
        self.proj_count.setStyleSheet(f"color:{DIM};font-size:10px;font-weight:700;letter-spacing:1px;")
        top.addWidget(self.proj_count)
        top.addStretch(1)
        self.sort_added = button("ADDED", tip="List projects in the order you added them (newest at the bottom)")
        self.sort_name = button("A–Z", tip="List projects alphabetically")
        for b in (self.sort_added, self.sort_name):
            b.setCheckable(True)
            b.setProperty("seg", True)
            b.setStyleSheet("padding:3px 8px;font-size:9px;")
            top.addWidget(b)
        self.project_sort = "name" if self.settings.value("project_sort", "added") == "name" else "added"
        self.sort_added.setChecked(self.project_sort == "added")
        self.sort_name.setChecked(self.project_sort == "name")
        self.sort_added.clicked.connect(lambda: self.set_project_sort("added"))
        self.sort_name.clicked.connect(lambda: self.set_project_sort("name"))
        lay.addLayout(top)
        self.proj_filter = QLineEdit()
        self.proj_filter.setPlaceholderText("Filter projects…  (Ctrl+F)")
        self.proj_filter.setClearButtonEnabled(True)
        self.proj_filter.setToolTip("Show only projects whose name or folder contains this text")
        self.proj_filter.textChanged.connect(lambda _t: self._render_projects())
        lay.addWidget(self.proj_filter)
        QShortcut(QKeySequence.StandardKey.Find, self,
                  activated=lambda: (self.proj_filter.setFocus(), self.proj_filter.selectAll()))
        t = self.proj_table = QTableWidget(0, 2)
        t.setHorizontalHeaderLabels(["PROJECT", "STATUS"])
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(26)
        t.setShowGrid(False)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setHighlightSections(False)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        t.cellClicked.connect(self._project_clicked)
        t.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        t.customContextMenuRequested.connect(self._project_menu)
        lay.addWidget(t, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.b_add = button("ADD", tip="Add a project folder to the list")
        self.b_remove = button("REMOVE", tip="Remove the selected project from the list. "
                                             "Its folder and GitHub repo are not touched.")
        self.b_check = button("CHECK ALL", tip="Check every project's status now "
                                               "(one GitHub request per project)")
        self.b_add.clicked.connect(self.browse)
        self.b_remove.clicked.connect(lambda: self.remove_project_root(self._selected_project_root()))
        self.b_check.clicked.connect(self.check_all)
        for b in (self.b_add, self.b_remove, self.b_check):
            row.addWidget(b)
        lay.addLayout(row)
        return box

    def _main_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.st_push, self.st_pull = Stat("PUSH  /  LOCAL > GITHUB", AMBER), Stat("PULL  /  GITHUB > LOCAL", BLUE)
        self.st_conf, self.st_same = Stat("CONFLICT", RED), Stat("IN SYNC", GREEN)
        for s in (self.st_push, self.st_pull, self.st_conf, self.st_same):
            stats.addWidget(s, 1)
        lay.addLayout(stats)

        split = QSplitter(Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)

        # change table (+ empty state)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["DIRECTION", "CHANGE", "PATH"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hh.setHighlightSections(False)
        hh.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.table.setColumnWidth(0, 130)
        self.table.setColumnWidth(1, 90)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self.diff_selected())
        self.empty = QLabel("")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setStyleSheet(f"background:{PANEL};border:1px solid {LINE};color:{MUTED};"
                                 f"font-size:11px;font-weight:700;letter-spacing:3px;")
        self.tstack = QStackedWidget()
        self.tstack.addWidget(self.table)
        self.tstack.addWidget(self.empty)
        split.addWidget(self.tstack)

        # log + diff tabs
        self.tabs = QTabWidget()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        self.diff = QPlainTextEdit()
        self.diff.setReadOnly(True)
        self.diff.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.diff.setPlainText("Select a file and press DIFF (or double-click it).")
        self.tabs.addTab(self.log, "LOG")
        self.tabs.addTab(self.diff, "DIFF")
        split.addWidget(self.tabs)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay.addWidget(split, 1)

        # action bar
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.msg = QLineEdit()
        self.msg.setPlaceholderText("Commit message (optional)")
        self.b_keep_local = button("KEEP LOCAL", "warn", "Selected conflicts: overwrite GitHub with your local version")
        self.b_keep_remote = button("KEEP GITHUB", "warn", "Selected conflicts: overwrite your local file with the GitHub version")
        self.b_diff = button("DIFF")
        self.b_refresh = button("REFRESH")
        self.b_pull = button("PULL")
        self.b_push = button("PUSH")
        self.b_sync = button("SYNC", "primary")
        self.b_clean = button("CLEAN UP", "warn", "Remove files your ignore rules exclude from GitHub "
                                                  "(the copies in this folder are kept)")
        self.b_clean.clicked.connect(self.do_clean)
        self.b_keep_local.clicked.connect(lambda: self.resolve("local"))
        self.b_keep_remote.clicked.connect(lambda: self.resolve("remote"))
        self.b_diff.clicked.connect(self.diff_selected)
        self.b_refresh.clicked.connect(self.refresh)
        self.b_pull.clicked.connect(lambda: self.do_sync("pull"))
        self.b_push.clicked.connect(lambda: self.do_sync("push"))
        self.b_sync.clicked.connect(lambda: self.do_sync("sync"))
        lay.addWidget(self.msg)                  # own row: the buttons below never get squeezed
        for b in (self.b_keep_local, self.b_keep_remote, self.b_diff, self.b_clean):
            bar.addWidget(b)
        bar.addStretch(1)
        for b in (self.b_refresh, self.b_pull, self.b_push, self.b_sync):
            bar.addWidget(b)
        for b in (self.b_keep_local, self.b_keep_remote, self.b_diff, self.b_clean,
                  self.b_refresh, self.b_pull, self.b_push, self.b_sync):
            # never clip a label (the window grows instead); sizeHint ignores the QSS letter-spacing
            b.setMinimumWidth(b.sizeHint().width() + 2 * len(b.text()) + 8)
        self.b_clean.setVisible(False)
        lay.addLayout(bar)
        self.action_widgets = [self.msg, self.b_keep_local, self.b_keep_remote, self.b_diff, self.b_clean,
                               self.b_refresh, self.b_pull, self.b_push, self.b_sync]
        return page

    def _connect_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(16)

        self.c_title = QLabel("")
        self.c_title.setStyleSheet(f"font-size:15px;font-weight:700;letter-spacing:3px;color:{AMBER};")
        self.c_sub = QLabel("")
        self.c_sub.setWordWrap(True)
        self.c_sub.setStyleSheet(f"color:{MUTED};")
        lay.addWidget(self.c_title)
        lay.addWidget(self.c_sub)

        # token card
        self.token_card = self._card()
        tl = self.token_card.layout()
        tl.addWidget(caption("01   GITHUB TOKEN"))
        hint = QLabel("Create a <b>fine-grained</b> token at github.com/settings/tokens with "
                      "<b>Contents: read and write</b> on the repos you sync (add <b>Administration: "
                      "write</b> only if you want to create repos from here). It is stored in your user folder.")
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color:{MUTED};")
        tl.addWidget(hint)
        trow = QHBoxLayout()
        self.token_edit = QLineEdit()
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_edit.setPlaceholderText("ghp_...")
        self.token_edit.returnPressed.connect(self.do_login)
        b = button("SAVE TOKEN", "primary")
        b.clicked.connect(self.do_login)
        trow.addWidget(self.token_edit, 1)
        trow.addWidget(b)
        tl.addLayout(trow)
        lay.addWidget(self.token_card)

        # create / link cards
        self.setup_row = QWidget()
        row = QHBoxLayout(self.setup_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        c1 = self._card()
        l1 = c1.layout()
        l1.addWidget(caption("02A   CREATE NEW REPO FROM THIS FOLDER"))
        d1 = QLabel("Creates the repository on GitHub and uploads everything in the folder. No file-count limit.")
        d1.setWordWrap(True)
        d1.setStyleSheet(f"color:{MUTED};")
        l1.addWidget(d1)
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText("repo-name")
        self.public_chk = QCheckBox("Public repository (default is private)")
        b1 = button("CREATE && UPLOAD", "primary")
        b1.clicked.connect(self.do_create)
        l1.addWidget(self.new_name)
        l1.addWidget(self.public_chk)
        l1.addStretch(1)
        l1.addWidget(b1)

        c2 = self._card()
        l2 = c2.layout()
        l2.addWidget(caption("02B   LINK TO AN EXISTING REPO"))
        d2 = QLabel("Compares this folder with the repo. Files that are identical show as in sync; "
                    "only real differences appear in the list.")
        d2.setWordWrap(True)
        d2.setStyleSheet(f"color:{MUTED};")
        l2.addWidget(d2)
        self.link_name = QLineEdit()
        self.link_name.setPlaceholderText("owner/repo")
        b2 = button("LINK && COMPARE")
        b2.clicked.connect(self.do_link)
        l2.addWidget(self.link_name)
        l2.addStretch(1)
        l2.addWidget(b2)
        row.addWidget(c1, 1)
        row.addWidget(c2, 1)
        lay.addWidget(self.setup_row)

        self.connect_log = QLabel("")   # reserved spacing
        lay.addStretch(1)
        return page

    def _card(self):
        f = QFrame()
        f.setObjectName("card")
        f.setStyleSheet(f"#card{{background:{PANEL};border:1px solid {LINE};}}")
        l = QVBoxLayout(f)
        l.setContentsMargins(16, 14, 16, 14)
        l.setSpacing(10)
        return f

    # ---- helpers
    def has_token(self):
        return bool(os.environ.get("GITHUB_TOKEN")) or os.path.exists(ghsync.TOKEN_FILE)

    def cfg_path(self):
        return os.path.join(self.root or "", ghsync.STATE_DIR, "config.json")

    def set_pill(self, text, color):
        self.pill.setText(text)
        self.pill.setStyleSheet(f"color:{color};border:1px solid {color};padding:3px 10px;"
                                f"font-size:10px;font-weight:700;letter-spacing:2px;")
        self.pill.setVisible(bool(text))

    def set_status(self, text, color=MUTED):
        self.status.setText(text.upper())
        self.status.setToolTip(text)
        self.status.setStyleSheet(f"color:{color};font-size:10px;font-weight:700;letter-spacing:2px;")

    def set_busy(self, busy, text=""):
        self.busy = busy
        self.progress.setRange(0, 0 if busy else 1)
        self.progress.setValue(0)
        for w in self.action_widgets:
            w.setEnabled(not busy)
        self.b_add.setEnabled(not busy)
        self._update_ignore_button()
        self._render_projects()
        if busy:
            self.set_status(text, AMBER)
        else:
            self.update_buttons()

    def log_write(self, text, kind="out"):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(RED if kind == "err" else
                                 AMBER if kind == "mark" else TEXT))
        cur = self.log.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        cur.insertText(text, fmt)
        self.log.setTextCursor(cur)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    def selected_rows(self):
        rows = sorted({i.row() for i in self.table.selectedItems()})
        out = []
        for r in rows:
            it = self.table.item(r, 0)
            pit = self.table.item(r, 2)
            out.append((it.data(Qt.ItemDataRole.UserRole),
                        pit.data(Qt.ItemDataRole.UserRole) or pit.text()))
        return out

    def update_buttons(self):
        if self.busy:
            return
        sel = self.selected_rows()
        has_conf = any(d == "conflict" for d, _ in sel)
        has_mirror = any(d == "mirror" for d, _ in sel)
        self.b_keep_local.setEnabled(has_conf)
        self.b_keep_remote.setEnabled(has_conf or has_mirror)
        self.b_diff.setEnabled(bool(sel))
        if self.plan:
            self.b_pull.setEnabled(bool(self.plan["pull"] or self.plan.get("locked_pull")))
            self.b_push.setEnabled(bool(self.plan["push"]))
            self.b_sync.setEnabled(bool(self.plan["push"] or self.plan["pull"]))
            self.b_clean.setEnabled(bool(self.plan.get("clean")))
            self.b_clean.setVisible(bool(self.plan.get("clean")))
        else:
            self.b_clean.setEnabled(False)
            self.b_clean.setVisible(False)

    # ---- jobs
    def run_job(self, fn, label, on_ok=None, then_refresh=False, queued=False):
        user_action = label != "Scanning"
        if self.busy or self.watch_busy:
            if self.busy and not user_action:
                return                   # a refresh behind other work is pointless
            if user_action and not queued:
                # Never drop something the user confirmed: wait for the running job.
                if self._queued_action:
                    return               # one waiting action at a time
                self._queued_action = True
                if self.busy:
                    self.log_write(f"\n> {label.upper()} - waiting for the current scan to finish\n", "mark")
            QTimer.singleShot(150, lambda: self.run_job(fn, label, on_ok, then_refresh,
                                                        queued=queued or user_action))
            return
        if user_action:
            self._queued_action = False
        self.set_busy(True, label)
        self.log_write(f"\n> {label.upper()}\n", "mark")
        w = Worker(fn)
        self._workers.add(w)
        w.out.connect(self.log_write)
        w.result.connect(lambda res: self._job_ok(res, on_ok, then_refresh))
        w.failed.connect(lambda msg: self._job_failed(msg, then_refresh))
        w.finished.connect(lambda: self._workers.discard(w))
        w.start()

    def _job_ok(self, res, on_ok, then_refresh):
        self.set_busy(False)
        self.set_status("Done", GREEN)
        if on_ok:
            on_ok(res)
        if then_refresh:
            self.refresh()

    def _job_failed(self, msg, then_refresh=False):
        self.set_busy(False)
        if msg:
            self.log_write(msg + "\n", "err")
        self.set_status("Failed - see log", RED)
        if self.stack.currentIndex() == 1:
            self.tabs.setCurrentIndex(0)
        if then_refresh:          # e.g. the plan changed after confirmation: show the new one
            self.refresh()

    # ---- folder / state
    def browse(self):
        if self.busy or self._queued_action:
            return
        d = QFileDialog.getExistingDirectory(self, "Add project folder", self.root or os.getcwd())
        if not d:
            return
        entry = self._registered(d) or self.add_project_path(d)
        if entry:
            self.select_project_root(entry["root"])

    # ---- projects
    def _safe_registry(self):
        try:
            return gp.load_registry()
        except gp.RegistryError as e:
            self.log_write(f"\n[projects] {e}\n", "err")
            return None

    def _registered(self, root):
        return gp.find(self.projects, root) if root else None

    def _initial_root(self, folder):
        entries = self._safe_registry() or []
        if folder and not gp.find(entries, folder):
            if not self.add_project_path(folder, sweep=False):
                folder = None            # GHS-015: a folder the registry rejected never becomes active
        if not entries and not self.settings.value("migrated", False, type=bool):
            old = self.settings.value("folder", "")      # 0.3.x remembered a single folder
            if old and os.path.isdir(os.path.join(old, ghsync.STATE_DIR)):
                self.add_project_path(old, sweep=False)
            self.settings.setValue("migrated", True)
        self.reload_projects()
        if folder:
            return gp.canonical(folder)[0]
        last = self.settings.value("folder", "")
        if last and self._registered(last):
            return gp.canonical(last)[0]
        if self.projects:
            return self.projects[0]["root"]
        return None                      # nothing registered: empty state, use ADD

    def reload_projects(self):
        try:
            gp.record_destinations()     # GHS-021: keep each project's repo on record
        except gp.RegistryError:
            pass                         # a damaged list is reported by _safe_registry below
        entries = self._safe_registry()
        if entries is not None:
            self.projects = entries
        self.statuses = {k: v for k, v in self.statuses.items() if any(e["id"] == k for e in self.projects)}
        self._render_projects()

    STATUS_TEXT = {"clean": ("IN SYNC", GREEN), "remote": ("GITHUB CHANGED", BLUE),
                   "both": ("BOTH CHANGED", AMBER), "new": ("NEVER SYNCED", AMBER),
                   "unlinked": ("NOT LINKED", MUTED), "error": ("ERROR", RED)}

    def _status_label(self, entry, clash_ids):
        if not os.path.isdir(entry["root"]):
            return ("FOLDER MISSING", RED, f"{entry['root']} doesn't exist. Moved it? Right-click → "
                    "Change location… to point ghsync at its new place.")
        if entry["id"] in clash_ids:
            return "CLASH", RED, "Another project in the list syncs to the same repo and branch."
        st = self.statuses.get(entry["id"])
        if not st:
            return "…", MUTED, "Not checked yet"
        tip = st.get("repo") or ""
        if st.get("error"):
            tip = st["error"]
        if st.get("plan_text"):
            return st["plan_text"], st.get("plan_color", AMBER), tip
        if st["state"] == "local":
            n = st["local_changes"]
            return f"{n} LOCAL CHANGE{'S' if n != 1 else ''}", AMBER, tip
        text, color = self.STATUS_TEXT.get(st["state"], ("?", MUTED))
        return text, color, tip

    def _render_projects(self):
        t = self.proj_table
        clash_ids = gp.clashes(self.projects)
        shown = self.visible_projects()
        n = len(self.projects)
        self.proj_count.setText(f"{len(shown)} OF {n}" if len(shown) != n else str(n))
        t.blockSignals(True)
        t.setRowCount(len(shown))
        current = None
        for r, e in enumerate(shown):
            name = QTableWidgetItem(e["name"])
            name.setToolTip(f"{e['name']}\n{e['root']}")
            name.setData(Qt.ItemDataRole.UserRole, e["root"])
            text, color, tip = self._status_label(e, clash_ids)
            stat = QTableWidgetItem(text)
            stat.setForeground(QColor(color))
            stat.setToolTip(tip)
            t.setItem(r, 0, name)
            t.setItem(r, 1, stat)
            if self.root and same_root(e["root"], self.root):
                current = r
        if current is not None:
            t.selectRow(current)
        else:
            t.clearSelection()
        t.blockSignals(False)
        self.b_remove.setEnabled(current is not None and not self.busy)

    def visible_projects(self):
        """The list as shown: filtered by the filter box, in the chosen order. Rows carry their
        folder, so order never decides which project a click opens."""
        needle = self.proj_filter.text().strip().casefold() if hasattr(self, "proj_filter") else ""
        items = [e for e in self.projects
                 if not needle or needle in e["name"].casefold() or needle in e["root"].casefold()]
        if self.project_sort == "name":
            items.sort(key=lambda e: (natural_key(e["name"]), e["root"].casefold()))
        return items

    def set_project_sort(self, mode):
        self.project_sort = "name" if mode == "name" else "added"
        self.sort_added.setChecked(self.project_sort == "added")
        self.sort_name.setChecked(self.project_sort == "name")
        self.settings.setValue("project_sort", self.project_sort)
        self._render_projects()
        rows = {i.row() for i in self.proj_table.selectedItems()}
        if rows:                                   # keep the open project in view
            self.proj_table.scrollToItem(self.proj_table.item(min(rows), 0))

    def _selected_project_root(self):
        rows = {i.row() for i in self.proj_table.selectedItems()}
        if not rows:
            return None
        return self.proj_table.item(min(rows), 0).data(Qt.ItemDataRole.UserRole)

    def _project_menu(self, pos):
        item = self.proj_table.itemAt(pos)
        if item is None:
            return
        root = self.proj_table.item(item.row(), 0).data(Qt.ItemDataRole.UserRole)
        menu = self.project_menu(root)
        menu.exec(self.proj_table.viewport().mapToGlobal(pos))

    def project_menu(self, root):
        """Right-click menu for a project row (doesn't change which project is open)."""
        menu = QMenu(self)
        a = menu.addAction("Open project folder")
        a.setEnabled(os.path.isdir(root))
        a.triggered.connect(lambda: self.open_project_folder(root))
        url = self.github_url(root)
        b = menu.addAction("Open on GitHub")
        b.setEnabled(url is not None)
        b.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(url)))
        menu.addSeparator()
        c = menu.addAction("Change location…")
        c.setToolTip("You moved the folder? Point ghsync at its new place (nothing is moved)")
        c.triggered.connect(lambda: self.relocate_project_root(root))
        return menu

    def relocate_project_root(self, root, new_path=None):
        """Point a listed project at the folder's new place, after the user moved it.
        ghsync moves nothing: only its list entry changes. Returns True if it changed."""
        entry = self._registered(root)
        if not entry:
            return False
        if self.busy or self._queued_action:
            self.set_status("Wait for the current operation to finish", AMBER)
            return False
        if new_path is None:
            start = entry["root"]
            while start and not os.path.isdir(start) and os.path.dirname(start) != start:
                start = os.path.dirname(start)           # nearest folder that still exists
            self._confirming = True
            try:
                new_path = QFileDialog.getExistingDirectory(
                    self, f"Where is '{entry['name']}' now?", start or os.getcwd())
            finally:
                self._confirming = False
            if not new_path:
                return False
        try:
            info = gp.relocation_check(entry["id"], new_path)
        except gp.RegistryError as e:
            self.log_write(f"\n[projects] Can't use {new_path} for '{entry['name']}': {e}\n", "err")
            self._message(QMessageBox.Icon.Warning, "Change location", f"Can't use that folder:\n\n{e}")
            return False
        dest = (f"syncs to {info['dest'][0]}/{info['dest'][1]} · {info['dest'][2]}" if info["dest"]
                else "is NOT LINKED to GitHub")
        note = ("\n\nThe old folder still exists. It will no longer be listed, and syncing it will be "
                "refused because the new location owns its repo. Delete it yourself once you're sure."
                if info["old_exists"] else "")
        if info["verified"]:
            check = "\n\nVerified: it syncs to the same repo and branch as before."
        elif not info["known"]:
            check = ("\n\nCAN'T VERIFY: ghsync has no record of which repo this project synced to "
                     "(it was listed before 0.7.1 and its folder is gone), so it can't confirm this is "
                     "the same project. Only continue if you're sure.")
        else:
            check = ("\n\nCAN'T VERIFY: the project isn't linked to GitHub, so there is no repo to "
                     "compare. Only continue if you're sure this is the same folder.")
        if self._ask(f"Change location of '{entry['name']}'?\n\nFrom:  {entry['root']}\nTo:      "
                     f"{info['root']}\n\nThe new folder {dest}. Nothing is moved or synced: only "
                     f"ghsync's list entry changes.{check}{note}",
                     default_no=not info["verified"]) != QMessageBox.StandardButton.Yes:
            return False
        try:
            new = gp.relocate_project(entry["id"], new_path, info["dest"])
        except gp.RegistryError as e:
            self.log_write(f"\n[projects] {e}\n", "err")
            self._message(QMessageBox.Icon.Warning, "Change location", str(e))
            return False
        self.log_write(f"\n[projects] '{entry['name']}' now points at {new['root']} "
                       f"(was {entry['root']}). Nothing was moved.\n", "mark")
        was_current = same_root(entry["root"], self.root) if self.root else False
        self.statuses.pop(entry["id"], None)
        self.reload_projects()
        if was_current:
            self.load_folder(new["root"])
        else:
            self.check_all()
        return True

    def _ask(self, text, default_no=False):
        self._confirming = True
        try:
            buttons = QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            default = QMessageBox.StandardButton.No if default_no else QMessageBox.StandardButton.Yes
            return QMessageBox.question(self, "Change location", text, buttons, default)
        finally:
            self._confirming = False

    def _message(self, icon, title, text):
        box = QMessageBox(self)
        box.setIcon(icon)
        box.setWindowTitle(title)
        box.setText(text)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        self._confirming = True
        try:
            box.exec()
        finally:
            self._confirming = False

    def open_project_folder(self, root):
        if not os.path.isdir(root):
            self.set_status("That folder no longer exists", RED)
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(root)):
            self.set_status("Couldn't open the folder", RED)

    @staticmethod
    def github_url(root):
        cfg = ghsync.read_json(os.path.join(root, ghsync.STATE_DIR, "config.json"), None)
        try:
            ghsync.validate_cfg(cfg)
        except ghsync.GhsyncError:
            return None
        q = urllib.parse.quote
        return (f"https://github.com/{q(cfg['owner'], safe='')}/{q(cfg['repo'], safe='')}"
                f"/tree/{q(cfg['branch'], safe='/')}")

    # ---- ignore rules
    def _update_ignore_button(self):
        if not self.root:
            self.b_ignore.setText("EDIT .GITIGNORE")
            self.b_ignore.setEnabled(False)
            return
        exists = os.path.lexists(os.path.join(self.root, ".gitignore"))
        self.b_ignore.setText("EDIT .GITIGNORE" if exists else "CREATE .GITIGNORE")
        self.b_ignore.setEnabled(not self.busy)

    def edit_ignore(self):
        if not self.root or self.busy:
            return
        remote = []
        if self.plan and same_root(self.plan.get("root", ""), self.root):
            remote = list(self.plan["remote"]["files"])
        protect = ghsync.protect_enabled(self.cfg) if self.cfg else True
        dlg = IgnoreEditor(self, self.root, remote, protect)
        self._confirming = True
        try:
            dlg.exec()
        finally:
            self._confirming = False
        if dlg.saved:
            self.log_write(f"\n[ignore] Saved {dlg.saved}. Refreshing the change list.\n", "mark")
            self._update_ignore_button()
            self.refresh()

    def _project_clicked(self, row, _col):
        root = self.proj_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self.select_project_root(root)

    def add_project_path(self, path, select=False, sweep=True):
        """Register a folder. Returns the entry, or None (the reason is logged)."""
        try:
            entry = gp.add_project(path)
        except gp.RegistryError as e:
            self.log_write(f"\n[projects] Can't add {path}: {e}\n", "err")
            self.set_status("Project not added - see log", RED)
            self._render_projects()
            return None
        self.log_write(f"\n[projects] Added '{entry['name']}' ({entry['root']}).\n", "mark")
        self.reload_projects()
        if select:
            self.select_project_root(entry["root"])
        elif sweep:
            self.check_all()
        return entry

    def remove_project_root(self, root):
        entry = self._registered(root)
        if not entry:
            return
        if self.busy or self._queued_action:
            self.set_status("Wait for the current operation to finish", AMBER)
            return
        if QMessageBox.question(self, "Remove project",
                                f"Remove '{entry['name']}' from the list?\n\n{entry['root']}\n\n"
                                "Its folder, its .ghsync settings and its GitHub repo are not touched; "
                                "you can add it again at any time.") != QMessageBox.StandardButton.Yes:
            return
        try:
            gp.remove_project(entry["id"])
        except gp.RegistryError as e:
            self.log_write(f"\n[projects] {e}\n", "err")
            return
        self.log_write(f"\n[projects] Removed '{entry['name']}' from the list (files untouched).\n", "mark")
        was_current = same_root(entry["root"], self.root)
        self.reload_projects()
        if was_current:
            self.load_folder(self.projects[0]["root"] if self.projects else None)

    def select_project_root(self, root):
        if not root or same_root(root, self.root):
            self._render_projects()
            return
        if self.busy or self._queued_action:
            # A sync/push/pull belongs to the open project: never switch underneath it.
            self.set_status("Wait for the current operation to finish before switching", AMBER)
            self._render_projects()
            return
        if not os.path.isdir(root):
            entry = self._registered(root)
            name = entry["name"] if entry else os.path.basename(root)
            if self._ask(f"'{name}' isn't at {root} any more.\n\nIf you moved the folder, locate it "
                         "now so ghsync can follow it. (Nothing is moved.)") == QMessageBox.StandardButton.Yes:
                self.relocate_project_root(root)
            self._render_projects()
            return
        self.load_folder(gp.canonical(root)[0])

    def check_all(self):
        """Sweep the other projects' status in the background (the open one is live already)."""
        if self._status_busy:
            self._status_again = True
            return
        if not self.root:
            return                       # nothing open yet: the startup sweep comes later
        items = [(e["id"], e["root"]) for e in self.projects if not same_root(e["root"], self.root)]
        if not items:
            return
        self._status_busy = True
        w = StatusWorker(items)
        self._workers.add(w)
        w.status.connect(self._status_result)
        w.finished.connect(lambda: (self._workers.discard(w), self._status_done()))
        w.start()

    def _status_result(self, pid, st):
        entry = next((e for e in self.projects if e["id"] == pid), None)
        if entry is None:
            return                       # removed while it was being checked
        if st.get("root") and not same_root(st["root"], entry["root"]):
            return                       # GHS-022: computed for a location it no longer has
        if self._is_current(entry["root"]):
            return                       # the open project's live view is authoritative
        self.statuses[pid] = st
        self._render_projects()

    def _status_done(self):
        self._status_busy = False
        if self._status_again:
            self._status_again = False
            self.check_all()

    def _set_current_status_from_plan(self, plan):
        entry = self._registered(plan.get("root"))
        if not entry:
            return
        n_conf = len(plan["conflict"])
        n = len(plan["push"]) + len(plan["pull"])
        if n_conf:
            text, color = f"{n_conf} CONFLICT{'S' if n_conf != 1 else ''}", RED
        elif n:
            text, color = f"{n} PENDING", AMBER
        else:
            text, color = "IN SYNC", GREEN
        self.statuses[entry["id"]] = {"state": "live", "plan_text": text, "plan_color": color,
                                      "repo": f"{plan['cfg']['owner']}/{plan['cfg']['repo']} · "
                                              f"{plan['cfg']['branch']}"}
        self._render_projects()

    def _show_no_project(self):
        self.cfg, self.plan = None, None
        self.folder_edit.setText("")
        self.table.setRowCount(0)
        self.show_protect(None)
        self.repo_lbl.setText("")
        self.set_pill("", MUTED)
        self.token_card.setVisible(not self.has_token())
        self.setup_row.setVisible(False)
        self._update_ignore_button()
        self.c_title.setText("NO PROJECT OPEN")
        self.c_sub.setText("Use ADD (left) to add a project folder to the list.")
        self.stack.setCurrentIndex(0)
        self.update_tray()
        self._render_projects()
        self.set_status("No project", MUTED)

    def _is_current(self, root):
        return same_root(root, self.root)

    def load_folder(self, root):
        self.root = root
        if root is None:
            self._show_no_project()
            return
        self.settings.setValue("folder", root)
        self.folder_edit.setText(root)
        self._update_ignore_button()
        self.plan = None
        self.last_local, self.local_dirty, self.last_sig, self.tick_n = None, False, None, 0
        self.table.setRowCount(0)
        cfg = ghsync.read_json(self.cfg_path(), None)
        self.cfg = cfg
        self.show_protect(cfg)
        self.update_tray()
        self._render_projects()
        clash = gp.clash_message(root) if cfg else None
        if clash:
            self.log_write(f"\n[projects] Syncing is blocked for this folder: {clash}\n", "err")
        if cfg and self.has_token():
            self.repo_lbl.setText(f"{cfg['owner']}/{cfg['repo']}  ·  {cfg['branch']}")
            self.stack.setCurrentIndex(1)
            self.refresh()
            return
        self.set_pill("", MUTED)
        self.repo_lbl.setText("")
        self.token_card.setVisible(not self.has_token())
        self.setup_row.setVisible(not cfg)
        if cfg:
            self.c_title.setText("TOKEN REQUIRED")
            self.c_sub.setText(f"This folder is linked to {cfg['owner']}/{cfg['repo']}. "
                               "Add your GitHub token to continue.")
        else:
            self.c_title.setText("FOLDER NOT LINKED")
            self.c_sub.setText("Connect this folder to a GitHub repository to start syncing.")
        self.stack.setCurrentIndex(0)
        self.set_status("Not linked", MUTED)

    def refresh(self):
        if self.busy or self.stack.currentIndex() != 1:
            return
        self.last_refresh = time.time()
        root = self.root
        self.run_job(lambda: compute_plan(root), "Scanning", on_ok=self.apply_plan)

    def apply_plan(self, plan, notify=False):
        if not self._is_current(plan.get("root")):
            return                       # a scan of a project that is no longer open
        keep = {p for _, p in self.selected_rows()}      # keep the user's selection across refreshes
        self.plan = plan
        self._update_ignore_button()
        self.last_local = dict(plan["local"])
        cfg = plan["cfg"]
        self.show_protect(cfg)
        self.repo_lbl.setText(f"{cfg['owner']}/{cfg['repo']}  ·  {cfg['branch']}  ·  "
                              f"head {plan['remote']['commit'][:7]}")
        push, pull, conf = plan["push"], plan["pull"], plan["conflict"]
        self.st_push.set(len(push))
        self.st_pull.set(len(pull))
        self.st_conf.set(len(conf))
        self.st_same.set(plan["same"])

        def tag(new, old):
            return "ADD" if old is None else ("DEL" if new is None else "MOD")

        secret_by_path = {}
        for f in plan.get("secrets", []):
            secret_by_path.setdefault(f["path"], []).append(f)
        rows = [("conflict", "CONFLICT", "BOTH", p) for p in sorted(conf)]
        mirror = plan.get("mirror", set())
        rows += [("mirror" if p in mirror else "push", "MIRROR" if p in mirror else "PUSH",
                  tag(v, plan["remote"]["files"].get(p)), p) for p, v in sorted(push.items())]
        rows += [("pull", "PULL", tag(v, plan["local"].get(p)), p) for p, v in sorted(pull.items())]
        colors = {"conflict": RED, "push": AMBER, "pull": BLUE, "mirror": AMBER}
        glyph = {"conflict": "◆", "push": "▲", "pull": "▼", "mirror": "⟲"}
        chg_color = {"ADD": GREEN, "DEL": RED, "MOD": MUTED, "BOTH": RED}

        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(len(rows))
        for r, (kind, label, chg, path) in enumerate(rows):
            a = QTableWidgetItem(f"{glyph[kind]}  {label}")
            a.setData(Qt.ItemDataRole.UserRole, kind)
            a.setForeground(QColor(colors[kind]))
            f = QFont(a.font())
            f.setBold(True)
            a.setFont(f)
            b = QTableWidgetItem(chg)
            b.setForeground(QColor(chg_color[chg]))
            c = QTableWidgetItem(path)
            c.setData(Qt.ItemDataRole.UserRole, path)
            if secret_by_path.get(path) and kind in ("push", "mirror", "conflict"):
                c.setForeground(QColor(RED))
                c.setText("⚠ " + path)
            if kind == "mirror":
                tip = {"ADD": "Deleted on GitHub - your copy will be restored there",
                       "DEL": "Exists only on GitHub - it will be removed there",
                       "MOD": "Changed on GitHub - your version will replace it"}[chg]
                for it in (a, b, c):
                    it.setToolTip(tip + ". Select it and press KEEP GITHUB to take GitHub's version instead.")
            for it in (a, b, c):
                self.table.setItem(r, (a, b, c).index(it), it)
        for r in range(self.table.rowCount()):
            pit = self.table.item(r, 2)
            if (pit.data(Qt.ItemDataRole.UserRole) or pit.text()) in keep:
                self.table.setRangeSelected(QTableWidgetSelectionRange(r, 0, r, 2), True)
        self.table.setUpdatesEnabled(True)

        if conf:
            self.set_pill("CONFLICTS", RED)
        elif push or pull:
            self.set_pill("CHANGES PENDING", AMBER)
        else:
            self.set_pill("IN SYNC", GREEN)
        if rows:
            self.tstack.setCurrentIndex(0)
        else:
            self.empty.setText("ALL CLEAR  -  FOLDER AND REPO MATCH")
            self.tstack.setCurrentIndex(1)
        for r in range(self.table.rowCount()):
            pit = self.table.item(r, 2)
            fl = secret_by_path.get(pit.data(Qt.ItemDataRole.UserRole) or "")
            if fl:
                pit.setToolTip("Possible secret - pushing would publish it on GitHub:\n"
                               + ghsync.format_secret_findings(fl))
        sec = plan.get("secrets", [])
        sig_s = tuple(sorted((f["path"], f["sha"], f["kind"]) for f in sec))
        if sec and sig_s != getattr(self, "last_secrets", None):
            self.log_write(f"\n[secrets] {len(sec)} possible secret(s) in files that differ from GitHub:\n"
                           + ghsync.format_secret_findings(sec) + "\n", "err")
        self.last_secrets = sig_s if sec else None
        held = plan["held"]
        if held:
            if plan.get("clean"):
                self.set_status(f"{len(plan['clean'])} ignored file(s) still on GitHub - CLEAN UP", AMBER)
            else:
                self.set_status(f"{len(held)} file(s) held back, not synced - see log", AMBER)
            sig = tuple(sorted(held.items()))
            if sig != self.last_held:
                self.last_held = sig
                self.log_write(f"\n[held] {len(held)} file(s) are not synced and will never be deleted:\n", "mark")
                for p, why in sorted(held.items())[:200]:
                    self.log_write(f"  {p}  -  {why}\n")
        else:
            self.last_held = None
        self.update_buttons()
        self.update_tray()
        self.after_plan(notify)
        self._set_current_status_from_plan(plan)

    # ---- actions
    def confirm_deletes(self, push, pull):
        dl = sorted(p for p, v in pull.items() if v is None)
        dr = sorted(p for p, v in push.items() if v is None)
        if not (dl or dr):
            return True
        names = [f"  local:  {p}" for p in dl[:8]] + [f"  GitHub: {p}" for p in dr[:8]]
        more = len(dl) + len(dr) - len(names)
        text = (f"This will delete {len(dl)} file(s) from this folder and {len(dr)} file(s) from GitHub:"
                f"\n\n" + "\n".join(names) + (f"\n  ... and {more} more" if more > 0 else "")
                + "\n\nIf anything changes before it runs, nothing is done and the list is refreshed."
                "\n\nContinue?")
        return QMessageBox.question(self, "Confirm deletions", text) == QMessageBox.StandardButton.Yes

    def confirm_overwrite(self, pull):
        """One-time Protect local override. Lists exactly what changes in the folder."""
        local = self.plan["local"]
        repl = sorted(p for p, v in pull.items() if v is not None and local.get(p) is not None)
        dels = sorted(p for p, v in pull.items() if v is None)
        new = sorted(p for p, v in pull.items() if v is not None and local.get(p) is None)
        names = ([f"  replace: {p}" for p in repl[:6]] + [f"  delete:  {p}" for p in dels[:6]]
                 + [f"  add:     {p}" for p in new[:6]])
        more = len(repl) + len(dels) + len(new) - len(names)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Protect local is on")
        box.setText(f"Allow GitHub to change this folder, just this once?\n\n"
                    f"{len(repl)} file(s) replaced, {len(dels)} deleted, {len(new)} added:\n\n"
                    + "\n".join(names) + (f"\n  ... and {more} more" if more > 0 else "")
                    + "\n\nEvery replaced or deleted file is copied to .ghsync/backup/ first. "
                    "Protect local stays on afterwards.")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def _blocked(self):
        """Refuse a mutating action on a stale plan or a project with a destination clash."""
        if not self.plan or not self._is_current(self.plan.get("root")):
            return True
        msg = gp.clash_message(self.root)
        if msg:
            self.log_write(f"\nSync blocked: {msg}\n", "err")
            self.set_status("Blocked - see log", RED)
            if self.stack.currentIndex() == 1:
                self.tabs.setCurrentIndex(0)
            return True
        return False

    def confirm_secrets(self, push):
        """None = cancelled; otherwise the exact (path, content) pairs the user approved."""
        found = [f for f in self.plan.get("secrets", []) if push.get(f["path"]) == f["sha"]]
        if not found:
            return set()
        unchecked = [f for f in found if f.get("unchecked")]
        if unchecked:                  # nothing was inspected: not something to approve
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("Couldn't check for secrets")
            box.setText(f"{len(unchecked)} file(s) could not be checked for secrets:\n\n"
                        + ghsync.format_secret_findings(unchecked)
                        + "\n\nNothing was pushed. Close the file if it's open, then refresh "
                          "and try again.")
            box.setStandardButtons(QMessageBox.StandardButton.Ok)
            box.exec()                 # information only: there is no "push anyway" here
            return None
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Possible secrets")
        box.setText(f"{len(found)} possible secret(s) would be published on GitHub:\n\n"
                    + ghsync.format_secret_findings(found)
                    + "\n\nOnce public, a secret stays in GitHub's history even if you delete it "
                      "later. Cancel and remove them (or add the files to .gitignore), or push "
                      "these exact files anyway?")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        box.button(QMessageBox.StandardButton.Yes).setText("Push anyway")
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if box.exec() != QMessageBox.StandardButton.Yes:
            return None
        return {(f["path"], f["sha"]) for f in found}

    def do_sync(self, mode):
        if self.busy or not self.plan or self._blocked():
            return
        allow = mode == "pull" and self.plan.get("protect", False)
        push, pull, digest = bound_actions(self.plan, mode, allow=allow)
        self._confirming = True          # closing a dialog must not start a focus refresh
        try:
            approved = self.confirm_secrets(push)
            if approved is None:
                return
            if allow:
                if not pull or not self.confirm_overwrite(pull):
                    return
            elif not self.confirm_deletes(push, pull):
                return
        finally:
            self._confirming = False
        root, message = self.root, self.msg.text().strip() or None
        ns = argparse.Namespace(dir=root, message=message, dry_run=False, yes=True,
                                prefer=None, resolve=None, only=None, expect=digest,
                                allow_local_overwrite=allow, allow_secrets=approved)
        self.run_job(lambda: ghsync.run_sync(ns, mode), mode.title() + "ing" if mode != "sync" else "Syncing",
                     on_ok=lambda _: self.msg.clear(), then_refresh=True)

    def do_clean(self):
        if self.busy or not self.plan or self._blocked():
            return
        targets = list(self.plan.get("clean", []))
        if not targets:
            return
        shown = "\n".join(f"  {p}" for p in targets[:12])
        more = f"\n  ... and {len(targets) - 12} more" if len(targets) > 12 else ""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Clean up GitHub")
        box.setText(f"Remove {len(targets)} ignored file(s) from GitHub?\n\n{shown}{more}\n\n"
                    "Your ignore rules exclude these, so syncing never touches them. The copies in "
                    "this folder are kept, and GitHub's history keeps the old versions.")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        self._confirming = True
        try:
            if box.exec() != QMessageBox.StandardButton.Yes:
                return
        finally:
            self._confirming = False
        ns = argparse.Namespace(dir=self.root, dry_run=False, yes=True,
                                message=self.msg.text().strip() or None,
                                expect=ghsync.clean_digest(self.plan["cfg"],
                                                           self.plan["remote"]["files"], targets))
        self.run_job(lambda: ghsync.run_clean(ns), "Cleaning up GitHub",
                     on_ok=lambda _: self.msg.clear(), then_refresh=True)

    def resolve(self, side):
        kinds = ("conflict", "mirror") if side == "remote" else ("conflict",)
        sel = [p for d, p in self.selected_rows() if d in kinds]
        if self.busy or not sel or not self.plan or self._blocked():
            return
        resolve_map, only = {p: side for p in sel}, set(sel)
        allow = side == "remote" and self.plan.get("protect", False)
        push, pull, digest = bound_actions(self.plan, "sync", only=only, resolve=resolve_map, allow=allow)
        self._confirming = True
        try:
            approved = self.confirm_secrets(push)
            if approved is None:
                return
            if allow:
                if not self.confirm_overwrite(pull):
                    return
            else:
                loser = "GitHub" if side == "local" else "your local copy"
                if QMessageBox.question(self, "Resolve conflicts",
                                        f"Keep the {'local' if side == 'local' else 'GitHub'} version of {len(sel)} file(s)?\n\n"
                                        f"The {loser} will be overwritten.") != QMessageBox.StandardButton.Yes:
                    return
        finally:
            self._confirming = False
        root, message = self.root, self.msg.text().strip() or None
        ns = argparse.Namespace(dir=root, message=message, dry_run=False, yes=True, prefer=None,
                                resolve=resolve_map, only=only, expect=digest,
                                allow_local_overwrite=allow, allow_secrets=approved)
        self.run_job(lambda: ghsync.run_sync(ns, "sync"), "Resolving", then_refresh=True)

    def diff_selected(self):
        sel = self.selected_rows()
        if self.busy or not sel:
            return
        root, path = self.root, sel[0][1]

        def job():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ghsync.cmd_diff(argparse.Namespace(dir=root, paths=[path]))
            return buf.getvalue()

        self.run_job(job, "Diffing " + path, on_ok=self.show_diff)

    def show_diff(self, text):
        self.diff.clear()
        cur = self.diff.textCursor()
        for line in text.splitlines() or ["No differences."]:
            fmt = QTextCharFormat()
            if line.startswith("==="):
                fmt.setForeground(QColor(AMBER))
                fmt.setFontWeight(700)
            elif line.startswith("@@"):
                fmt.setForeground(QColor(BLUE))
            elif line.startswith("+") and not line.startswith("+++"):
                fmt.setForeground(QColor(GREEN))
                fmt.setBackground(QColor("#14261d"))
            elif line.startswith("-") and not line.startswith("---"):
                fmt.setForeground(QColor(RED))
                fmt.setBackground(QColor("#2a1819"))
            elif line.startswith(("+++", "---")):
                fmt.setForeground(QColor(MUTED))
            else:
                fmt.setForeground(QColor(TEXT))
            cur.insertText(line + "\n", fmt)
        self.diff.moveCursor(QTextCursor.MoveOperation.Start)
        self.tabs.setCurrentIndex(1)

    def do_login(self):
        tok = self.token_edit.text().strip()
        if self.busy or not tok:
            return

        def job():
            had = os.environ.get("GITHUB_TOKEN")
            os.environ["GITHUB_TOKEN"] = tok
            try:
                me = ghsync.api("GET", "/user")
            finally:
                if had is None:
                    os.environ.pop("GITHUB_TOKEN", None)
                else:
                    os.environ["GITHUB_TOKEN"] = had
            ghsync._save_token(tok)
            print(f"Logged in as {me['login']}.")

        def ok(_):
            self.token_edit.clear()
            self.load_folder(self.root)

        self.run_job(job, "Checking token", on_ok=ok)

    def do_create(self):
        name = self.new_name.text().strip()
        if self.busy or not name or not self.root:
            return
        if not self.has_token():
            self.set_status("Save your token first", RED)
            return
        ns = argparse.Namespace(dir=self.root, name=name, public=self.public_chk.isChecked(),
                                org=None, description=None, message=None)
        root = self.root
        self.run_job(lambda: ghsync.cmd_init(ns), "Creating repo and uploading",
                     on_ok=lambda _: self._linked(root))

    def _linked(self, root):
        if not self._registered(root):
            self.add_project_path(root)
        if self._is_current(root):
            self.load_folder(root)

    def do_link(self):
        repo = self.link_name.text().strip()
        if not self.root:
            return
        if self.busy or "/" not in repo:
            self.set_status("Use owner/repo", RED)
            return
        if not self.has_token():
            self.set_status("Save your token first", RED)
            return
        root = self.root
        owner, name = repo.split("/", 1)

        def job():
            info = ghsync.api("GET", ghsync.repo_api({"owner": owner, "repo": name}))
            branch = info["default_branch"]
            gp.check_destination(root, owner, name, branch)    # refuse before writing config
            ghsync.cmd_link(argparse.Namespace(dir=root, repo=repo, branch=branch))
        self.run_job(job, "Linking", on_ok=lambda _: self._linked(root))

    # ---- tray + background watcher
    def _build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(make_icon("unknown"), self)
        self.tray_menu = QMenu()
        self.act_open = self.tray_menu.addAction("Open GHSYNC")
        self.act_sync = self.tray_menu.addAction("Sync now")
        self.act_watch = self.tray_menu.addAction("Pause watching")
        self.tray_menu.addSeparator()
        self.act_quit = self.tray_menu.addAction("Quit")
        self.act_open.triggered.connect(self.show_window)
        self.act_sync.triggered.connect(self.tray_sync)
        self.act_watch.triggered.connect(lambda: self.watch_chk.setChecked(not self.watch_on))
        self.act_quit.triggered.connect(self.quit_app)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.messageClicked.connect(self.show_window)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.isVisible() and self.isActiveWindow():
                self.hide()
            else:
                self.show_window()

    def show_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tray_sync(self):
        if self.busy or not self.plan:
            return
        if any(v is None for v in list(self.plan["push"].values()) + list(self.plan["pull"].values())):
            self.show_window()          # deletions need a confirmation dialog the user can see
        self.do_sync("sync")

    def quit_app(self):
        if self.busy:
            self.show_window()
            QMessageBox.information(self, "Busy", "An operation is still running. Wait for it to finish.")
            return
        self._quitting = True
        if self.tray:
            self.tray.hide()
        for loader in list(_LIVE_LOADERS):      # at most one short lookup; only on exit
            loader.wait(10000)
        QApplication.quit()

    def show_protect(self, cfg):
        self.protect_chk.blockSignals(True)
        self.protect_chk.setEnabled(bool(cfg))
        self.protect_chk.setChecked(ghsync.protect_enabled(cfg) if cfg else True)
        self.protect_chk.blockSignals(False)

    def set_protect(self, on):
        if not self.cfg or self.busy:
            self.show_protect(self.cfg)
            return
        if not on:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Warning)
            box.setWindowTitle("Turn off Protect local?")
            box.setText("With Protect local off, SYNC becomes two-way: changes made on GitHub "
                        "(web edits, other machines, bots) are pulled into this folder and can "
                        "replace or delete your files. Replaced files are still backed up to "
                        ".ghsync/backup/.\n\nTurn it off for this folder?")
            box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            box.setDefaultButton(QMessageBox.StandardButton.No)
            if box.exec() != QMessageBox.StandardButton.Yes:
                self.show_protect(self.cfg)
                return
        try:
            self.cfg = ghsync.set_protect(self.root, on)
        except Exception as e:          # noqa: BLE001 - e.g. another ghsync holds the folder
            self.log_write(f"{type(e).__name__}: {e}\n", "err")
            self.show_protect(self.cfg)
            return
        self.log_write(f"\n[protect] Protect local is now {'ON' if on else 'OFF'} for this folder.\n", "mark")
        self.refresh()

    def set_watch(self, on):
        self.watch_on = bool(on)
        self.settings.setValue("watch", self.watch_on)
        self.tick_n = 0
        self.update_tray()
        if self.watch_on:
            QTimer.singleShot(0, self.watch_tick)

    def update_tray(self):
        p = self.plan
        n = (len(p["push"]) + len(p["pull"]) + len(p["conflict"])) if p else 0
        if self.watch_error:
            state = "error"
        elif not self.watch_on:
            state = "paused"
        elif not p:
            state = "unknown"
        elif p["conflict"]:
            state = "conflict"
        elif p["push"] or p["pull"]:
            state = "pending"
        else:
            state = "ok"
        self.tray_state = state
        self.setWindowTitle("GHSYNC" + (f"  ·  {n} waiting" if n else ""))
        if not self.tray:
            return
        self.tray.setIcon(make_icon(state))
        head = "GHSYNC" + (f" · {self.cfg['owner']}/{self.cfg['repo']}" if self.cfg else "")
        if state == "error":
            detail = "Can't reach GitHub - retrying"
        elif state == "paused":
            detail = "Watching paused"
        elif not p:
            detail = "Not linked yet"
        elif not n:
            detail = "In sync"
        else:
            detail = f"▲ {len(p['push'])} push   ▼ {len(p['pull'])} pull   ◆ {len(p['conflict'])} conflict"
        self.tray.setToolTip(head + "\n" + detail)
        self.act_sync.setEnabled(bool(p and (p["push"] or p["pull"])))
        self.act_watch.setText("Pause watching" if self.watch_on else "Resume watching")

    def notify(self, title, body):
        self.log_write(f"\n[notify] {title}  -  {body.replace(chr(10), '  ')}\n", "mark")
        if self.tray:
            self.tray.showMessage(title, body, QSystemTrayIcon.MessageIcon.Information, 10000)

    def after_plan(self, notify):
        """Tell the user when something new is waiting (once per distinct set of changes)."""
        p = self.plan
        sig = hash(tuple(sorted([("u", k, v) for k, v in p["push"].items()] +
                                [("d", k, v) for k, v in p["pull"].items()] +
                                [("c", k, str(v)) for k, v in p["conflict"].items()],
                                key=lambda t: (t[0], t[1]))))
        total = len(p["push"]) + len(p["pull"]) + len(p["conflict"])
        if not total:
            self.last_sig = None
            return
        if sig == self.last_sig:
            return
        self.last_sig = sig
        if not notify or (self.isVisible() and self.isActiveWindow()):
            return              # user-initiated refresh, or they are looking at the window already
        parts = []
        if p["push"]:
            parts.append(f"{len(p['push'])} to push")
        if p["pull"]:
            parts.append(f"{len(p['pull'])} to pull")
        if p["conflict"]:
            parts.append(f"{len(p['conflict'])} conflict(s)")
        names = sorted(list(p["push"]) + list(p["pull"]) + list(p["conflict"]))
        shown = ", ".join(names[:3]) + (" …" if len(names) > 3 else "")
        self.notify("GHSYNC · changes waiting", " · ".join(parts) + "\n" + shown)

    def _start_watch_job(self, fn, on_done):
        self.watch_busy = True
        w = WatchWorker(fn)
        self._workers.add(w)
        w.done.connect(on_done)
        root = self.root
        w.failed.connect(lambda msg: self._watch_failed(msg, root))
        w.finished.connect(lambda: self._workers.discard(w))
        w.start()

    def watch_tick(self):
        if (not self.watch_on or self.busy or self.watch_busy or not self.cfg
                or self.stack.currentIndex() != 1):
            return
        check_remote = self.tick_n % self.REMOTE_EVERY == 0
        self.tick_n += 1
        root, cfg = self.root, self.cfg

        def job():
            local, _ = ghsync.scan_local(root)
            head = None
            if check_remote:
                head = ghsync.remote_head(cfg)
            return root, local, head

        self._start_watch_job(job, self._tick_done)

    def _tick_done(self, res):
        self.watch_busy = False
        root, local, head = res
        if not self._is_current(root):
            return                       # the user switched project while this poll ran
        recovered = False
        if head is not None and self.watch_error:
            self.watch_error, recovered = None, True
            self.update_tray()
        trigger = recovered or self.plan is None
        if self.last_local is not None:
            if local != self.last_local:
                self.last_local, self.local_dirty = local, True     # still changing: wait for quiet
            elif self.local_dirty:
                self.local_dirty, trigger = False, True             # quiet for one poll: re-compare
        if head is not None and self.plan and head != self.plan["remote"]["commit"]:
            trigger = True
        if trigger:
            self.watch_refresh()

    def watch_refresh(self):
        if self.busy or self.watch_busy or not self.cfg:
            return
        root = self.root
        self._start_watch_job(lambda: compute_plan(root), self._watch_plan)

    def _watch_plan(self, plan):
        self.watch_busy = False
        if not self._is_current(plan.get("root")):
            return
        self.last_refresh = time.time()
        self.apply_plan(plan, notify=True)

    def _watch_failed(self, msg, root=None):
        self.watch_busy = False
        if root and not self._is_current(root):
            return
        if msg != self.watch_error:
            self.watch_error = msg
            self.log_write(f"\n[watch] {msg}\n", "err")
            self.update_tray()

    # ---- window events
    def changeEvent(self, e):
        if (e.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and not self.busy
                and not self._confirming and not self._queued_action
                and self.stack.currentIndex() == 1 and time.time() - self.last_refresh > 15):
            self.refresh()
        super().changeEvent(e)

    def saved_sidebar_width(self):
        try:
            width = int(self.settings.value("sidebar_width", SIDEBAR_DEFAULT))
        except (TypeError, ValueError):
            width = SIDEBAR_DEFAULT
        return max(SIDEBAR_MIN, min(SIDEBAR_MAX, width))

    def _apply_sidebar_width(self):
        # Splitter sizes set before layout are scaled to fit, so the saved width is applied
        # against the splitter's real width once it has one (first show).
        width = self.saved_sidebar_width()
        total = self.side_split.width()
        if total > width:
            self.side_split.setSizes([width, total - width - self.side_split.handleWidth()])
        else:
            self.side_split.setSizes([width, 1200])

    def showEvent(self, e):
        super().showEvent(e)
        if not self._sidebar_applied:
            self._sidebar_applied = True
            QTimer.singleShot(0, self._apply_sidebar_width)
        if sys.platform == "win32":          # dark title bar on Windows 10/11
            try:
                import ctypes
                hwnd = int(self.winId())
                val = ctypes.c_int(1)
                for attr in (20, 19):
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), 4)
            except Exception:
                pass

    def closeEvent(self, e):
        if self.tray and self.watch_on and not self._quitting:
            e.ignore()                      # keep watching: just hide to the tray
            self.hide()
            if not self._told_tray:
                self._told_tray = True
                self.tray.showMessage("GHSYNC is still watching",
                                      "Right-click the tray icon to open, pause or quit.",
                                      QSystemTrayIcon.MessageIcon.Information, 5000)
        elif self.busy:
            QMessageBox.information(self, "Busy", "An operation is still running. Wait for it to finish.")
            e.ignore()
        else:
            e.accept()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    app.setWindowIcon(make_icon("pending"))
    win = Main(args[0] if args else None)
    app.setQuitOnLastWindowClosed(win.tray is None)      # stay alive in the tray when it exists
    if "--tray" in sys.argv and win.tray:
        pass                                              # start hidden; the icon is the way in
    else:
        win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
