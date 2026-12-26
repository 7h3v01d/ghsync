# ghsync 0.7.1: release record

**Status:** FROZEN. Stable baseline for a single user on Windows.
**Date:** 2026-12-26
**Author:** Leon Priest (GitHub: 7h3v01d), Apache-2.0
**Supersedes:** 0.6.2

## What's new since 0.6.2

- **Change location… (0.7.0).** For a project folder you moved yourself: right-click the project, pick the folder's new place, confirm.
  - ghsync moves, copies and deletes nothing. Only its list entry changes: the location, and the name, which follows the new folder name. The id is kept.
  - `.ghsync/` (link, sync history, backups) travels inside the folder, so the next sync carries on with nothing to re-upload.
  - A row whose folder has gone shows **FOLDER MISSING**, and clicking it offers to locate it.
- **Identity is checked (0.7.1, GHS-021).** The project list records the repo and branch each project syncs to. It does so on ADD, on relocation, and whenever the list reloads, so a re-link is followed.
  - The folder you pick must match that record, even when the old folder is gone. A copy must also match the old folder's live link. A different repo is refused, pointing you to ADD and REMOVE.
  - The confirmation says **Verified** (default Yes), or **CAN'T VERIFY** (default No) when there's nothing to compare: not linked, or listed before 0.7.1 with the folder gone before it was ever recorded.
  - The confirmed destination is bound: if the folder changes before you confirm, nothing happens.
- **Stale dashboard status discarded (0.7.1, GHS-022).** A background status is stamped with the folder it scanned. A result for a project's old location, or for a removed project, is ignored.
- Project list format: the optional `dest` field is new. Lists from 0.7.0 and earlier load unchanged, and a malformed record fails closed.

## Artefact

| File | SHA-256 |
|---|---|
| `ghsync-0.7.1.zip` | `ee43f0d029e984276c5f8366b7afe319e0ebbda4149d30a89f20d8404314fa88` |
| `ghsync.py` (engine) | `e2c95d543d7591037e6e5bda25c9bd8613c85d539156a51764b38ac1388ce4b7` |
| `ghsync_gui.py` | `3680c61b860f313bdee2a0595e5d18b970481b82e5ad802d29d5c2b085676e7b` |
| `ghsync_projects.py` | `88e20bf32b2166ab078ee7183197864110e2c47445860566c774a72860bba755` |

Check on Windows: `certutil -hashfile ghsync-0.7.1.zip SHA256`

`manual_gui_check.py` (native GUI checks) ships separately, outside the zip.

## Verification evidence

| Check | Environment | Result |
|---|---|---|
| Regression suite (`run_tests.bat`) | Windows 10, Python 3.11, PyQt6 | **`Ran 278 tests ... OK (skipped=9)`**. The 9 skips are POSIX-only. Includes the window tests for relocation and for discarding stale status. |
| Live GitHub smoke test | Windows 10 → disposable repo `7h3v01d/throwaway` | **20/20 passed**, with no replication-lag warning |
| Native GUI checks (`manual_gui_check.py`) | Windows 10, native `windows` Qt platform | **4/4 PASS**: GHS-019 with a real NTFS-denied folder (warning, default Cancel, nothing saved); GHS-020 editor closed in 17 ms during a stalled lookup |
| Regression suite | Linux (development, PyQt6) | 278 run, OK (skipped=7) |
| Regression suite | Linux (reviewer, no PyQt6) | 278 run, OK (skipped=68) |
| Revert checks | new tests run on the previous build | 0.7.0 tests on 0.6.2: 16 of 16 fail or error. 0.7.1 tests on 0.7.0: 12 of 13 fail or error; the one that passes is the backward-compatibility guard. |

## Review history (since the 0.6.2 freeze)

| Version | Disposition | Findings |
|---|---|---|
| 0.6.2 | frozen | ignore editor, templates, right-click menu; GHS-019 and GHS-020 closed |
| 0.7.0 | CONDITIONAL ACCEPT | Change location; **GHS-021** (medium): with the old folder gone, an unrelated folder could be accepted; **GHS-022** (low): a background status could outlive a relocation |
| **0.7.1** | **ACCEPT, frozen** | GHS-021 and GHS-022 closed; Windows suite, live smoke and native GUI checks pass; no open critical, high or medium findings |

The full history from 0.1 is in `RELEASE-ghsync-0.5.1.md`, `RELEASE-ghsync-0.6.2.md` and `REVIEW-RESPONSE.md`.

## Known, accepted limitations

- **A matching repo and branch is evidence of identity, not proof of identical files.** A copied folder can point to the same repo and branch while holding older code. Accepted, because Change location changes only the list entry; the next sync is still planned, listed, confirmed and protected as usual.
- **No record, no verification.** A project listed before 0.7.1 whose folder vanished before 0.7.1 ever saw it has no recorded repo. Relocating it is allowed but marked CAN'T VERIFY, with No as the default. The same applies to projects that aren't linked to GitHub.
- **Carried over from 0.6.2:**
  - the ignore preview is advisory, and Save anyway after an incomplete preview is allowed;
  - ignore syntax is a subset of `.gitignore` (no `!`, `**` acts as `*`, root ignore files only);
  - quitting may wait up to 8 s for a template lookup in flight.
- **Carried over from 0.5.1:**
  - the secrets check is heuristic; files that are binary or over 2 MB have their names checked but not their content;
  - CLEAN UP works from a snapshot;
  - destination and nesting checks run when an operation starts, not continuously;
  - GHS-010 (low): a stale temp file in a folder ignored later isn't cleaned up;
  - a hostile local process is outside the threat model;
  - backup directory entries aren't fsynced;
  - syncs are refused during a compare-API outage;
  - dashboard `IN SYNC` means no changes since the last sync.
- Keep independent backups of important projects.
