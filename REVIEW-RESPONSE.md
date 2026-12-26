# ghsync — responses to independent adversarial reviews

## 0.2.0: response to the first review

Each finding was first reproduced against the 0.1 code with a behavioural test, then fixed. The same suite runs against both builds (`GHSYNC_SRC=<folder of 0.1> python -m pytest tests`). Result: **0.2 passes 51/51 tests. 0.1 fails 39**, every one on the behaviour it targets, apart from the three noted under GHS-007. Tests that pass on both builds are guards for behaviour 0.1 already got right (e.g. replacing a symlinked file, recovering from an interrupted pull) so the fixes can't regress it.

| ID | Finding | Fix | Tests (failing on 0.1 / total) |
|---|---|---|---|
| GHS-001 | Remote paths bypass exclusions (`.ghsync/`, `.env`) | One `check_repo_path()` policy for every path from either side: rejects `..`, absolute paths, `.ghsync/` and `.git/` at any depth, Windows-illegal names and characters. Ignore rules are now applied to GitHub's files. Held paths can't be targeted by conflict resolution. GitHub symlinks and submodules are held, not materialised. | `TestGHS001RemotePathPolicy` (6 / 7) |
| GHS-002 | Writes can escape the project via links | `_check_parents()` walks every parent with `lstat` and refuses symlinks and name-surrogate reparse points (junctions, mount points) but not OneDrive placeholders. Checked before temp creation and again right before `os.replace`. Temp files use `O_EXCL` + `O_NOFOLLOW`. Deletes and upload reads use the same checks. | `TestGHS002Containment` (2 / 3), `TestGHS002Units` (2 / 2) |
| GHS-003 | Ignored/oversized files treated as deletions | The scan reports exclusions with reasons. `compute_held()` takes out ignored, excluded, unsafe and not-confirmed-absent paths before classification, and their base is preserved. `_probe_absent()` handles link parents and case-only renames. | `TestGHS003ExcludedIsNotDeleted` (5 / 5) |
| GHS-004 | Local edits during pull overwritten | Each pulled file is downloaded to a temp file, then its current content is checked against the scanned sha (or absence) immediately before replace or delete. A mismatch skips that file and keeps its base, so it is reclassified next run. Per-file failures no longer abort the whole pull. | `TestGHS004PullPreconditions` (5 / 5) |
| GHS-005 | No interprocess lock | `ProjectLock`: OS lock on `.ghsync/lock` (`flock` / `msvcrt.locking`), re-entrant per thread, released by the OS on process death. Owner PID/host is recorded for the busy message. Covers sync/push/pull/link/init; the cache write is opportunistic. | `TestGHS005Lock` (2 / 3) |
| GHS-006 | Non-atomic state; silent default on corruption | `write_json` uses temp + fsync + `os.replace` (with Windows sharing-violation retry). Damaged `state.json`/`config.json` stops the run with recovery instructions; a damaged cache just rehashes. Pull results are persisted before pushing. Leftover temp files are cleaned under the lock. | `TestGHS006AtomicState` (3 / 5) |
| GHS-007 | GUI confirms a stale plan | `plan_actions()` + `plan_digest()`: the GUI computes the exact push/pull set for the mode, shows the deletions by name, and passes the digest. The engine recomputes after taking the lock and refuses on mismatch; the GUI then refreshes. | `TestGHS007PlanBinding` (3 / 3, engine), `TestGuiPlanBinding` (3 / 4, real window offscreen) |
| GHS-008 | No test evidence shipped | `tests/` with a fake GitHub (in-process and over real HTTP), CLI subprocess tests, offscreen GUI tests, and `smoke_real_github.py` for a disposable real repo. | — |

The engine-level GHS-007 tests error on 0.1 because their helper calls the new API. The GUI tests reproduce GHS-007 behaviourally on 0.1: "a deletion the user never saw was executed."

## Additional defects found while verifying (not in the review)

- **Windows junctions were scanned and pushed.** Before Python 3.12, `os.walk` treats a junction as a folder, and 0.1 only filtered `islink()`. Files from wherever a junction pointed were uploaded. The scan now uses `lstat` + reparse tags. (`TestWindowsLinks`)
- **GitHub symlinks became text files.** A mode-120000 entry was pulled as a regular file containing the link target. These entries are now held.
- **Executable bit lost on pull.** The replacement file took default permissions; it now inherits the existing file's mode.
- **Hashing a FIFO/special file would hang the scan.** Only regular files are hashed now.
- **A file growing during hashing produced a wrong sha**, which then aborted the push. A size mismatch now marks the file as unreadable for that run.
- **Ambiguous ref update.** A retried PATCH that had already landed was reported as "remote changed". The engine now re-reads the ref before failing.
- **Config values went into URLs unvalidated.** Owner/repo/branch are now validated and URL-quoted.
- **Racy mtime cache.** Files modified within the last 2 s are no longer cached by size+mtime.

## Acceptance gates (milestone 0.2)

| # | Gate | Status |
|---|---|---|
| 1 | Reject unsafe remote paths and protected internal directories | Done, tested |
| 2 | Prevent symlink, junction and reparse-point escapes | Done. Symlinks tested on Linux; junction handling tested by simulating Windows `lstat` results. **Needs a real Windows check.** |
| 3 | Distinguish ignored, oversized and unreadable files from deleted files | Done, tested |
| 4 | Revalidate local files immediately before pull replacement or deletion | Done, tested |
| 5 | One mutating operation per project across processes | Done, tested with a real second process (POSIX `flock`). The Windows `msvcrt` path is the same code shape but **untested on Windows**. |
| 6 | Atomic state persistence with crash-recovery handling | Done, tested |
| 7 | Bind GUI deletion approval to the actual execution plan | Done, tested in the real GUI offscreen |
| 8 | Regression tests + real GitHub disposable-repository smoke test | Regression suite done. The smoke test script is written and validated against the HTTP fake (11/11), but **has not been run against real GitHub**: that needs your token. |

## Residual risks, stated plainly

- Between the final parent check and `os.replace` there is a tiny window. On Windows (no `O_NOFOLLOW`/`openat`), a local process actively racing ghsync could swap a folder for a junction in that window. A hostile repository alone cannot do this.
- Push is atomic (one commit, fast-forward only). Pull is per-file, not a directory transaction; an interrupted pull leaves some files updated, and the next run finishes the job.
- The token is still a plain-text file. Fine-grained tokens are now the documented default; Credential Manager is deferred to keep this milestone feature-free.

---

# 0.2.1: response to the follow-up review

## GHS-009: temp cleanup deleted user files (HIGH, confirmed)

**Reproduced first.** Against the shipped 0.2.0, the new regression test fails with `notes.ghsync-tmp was deleted`. The old test `test_leftover_temp_files_are_cleaned` asserted exactly the buggy behaviour, so it has been removed.

**Fix: ownership is proven by a journal, never by a name.**
- Each pull gets a random 16-hex run ID. Its temp files are named `.ghsync-<run id>-<n>.ghsync-tmp`.
- The run ID is written atomically to `.ghsync/journal.json` **before** any temp file is created, and removed once the pull finishes (every temp has by then been renamed into place or removed by the code that made it).
- Cleanup, under the project lock, deletes a file only if its name matches that exact pattern **and** its run ID is in the journal. Every other `*.ghsync-tmp` file is user data and is left alone. A damaged or missing journal reads as empty, so the failure mode is "leave it", never "delete it".
- Inside the reserved `.ghsync/` folder, only ghsync's own `.tmp-<12 hex>.ghsync-tmp` state-temp names are removed.
- The `.ghsync-tmp` suffix stays reserved: such files are not synced in either direction, and GitHub can't plant a tool-temp name.

| Test (`TestGHS009TempOwnership`) | 0.2.0 | 0.2.1 |
|---|---|---|
| user files named `*.ghsync-tmp` (including look-alikes of 0.2.0 and 0.2.1 temp names, and one inside `.ghsync/`) survive two full push+pull syncs | **fails** | passes |
| a real hard crash (`os._exit`) mid-pull leaves its temp; the next run removes only that temp, pulls the file, and keeps the user's `notes.ghsync-tmp` | **fails** | passes |
| a damaged journal never causes a deletion | **fails** | passes |
| GitHub can't plant a file with a tool-temp name | passes | passes |

Revert-proof: on 0.2.0, exactly these three tests fail and every other test passes. On 0.1, 40 fail.

## Windows verification (items 2 and 3 of the 0.2.1 plan)

These need your machine. New in 0.2.1: `TestRealWindowsJunctions` creates real junctions with `mklink /J` (no admin rights needed) and checks pull escape, push of junction contents, remote delete through a junction, and false deletion behind a junction. It also asserts that Python's `lstat` actually reports the junction as a link. The lock tests already use a real `msvcrt` holder process on Windows.

```
pip install PyQt6                 (so the 4 GUI tests run instead of skipping)
run_tests.bat
```
Expected on Windows 10/11 with Python 3.11: **52 passed, 6 skipped**. The 6 skips are POSIX-symlink and POSIX-permission tests; the real-junction tests cover the Windows equivalents. Any failure in `TestRealWindowsJunctions`, `TestGHS005Lock` or `TestGHS009TempOwnership` is a release blocker.

```
python tests\smoke_real_github.py you/throwaway --i-understand you/throwaway
```
Expected: `11/11 steps passed` (upload, download, remote delete, local delete, conflict + resolution, hostile paths, newly ignored file, concurrent run refused, restart with a fresh state).

## Gate status after 0.2.1

| Gate | Status |
|---|---|
| GHS-001, 003, 004 | Pass (reviewer confirmed) |
| GHS-002 containment | Linux pass; real-junction tests written, **awaiting Windows run** |
| GHS-005 lock | POSIX pass; `msvcrt` path **awaiting Windows run** |
| GHS-006 atomic state + recovery | Pass; GHS-009 fixed with journaled ownership |
| GHS-007 plan binding | Pass (engine and offscreen GUI); **awaiting Windows GUI run** |
| GHS-008 evidence | Suite supplied; **live GitHub smoke test awaiting run** |
| GHS-009 temp ownership | Fixed, revert-proven |

**Threat model (as the reviewer proposed):** ghsync defends against hostile or unexpected repository content and against your own concurrent use. It does not defend against a hostile local process actively racing filesystem changes (the residual check-then-rename window on Windows).

---

# 0.2.1: third review (CONDITIONAL ACCEPT)

## GHS-010: orphaned temp file in a newly ignored folder (LOW, confirmed, deferred)

Reproduced against 0.2.1 exactly as reported: the journaled run's temp file inside an ignored folder is not discovered, the run ID is dropped from the journal, and the file stays behind (`discovered: [] | temp still exists: True | journal: []`).

**When it happens:** a pull is hard-killed while writing into folder X, and X is added to the ignore rules before the next run. (While X is ignored, ghsync never pulls into it, so it can't create a new temp there.)

**Impact:** one orphaned `.ghsync-<run id>-<n>.ghsync-tmp` file per affected file. It is never synced and never deleted, and no user data is lost or corrupted. You can delete it by hand.

**Disposition:** as the reviewer recommends, tracked as a maintenance issue rather than extending the 0.2.1 milestone. No code change in this release.

**Planned fix (next maintenance release):** record each run's target folders in the journal alongside its run ID, and have cleanup check those folders directly with the same exact-name and journal-ownership rules, independent of ignore rules. Keep a run ID until all of its recorded folders have been checked. Regression test: the reviewer's reproduction above.

## Release procedure (unchanged)

On Windows, from the extracted folder: `pip install PyQt6`, then `run_tests.bat` → expect **52 passed, 6 skipped**. Then `python tests\smoke_real_github.py you/throwaway --i-understand you/throwaway` → expect **11/11**. If both pass, freeze 0.2.1.

---

# 0.2.1: Windows and live GitHub verification (release gates)

Run by Leon on Windows 10 (build 19045.6466), Python 3.11, PyQt6 installed, from `G:\Projects\_Github_Tools\ghsync`.

**Live GitHub smoke test** against a disposable repository: **11/11 passed**: upload, download, remote and local deletes, conflict report and resolution, remote `.ghsync/` and ignored files refused, newly ignored file kept on GitHub, concurrent run refused, re-baseline deletes nothing.

**Test suite:** 58 run, 6 skipped (the 4 POSIX-symlink tests and 2 POSIX-only tests, as documented), **57 passed, 1 failed**. All four real NTFS junction tests, both `msvcrt` interprocess-lock tests, all GHS-009 tests (including the hard-crash recovery) and all four GUI tests passed.

**The one failure was a test defect, not a ghsync defect.** `test_remote_windows_unsafe_names_are_rejected` checked `os.path.lexists(<project>\CON.txt)`. On Windows 10, `CON.txt` in any folder names the console device, so that check is True whether or not a file exists. That is exactly why ghsync's path policy rejects the name. The test now checks the real directory listing (and that the folder holds only `.ghsync` and `normal.txt`). `ghsync.py` and `ghsync_gui.py` are byte-identical to the build that was tested; only `tests/` changed. The same edit also closes the test files, subprocess pipes and HTTP server sockets behind the ResourceWarnings in the Windows run (the suite now runs clean with `-W error::ResourceWarning`). The Qt "cannot find font directory" line comes from the offscreen test platform and is harmless.

**Expected on re-run:** `Ran 58 tests ... OK (skipped=6)`.

| Gate | Status |
|---|---|
| GHS-002 containment (native junctions) | **Pass on Windows** |
| GHS-005 interprocess lock (`msvcrt`) | **Pass on Windows** |
| GHS-007 GUI plan binding | **Pass on Windows** |
| GHS-008 live GitHub smoke test | **11/11** |
| GHS-010 | Documented, deferred (accepted) |

Recommendation: freeze ghsync 0.2.1 after the corrected suite re-runs clean on the same machine.

---

# 0.2.2: ignore files (feature change after the 0.2.1 freeze)

**Requested change:** ghsync must respect `.gitignore` and `.packagerignore` without merging them into one file and without taking on Project Packager code.

- `.ghignore`, `.gitignore` and `.packagerignore` in the project root are each read on their own; a path matched by any of them is not synced in either direction. Before, `.gitignore` was only read when there was no `.ghignore`, and `.packagerignore` wasn't read at all. ghsync never writes to these files.
- Reading follows Project Packager's rules: strict UTF-8 (a BOM is fine), and a file that exists but can't be read fails closed. Nothing is synced and the error names the file. Before, `errors="ignore"` could silently damage a pattern so the file it named was uploaded.
- `!` force-include lines are skipped: ghsync never un-ignores. That is the safe direction, because since GHS-003 an ignored file is held and never deleted. `\!` and `\#` escapes are honoured. `status` prints which ignore files are in effect.
- Engine change only: `load_ignore()` and a new `ignore_files()`. The GUI is untouched.

Tests (`TestIgnoreFiles`, 9): 7 fail on 0.2.1 and pass on 0.2.2. The other 2 are guards that pass on both: a newly ignored file is not deleted from GitHub, and force-include lines don't un-ignore. Full suite here: 63 passed, 4 skipped (the Windows-only junction tests). Expected on Windows: **67 run, OK (skipped=6)**. Not yet run on Windows or against live GitHub.

**Behaviour change to note:** for a project with both `.ghignore` and `.gitignore`, files matched only by `.gitignore` become held on the next run. They stop syncing but are not deleted on either side.

---

# 0.3.0: Protect local (feature, after the 0.2.x freeze)

**Requirement:** the local folder is the single source of truth. It must never be overwritten by GitHub unless the user explicitly allows it, and SYNC should mirror the folder to GitHub, cleaning up abandoned files there. On by default.

**Design**
- `protect_local` in `.ghsync/config.json`. A missing key means **on**, so existing projects are protected without a migration. `init`, `link` and `save_cfg` write `true`. Non-boolean values are rejected as a damaged config.
- `plan_actions(..., protect=True)`: the pull set is always empty. In sync mode, every path GitHub changed (two-way pull or conflict) is pushed as the local version, or deleted on GitHub if it isn't local. Held paths are never in any set, so ignored, unsafe, symlink and submodule entries on GitHub are left alone (GHS-001/003 rules unchanged). Push mode sends only local changes.
- **Two independent guards:** `_run_sync_locked` refuses pull mode and any `remote` preference or resolution, and refuses if a pull set ever reaches execution. `do_pull` itself raises `ProtectedLocal` unless explicitly allowed.
- **Override:** `--allow-local-overwrite` / GUI PULL and KEEP GITHUB, per run only; never persisted. GUI dialogs list every file replaced, deleted or added, and default to *No*. Plan digests (GHS-007) cover mirror and override plans too.
- **Backups:** every existing local file a pull replaces or deletes (protected or not) is first copied to `.ghsync/backup/<YYYYmmdd-HHMMSS>-<rand>/`, opened with exclusive-create and fsynced, after checking it still has the content the plan saw. If the backup fails, that file is skipped. `.ghsync/` is reserved, so backups are never synced.

**Tests:** `tests/test_protect.py` (22) and `TestGuiProtectLocal` (5, real window offscreen). On 0.2.2, 23 fail. The 4 that pass there are guards for behaviour that must not change (held files on GitHub untouched, local deletions still pushed, PUSH not reverting GitHub edits, backups never synced). `no_local_writes()` patches `write_local` and `delete_local` to fail the test, and runs every protected scenario under it. Existing two-way tests run with `protect_local: false`. Full suite here: **90 passed, 4 skipped** (Windows-only junction tests). Expected on Windows: **94 run, OK (skipped=6)**.

**Smoke test:** now 14 steps. Steps 1-11 run two-way (protection off). The new steps 12-14 turn protection on and check against real GitHub: the folder is untouched, a GitHub edit is reverted and a GitHub-only file removed, and a pull without override is refused. Validated 14/14 against the HTTP fake; **not yet run against real GitHub**.

**Deliberate limits:** backups are not pruned automatically. Mirroring never deletes held files on GitHub; for example, a leftover `node_modules/` that is ignored locally stays on GitHub until you remove it there.

---

# 0.3.1: stale branch reads (found by the live smoke test)

**Observation (Windows 10, real GitHub, 0.3.0):** suite `Ran 94 tests ... OK (skipped=6)`; smoke 13/14. Failed: *protect: GitHub edit reverted and GitHub-only file removed*. The smoke script printed no detail, so the exact read that went stale on that run is unknown.

**Most likely cause:** replication lag. Just after a branch moves, GitHub can briefly answer a branch read with the previous commit. Step 13 moves the branch and immediately runs a sync and then a check; either reading the old commit fails the step even though ghsync behaved correctly. The in-memory fake never lags, which is why this passed in development.

**Real defect it exposed (fixed):** with Protect local *off*, a stale read right after ghsync's own push looks like "GitHub went back to the old version", and a two-way sync then pulls old content over the folder. Reproduced on 0.3.0 with a fake that lags (`settings.py` rolled back from v2 to v1). Fix: `fetch_remote_checked()`. If the head read is strictly **behind** the commit recorded at the last sync (GitHub compare API), ghsync waits and re-reads (about 15 s in total); if it stays behind, it refuses with instructions. A diverged history (force-push) and normal forward progress are unaffected. With Protect local on, the folder was never at risk; the worst case was a refused push.

**Tests (`TestStaleBranchRead`, 4):** two fail on 0.3.0 (rollback after a lagging read; persistently-behind branch not refused) and pass on 0.3.1; two guards (force-push, normal progress) pass on both. Full suite here: 94 passed, 4 skipped. Expected on Windows: **98 run, OK (skipped=6)**.

**Smoke test:** each GitHub change and each ghsync run now waits until GitHub reports the expected head (up to 45 s), and the mirror step prints diagnostics on failure: GitHub's content, head versus last-synced commit, and ghsync's own output. Validated 14/14 against both a normal fake and one where every branch read lags twice after each move.

---

# 0.3.2: response to the 0.3.1 review (GHS-011)

## GHS-011: stale-branch protection failed open on comparison errors (HIGH, confirmed)

**Reproduced first.** On 0.3.1, a branch read that stays behind plus a failing compare call did not refuse: the sync went ahead (`test_stale_head_with_compare_failure_does_not_revert_local`, `test_unconfirmable_newer_head_is_refused_too`).

**Fix: when the head moved, the relationship must be confirmed before anything runs.**

| Compare result | 0.3.1 | 0.3.2 |
|---|---|---|
| `ahead`, `identical` | proceed | proceed |
| `diverged` (force-push) | proceed | proceed (documented rewritten-history policy) |
| `behind` | retry, then refuse | retry, then refuse |
| API error, 404 (e.g. unrelated histories), unrecognised value | **proceed** | **retry, then refuse** |

Retries take about 15 s in total. The refusal changes nothing and explains the escape for deliberate rollbacks, replaced histories or re-linking to a different repo: delete `.ghsync/state.json`, after which nothing is deleted and differing files are listed. No previous state, or a head equal to the last-synced commit, needs no comparison.

**Tests (`TestStaleBranchRead`, now 7).** On 0.3.1, exactly these two fail; everything else passes:
- stale head + compare failure → refused, local file not replaced
- newer head that can't be confirmed → refused, nothing changes on either side

A third new test is a guard: a transient compare failure (two errors, then success) recovers and syncs. Full suite here: 97 passed, 4 skipped. Expected on Windows: **101 run, OK (skipped=6)**. Smoke test 14/14 against both the normal and the lagging fake.

**Trade-off, stated plainly:** during a GitHub compare-API outage, syncs whose branch has moved are refused until it recovers. A force-push to *unrelated* history (GitHub answers 404, not `diverged`) also needs the state reset.

## Other review items
- **Backup durability:** documented in the README limitations, as the reviewer suggested: backups survive crashes, but a directory entry made just before a power cut may not.
- **Mirror semantics, plan binding and remote-deletion confirmation:** preserved, unchanged.
- **GHS-010:** still documented and deferred.

---

# 0.3.3: protected PUSH left conflicts untouched (found in real use)

**Observation (aether-media, freshly linked, Protect local on):** PUSH sent 17 new files and then reported "21 conflict(s) left untouched". Pressing PUSH again did nothing. With protection on, the GUI list shows the SYNC plan, in which conflicts are pushed as local, but the PUSH button ran a push plan that still excluded conflicts.

**Fix:** with Protect local on, PUSH and SYNC both resolve conflicts to the local version, since the folder is the source of truth. Only SYNC also reverts files changed on GitHub alone and removes GitHub-only files. Protect-off behaviour is unchanged.

**Tests:** `test_push_sends_local_version_of_conflicts` (engine; reproduces the freshly linked repo) and `test_push_button_sends_conflicts_shown_in_the_list` (real GUI). Both fail on 0.3.2 with the same "conflict(s) left untouched" outcome seen in use, and pass on 0.3.3. The guard `test_push_mode_does_not_revert_github_changes` still passes. Full suite here: 99 passed, 4 skipped. Expected on Windows: **103 run, OK (skipped=6)**. Smoke test 14/14 against the fake.

---

# 0.3.4: confirmed SYNC silently dropped in the GUI (found in real use)

**Observation (aether-media, Windows):** SYNC showed "This will delete 0 file(s) from this folder and 2 file(s) from GitHub". After *Yes*, the log showed only `> SCANNING`, never `> SYNCING`, and nothing was deleted. PUSH (no dialog) worked.

**Cause:** closing the dialog re-activates the main window. Its refresh-on-focus (when the last scan is over 15 s old) started a scan first; the confirmed sync then reached `run_job`, found the GUI busy, and returned **silently**. Any action that needs a confirmation dialog could hit this if the dialog stayed open long enough.

**Fix:**
- `run_job` never drops a user action. If a job is running, the confirmed action waits (one at a time), logs `> SYNCING - waiting for the current scan to finish`, then runs. Plan binding (GHS-007) still applies, so if the scan revealed real changes the sync is refused and the list refreshes, as before.
- Refresh-on-focus is suppressed while a confirmation dialog is open and while an action is waiting.

**Tests (real GUI, offscreen):** `test_confirmed_sync_survives_a_refresh_started_by_closing_the_dialog` and `test_dialog_closing_does_not_trigger_focus_refresh`. Both fail on 0.3.3 (the two GitHub files remain, as in the screenshot) and pass on 0.3.4. Full suite here: 101 passed, 4 skipped. Expected on Windows: **105 run, OK (skipped=6)**. Engine unchanged apart from the version number.

---

# 0.4.0: Multi-Project Foundation (feature milestone, for review)

**Baseline rule:** `ghsync.py` (the sync engine) is **byte-identical to 0.3.4** (checked with `cmp`), so every filesystem, Protect-local, stale-branch and recovery guarantee is inherited unchanged. New code: `ghsync_projects.py` (Qt-free registry and status) and GUI changes. GUI version 0.4.0; the engine still reports 0.3.4.

## Done-conditions (from the design review) and evidence

| Condition | How | Tests |
|---|---|---|
| Register ≥3 projects, retained after restart | JSON registry in `%APPDATA%\ghsync\projects.json`, atomic writes, OS-locked updates | `test_projects_survive_a_restart`, `test_projects_are_listed_after_a_restart` (GUI) |
| Reject duplicate, overlapping or conflicting destinations | Identity = `realpath` (resolves symlinks and **junctions**) + `normcase`; nesting either way refused; same owner/repo (case-insensitive) + branch refused when adding **and before linking**; a clash created later (e.g. via CLI) shows `CLASH` and blocks syncing | `TestRegistry` (9), `TestDestinations` (5), GUI clash, link and nesting tests |
| Status without mixing identities | Background sweep keyed by project id, one project at a time, open project excluded (its live plan is authoritative) | `test_status_rows_match_their_projects`, `test_background_sweep_never_touches_the_open_project` |
| Switching during background scans never crosses results | Every plan and watcher result carries its root; results for a project that is no longer open are discarded; switching is refused while a mutating job runs | `test_switching_project_discards_the_old_projects_scan` (**fails on 0.3.4**), `test_switching_is_refused_while_a_sync_runs` |
| Sync each project through the existing engine with all protections | Unchanged `run_sync`; existing confirmation, plan binding and Protect local paths | `test_sync_still_goes_through_the_protected_engine` + the whole 0.3.4 suite |
| 0.3.4 suite runs unchanged, plus multi-project tests | All 0.3.4 tests pass. The only harness change is that GUI tests get a per-test registry folder and wait for the status sweep | 132 passed, 6 skipped here |

## Additional safeguards (beyond the design review)

1. **Per-thread output routing (fails on 0.3.4).** 0.3.4 captured job output by swapping the process-wide `sys.stdout`, so text printed by any other thread landed in the running job's log. 0.4.0 installs a router that sends each thread's output to its own target. Background status and watch work goes to a discard sink. (`test_output_of_parallel_work_stays_out_of_the_job_log`)
2. **Junction-aware identity.** Covered above; a Windows-only test makes a real `mklink /J` alias.
3. **Bounded GitHub use.** One `ref` request per project per sweep (`test_status_is_one_api_call`), 0.2 s between projects, every 5 minutes or on CHECK ALL.
4. **Lock-safe sweep.** The sweep never scans the open project: a status scan briefly takes a project's lock to save its hash cache, and must not collide with a sync of that project.
5. **0.3.4 defect fixed in passing:** switching folder while a background watcher scan was running could show the old folder's plan under the new one. Syncing it would have been refused by plan binding, but the display was wrong.

## Deliberately out of scope (per the design review)
Bulk PUSH/SYNC, automatic or unattended syncing, parallel mutating jobs, multi-repo transactions, notifications for projects other than the open one.

## Revert-proof
Against 0.3.4, every existing test passes. Of the 12 new GUI tests, 11 fail. The two that test real behaviour, output isolation and project switching, fail behaviourally (the other thread's text in the log; project A's scan shown while B was open). The rest fail because 0.3.4 has no dashboard. The engine-protection guard passes on both. `test_projects.py` needs the new module.

## Expected on Windows
`Ran 138 tests ... OK (skipped=7)`. The 7 skips are POSIX-only: symlinks, permissions and one symlink-alias test. The real-junction and case-insensitive registry tests run there. **Not yet run on Windows.** The 14-step live smoke test is unaffected (engine unchanged).

---

# 0.4.1: response to the 0.4.0 review (GHS-014, GHS-015, registry schema)

All three issues were reproduced on 0.4.0 before fixing: 13 new tests fail there, and everything else passes.

## GHS-014: destination ownership bypassable through the CLI (HIGH, confirmed)

**Reproduced:** `test_cli_sync_into_an_owned_destination_is_refused` is the reviewer's scenario: two registered projects, B re-linked to A's repo and branch, the registry reports the clash, and B is synced through the real CLI. On 0.4.0 the sync succeeds and A's file is replaced.

**Fix: enforced at the operation boundary, in the engine.** New `ghsync.destination_guard()`:
- `_run_sync_locked` calls it **under the project lock and before any GitHub request**, for push, pull and sync (not `--dry-run`).
- `cmd_link` checks the proposed destination before writing `config.json`. `cmd_init` checks it after creating the repo and before linking.
- The GUI's own check remains as an earlier warning; it is no longer the enforcement.
- It applies to **any** folder, listed or not, whose destination another listed project owns.
- A damaged registry, or a registry module that is present but won't load, **fails closed**. No registry module or file (engine used alone, CLI-only) means no restriction, so 0.3.x behaviour is unchanged.

**Lock ordering:** the guard reads the registry snapshot, which is written atomically, **without** taking the registry lock. The registry lock is only ever taken by registry edits and never while holding a project lock, so there is no ordering between the two and no global lock held across network calls. A concurrent re-link racing the check can at worst create a clash, which the next sync then refuses.

**Loading:** the engine loads `ghsync_projects.py` by explicit path from its own folder. The first version used a plain import, which silently failed under `python -I` (the script folder is not on `sys.path`) and let the CLI sync through: the CLI tests caught this fail-open before release. When run as a script, the engine aliases itself as `ghsync` so the registry module never imports a second copy.

**Engine change:** 60 lines added plus the version number; no existing engine line altered (diff vs 0.3.4). Engine version 0.4.1.

## GHS-015: rejected folder could still become active (MEDIUM, confirmed)
`_initial_root()` now drops an explicitly given folder that registration rejected, and falls back to a listed project. With nothing listed, the window shows a *No project open* state instead of the working directory. Only listed folders can ever be active. Tests: a nested folder with a valid config given at startup is not activated and can't be synced; a rejected folder with an empty list shows no project.

## Registry schema (LOW)
`load_registry()` now rejects, without modifying the file: an unknown `version`, duplicate ids, empty ids, relative roots, and hand-edited duplicate or nested roots.

## Documentation
The README now defines `IN SYNC` in the dashboard as "no changes detected since the last sync", not a file-by-file comparison.

## Results
Here: **148 passed, 6 skipped** (twice). Expected on Windows: **`Ran 154 tests ... OK (skipped=7)`**. Smoke test now **16 steps**; steps 15-16 check, on real GitHub, that a second folder on a registered project's branch is refused by both the engine and the CLI. It uses a throwaway project list and never touches the real one. Validated 16/16 against the normal and the lagging fake; **not yet run on Windows or real GitHub**.

---

# 0.4.2: response to the 0.4.1 review (GHS-016)

**Decision:** project-root isolation applies to **all** entry points, not just the window.

**GHS-016: unregistered nested folders syncable through the CLI (MEDIUM, confirmed).** Reproduced on 0.4.1: a folder inside a listed project, with its own config and a different destination, synced through `run_sync` and the CLI. A folder *containing* a listed project did too.

**Fix:** new `ghsync_projects.overlap_message()` and engine `nesting_guard()`. It is called by `destination_guard()`, so it covers push, pull and sync under the project lock, and also runs at the start of `cmd_link` and `cmd_init`, **before any GitHub request** (so nothing is created or queried for a refused folder). It refuses a folder nested inside, or containing, any listed project; the listed project itself and siblings with a common name prefix are unaffected. A damaged registry fails closed, as before. `status`, `diff` and `--dry-run` stay available.

**Tests:** `TestNestedRoots` (5) and `TestNestedCli` (1, real `python -I` CLI). On 0.4.1, the 4 refusal tests fail; the 2 guards (listed project and siblings unaffected, read-only still available) pass on both. One 0.4.1 GUI test had built its nested fixture by syncing it *after* the parent was listed, which is now correctly refused; its setup order was fixed and its assertions are unchanged.

**Documented limitation (as the reviewer suggested):** destination and nesting checks are **admission-time**, evaluated against a registry snapshot when an operation starts. A registration or re-link made while a sync is already running isn't detected until the next operation. There is deliberately no global lock across network activity.

**Results:** here **154 passed, 6 skipped** (three runs). Expected on Windows: **`Ran 160 tests ... OK (skipped=7)`**. Smoke test 16/16 against the fake (unchanged steps). Engine and GUI both report 0.4.2.

---

# 0.4.3: tool caches skipped by default (found in real use)

**Observation:** `.pytest_cache/` and `*.egg-info/` folders were synced unless each project's ignore file listed them.

**Change:** the built-in ignore list adds `.pytest_cache/`, `*.egg-info/`, `.mypy_cache/`, `.ruff_cache/`, `.tox/`, `.nox/`, `.hypothesis/` and `.ipynb_checkpoints/`: always generated, never source. `build/` and `dist/` are deliberately **not** added, because some projects commit them and built-in rules can't be overridden. As with every ignored path (GHS-003), copies already on GitHub are held: left in place, never deleted.

**Tests (`TestDefaultCaches`, 4):** not pushed (fails on 0.4.2); not pulled (fails on 0.4.2); already on GitHub, left alone (guard); look-alike names (`egg-info.md`, `tox/config.ini`, …) still sync (guard). Here: 158 passed, 6 skipped. Expected on Windows: **`Ran 164 tests ... OK (skipped=7)`**. Smoke test 16/16 against the fake. Engine change: the ignore list and version only.

---

# 0.5.0: secrets check before push, and clean-up of ignored files on GitHub (features, for review)

Two features chosen to complement the mirror model rather than extend it toward a git client.

## 1. Secrets check before every push
- **Where:** `_run_sync_locked`, after plan binding and **before anything happens** (the pull included), for every file in the push set with content. That covers push, sync, protected mirror restores, and KEEP LOCAL, from the CLI or the window. Deletions are never blocked.
- **What:** credential-shaped file names (`.pem`/`.key`/`.p12`/`.pfx`/`.ppk`/`.keystore`/`.jks`/`.kdbx`, `id_rsa` family excluding `.pub`, `.env`/`.env.*` excluding templates, `.netrc`, `.pypirc`, `.git-credentials`, `.htpasswd`, `credentials.json`, `key(s).txt`, `token(s).txt`, `secrets.json/yaml/yml/toml`). Plus high-confidence content patterns in text files ≤ 2 MB: GitHub (`gh[pousr]_`, `github_pat_`), OpenAI/Anthropic `sk-` (≥32 chars, mixed letters and digits, so CSS class names don't match), AWS `AKIA/ASIA`, Google `AIza`, Slack `xox?-`, Stripe `sk_live_/rk_live_`, and PEM/PGP private-key blocks. Generic `password = …` heuristics were deliberately excluded (false positives in test code). `secret(s).txt` was dropped from the name list during development after it flagged ordinary notes files in the existing suite.
- **Never prints the secret**, only `ghp_…(40 chars)`-style masks. Results are cached by blob SHA.
- **Approval is bound to content:** `allow_secrets` is `True` (CLI `--allow-secrets`, one run) or a set of `(path, blob sha)`. Any flagged file not in the set refuses the push, so a file edited after approval is refused again. The GUI dialog defaults to *Cancel*.
- **Self-test:** the scanner is run over ghsync's own source tree and must find nothing. Test credentials are assembled at runtime, so the repo never contains token-shaped strings (relevant to GitHub push protection and to ghsync's own check).

## 2. Clean up ignored files on GitHub
- `clean_targets(snap)` = held paths whose reason is **ignored** and that exist on GitHub. Other held entries (unsafe names, symlinks, submodules, oversized or unreadable local files) are never included.
- `run_clean()` / `ghsync clean [--dry-run] [--yes]` / GUI **CLEAN UP**: under the project lock, behind `destination_guard` (clash and nesting rules), bound to the confirmed list (`clean_digest`), one commit, then the removed paths are dropped from the baseline. Local files are never touched.

## Tests
`tests/test_secrets_clean.py` (18) and `TestGuiSecretsAndClean` (4, real window). On 0.4.3, 19 of 22 fail. The 3 that pass are guards for behaviour that must stay: the explicit allow flag, deleting a secret file, and push-anyway pushing. Full suite here **180 passed, 6 skipped** (twice). Expected on Windows **`Ran 186 tests ... OK (skipped=7)`**. Smoke test now **18 steps**, adding a fake token refused on real GitHub and an ignored file cleaned from GitHub with its local copy kept. 18/18 against the normal and the lagging fake. **Not yet run on Windows or real GitHub.**

**GUI layout fix found while verifying 0.5.0:** at the minimum window width, the new CLEAN UP button pushed the action bar past its space, and button labels were clipped. The cause was the explicit `setMinimumSize(1020, …)`, which overrode the layout's own minimum. Now the commit message has its own row, buttons can't shrink below their labels (the QSS letter-spacing is included), the window's minimum width comes from its layout, CLEAN UP is visible only when there's something to clean, and the status line truncates (full text in a tooltip) instead of widening the window. Checked by rendering the window offscreen.

---

# 0.5.1: secret and clean-up safety closure (GHS-017, GHS-018)

Both findings reproduced, both fixed. No new features.

## GHS-017 (HIGH): a failed secret inspection was cached as clean
**Reproduced, and worse than reported.** The review reproduced the cache half. The end-to-end case also fails on 0.5.0: with `read_local` failing once during the scan and succeeding at upload, `run_sync` completed and **the token-bearing file was pushed** (`test_read_error_during_scan_blocks_the_push`, and smoke step 16 against the fake).

**Fix.** `_scan_one` returns `(findings, verified)`, and there are three outcomes:
- **clean:** inspected, nothing found;
- **flagged:** inspected, something found;
- **unchecked:** the read failed, *or* the content no longer matches the planned blob SHA.

Changes:
- An unchecked result gets an explicit `could not be checked (…)` finding and is **never cached**. Only verified results enter `_SECRET_CACHE`.
- `_run_sync_locked` raises `SecretsUnchecked` (a subclass of `SecretsFound`, so existing handlers still catch it) whenever any finding is unchecked, **before** the approval logic. Neither `allow_secrets=True` nor any `(path, sha)` approval can cover it, because nothing was inspected.
- In the window, an unchecked file gets an information-only dialog (OK, no *Push anyway*).
- Binary and >2 MB files still count as *inspected, content not pattern-scanned*. That's the documented limitation, and it's unchanged.

## GHS-018 (MEDIUM): clean confirmation bound to names only
**Reproduced** on 0.5.0: replacing `ignored.db` on GitHub after review left the digest unchanged, and the newer, unreviewed version was deleted.

**Fix.** `clean_digest(cfg, remote_files, targets)` hashes:
- the destination (`owner` and `repo` case-folded, `branch` exact);
- every `(path, remote blob sha)`.

The GUI passes the reviewed plan's own snapshot, and fast-forward-only ref updates are unchanged.

## Tests
`tests/test_scan_and_clean_binding.py` (10) and 2 window tests in `TestGuiSecretsAndClean`.
- **GHS-017:**
  - a read error is reported as unchecked;
  - a transient read error is not cached (the reviewer's reproduction: after recovery the token is found);
  - a content/plan mismatch is unchecked;
  - a read error during the scan blocks the push, and nothing uploads;
  - neither `True` nor a matching approval covers an unchecked file;
  - a retry after recovery works;
  - `SecretsUnchecked` is a `SecretsFound`;
  - GUI: an unchecked file gets no *Push anyway*.
- **GHS-018:**
  - a target changed on GitHub after review is refused, and the newer version stays;
  - unchanged targets still clean despite an unrelated GitHub edit;
  - the digest is bound to repo, branch and content (owner/repo case-insensitive);
  - GUI: clean-up refuses a target changed after review.

On 0.5.0, all 12 fail or error. The `SecretsUnchecked` subclass test, the "unchanged targets still clean" guard and the destination-binding unit test error there only because the new names and signature don't exist yet. GHS-018 was additionally reproduced against 0.5.0 with its own digest function: the unreviewed version was deleted. Full suite here **198 tests, OK (skipped=6)**, twice. Expected on Windows: **`Ran 198 tests ... OK (skipped=7)`**.

## Smoke test: 20 steps
- **New step: unreadable file refused even with `--allow-secrets`.** A simulated sharing violation during the scan; nothing reaches GitHub.
- **New step: clean target changed on GitHub after review is refused.** The step waits until GitHub's reads show the target before taking the digest, so a lagging read can't make it pass for the wrong reason.
- **Smoke-test bug fixed:** the `GitHub still not reporting … as head after 45s` warning in the 0.5.0 run was not GitHub lag. `remote_files()` waited for ghsync's last synced commit to be the head. After step 9 commits behind ghsync's back, that commit can never be the head again, so every later step paid a 45 s timeout (it reproduced against the in-memory fake). It now waits for the newest head the test caused, by ghsync or behind its back.

Result: 20/20 against the normal and the lagging fake. On 0.5.0 the GHS-017 step fails (the token is uploaded). **Not yet run on Windows or real GitHub.**

Engine diff since 0.5.0: `_scan_one`/`find_secrets` (three outcomes, no caching of unverified results), `SecretsUnchecked` and its check in `_run_sync_locked`, `clean_digest` and its call in `run_clean`, and the version.

---

# 0.6.0: ignore-file editor, .gitignore templates, project right-click menu (features, for review)

Requested after several weeks of real use on 0.5.1. Sync engine behaviour is unchanged. The new code writes exactly one kind of file, an ignore file in the project root, and only when the user presses SAVE.

## 1. Create / edit ignore files
**`read_ignore_text(root, name)`** returns `(text, blob sha)`, or `(None, None)` if the file is missing.
- Only `.ghignore`, `.gitignore` and `.packagerignore` in the root are accepted (`UnsafePath` otherwise).
- Links and non-regular files are refused, and so are files over 1 MB.
- Non-UTF-8 is refused rather than mangled. The sync already fails closed on such a file.

**`save_ignore_file(root, name, text, expect)`:**
- Same name allow-list, and runs under `ProjectLock`.
- **Stale-edit check:** the bytes on disk must still hash to `expect`, with `None` meaning the file must not exist. If it was edited, created or deleted elsewhere since it was opened, `LocalChanged` is raised and nothing is written.
- Refuses a link or non-regular target, both by `lstat` and by `O_NOFOLLOW` on the temp file.
- Keeps the original BOM and CRLF/LF style.
- Atomic: temp file in the root (`.ghsync-edit-<hex>.ghsync-tmp`, a suffix ignored by default), then fsync and replace. On failure the old file stays and the temp is removed.

**`preview_ignore_edit(root, name, new_text, remote_files)`** returns three lists:
- `start`: local files ignored now that would sync;
- `github`: GitHub-only files ignored now that a sync would act on;
- `stop`: files that sync now and would be ignored.

How the preview works:
- The other ignore files are read with the same fail-closed reader as the sync.
- Local files are listed by a walk that applies only the built-in rules (which no ignore file can undo). It skips links and junctions, unsupported names and ghsync temps, and is capped at 200,000 entries; past the cap the preview is flagged incomplete.
- It writes nothing. It is informational: the resulting sync is still planned, shown and digest-bound as before.
- `ignore_patterns(text)` was factored out of `_read_ignore_file`, so the preview and the sync parse identically. `!` lines stay skipped in both.

## 2. .gitignore templates
- `gitignore_templates()` and `gitignore_template(name)` call GitHub's public `GET /gitignore/templates` endpoints. The templates are CC0.
- They use a new `_get_once()`: a single request with an 8 s timeout and no retries, sending the token if one exists. `api()` retries for about 30 s when offline, which is wrong for an optional lookup.
- On any failure they fall back to three built-in templates (Python, Node, Generic) written for ghsync. A GitHub-only template name raises a clear error when offline.
- `compose_gitignore()` adds a one-line provenance header and, optionally, a block of OS and editor files.

## 3. GUI
- **CREATE / EDIT .GITIGNORE** button on the FOLDER row; disabled while a job runs.
- **`IgnoreEditor` dialog:**
  - file dropdown (`.gitignore`, plus `.ghignore` / `.packagerignore` if present);
  - template dropdown loaded on a worker thread, so being offline never freezes the window;
  - monospace editor; on save, the preview summary with SAVE / CANCEL; warnings on a stale edit or a failed save.
  - The GitHub-only wording follows Protect local: "SYNC will remove them from GitHub" vs "download them".
  - The dialog sets `_confirming`, so closing it doesn't trigger a focus refresh. After saving, the plan refreshes.
- **Project list right-click:**
  - **Open project folder** via `QDesktopServices.openUrl(QUrl.fromLocalFile(root))`, which opens Explorer on Windows;
  - **Open on GitHub** with the URL built from the folder's validated config (quoted), disabled when the folder isn't linked.
  - Opening the menu never switches the open project.
- Combo boxes are now themed.

## Tests
- `tests/test_ignore_editor.py` (28):
  - save: create, CRLF+BOM round trip, stale edit / created / deleted meanwhile refused, name allow-list including `../`, `.ghsync/config.json` and `sub/.gitignore`, symlink target refused (POSIX), failed replace keeps the old file and leaves no temp, non-UTF-8 refused, refused while another process holds the project lock, saved rules drive the next sync;
  - preview: start/stop, GitHub-only, built-ins never listed, `!` lines, other ignore files still count, writes nothing, never follows links (POSIX), real NTFS junction (Windows), fails closed on an unreadable sibling;
  - templates: GitHub list, offline fallback, URL quoting (`C++`), offline built-in vs GitHub-only name, compose, built-ins hide `.env.*`, and the real `_get_once` fails in under 5 s against a dead port.
- `tests/test_gui_ignore.py` (13, real window):
  - CREATE/EDIT label, create from a GitHub template with the preview naming what stops syncing, offline built-ins, un-ignoring shows WILL BE SYNCED and cancel saves nothing, Protect-local wording, external edit not overwritten, other ignore files editable, saving from the window refreshes the plan;
  - right-click: open folder, open on GitHub, another project's menu doesn't switch, a missing folder isn't opened, the signal is wired to the menu.
- **Harness:** `FakeGitHub` gains the template endpoints and a `templates_down` switch, and hooks `_get_once`. `Base` restores it. The 0.5.1 suite still passes with the updated harness.
- **Revert check:** the 41 new tests on 0.5.1 give 40 failed or errored, 1 skipped (Windows-only).
- **Full suite here: 239 tests, OK (skipped=7)**, twice. Expected on Windows: **`Ran 239 tests ... OK (skipped=9)`**. The extra skips are the two new POSIX-symlink tests; the junction test runs on Windows instead.

The smoke test is unchanged (20 steps): nothing new talks to the Git Data API, and the template endpoint is read-only and public.

---

# 0.6.1: ignore-preview closure (GHS-019, GHS-020)

## GHS-019 (MEDIUM): an incomplete preview could look complete
**Reproduced** with the review's exact case: `.gitignore` = `private/`, the rule is removed, and the `private/` listing raises `PermissionError`. 0.6.0 returned empty lists, meaning "nothing changes".

**Fix (fail closed, as the review preferred):** `_all_local_paths()` records every folder it can't list and every entry it can't `lstat`, then raises `PreviewIncomplete(problems)` (a `GhsyncError`) naming each place and reason. The 200,000-entry cap raises it too, so the old `truncated` flag is gone and there is no partial-result path left. `preview_ignore_edit()` lets the exception through.

In the window, an incomplete preview gets a warning that names the places that couldn't be checked and says files there may start syncing unlisted. **Save anyway / Cancel, default Cancel.** No partial list is shown. Saving still uploads nothing by itself: the next sync is planned, listed, digest-bound and secrets-checked as before.

Folders pruned by the built-in rules (`node_modules/`, `.venv/`, …) are never descended, so their being unreadable can't affect the preview, because no edit can un-ignore them.

## GHS-020 (LOW): closing the editor could wait on the template lookup
`IgnoreEditor.done()` no longer calls `wait()`. A lookup still running is disconnected from the dialog, re-parented to nothing and kept in `_LIVE_LOADERS` until its thread finishes. `quit_app()` waits for any such lookup before exiting, which takes at most one 8 s request and only on exit, so a `QThread` is never destroyed while running.

## Tests
`tests/test_preview_incomplete.py` (10):
- **GHS-019 engine (7):**
  - the review's reproduction (fails while unreadable; names `credential.txt` once access is restored);
  - an unreadable entry, an unreadable project root and the size cap each fail closed;
  - every unreadable place is named;
  - guard: an unreadable built-in-ignored folder is irrelevant;
  - `PreviewIncomplete` is a `GhsyncError`.
- **GHS-019 window (2):**
  - the warning names the folder, defaults to Cancel and shows no partial list, and Cancel saves nothing;
  - Save anyway saves.
- **GHS-020 (1):** closing while the lookup hangs returns in under 1 s; the late result never reaches the closed dialog; the thread is released.

On 0.6.0, 8 of 10 fail or error. The two that pass are the built-in-folder guard and Save anyway, which 0.6.0 also did, but without asking. Full suite here **249 tests, OK (skipped=7)**, twice. Expected on Windows **`Ran 249 tests ... OK (skipped=9)`**. Smoke test unchanged, 20/20 against the fake.

Engine diff since 0.6.0: `PreviewIncomplete`, `_all_local_paths()` failing closed, the `truncated` key removed from `preview_ignore_edit()`, and the version.

---

# 0.6.2: test-only correction (found in the 0.6.1 Windows run)

**Windows run of 0.6.1:** 248 of 249 passed, with 9 skipped as expected. One failure: `test_ghsync_own_source_is_clean` flagged `.venv/Lib/site-packages/pip/_vendor/certifi/cacert.pem`.

**Cause: a test bug, not a product defect.** The test built its file list with its own `os.walk`, skipping only `.ghsync`, `__pycache__` and `.git`. It ignored ghsync's built-in rules and the project's ignore files, so a project-local virtual environment in the source folder was scanned. ghsync itself never uploads `.venv/`, because it's a built-in ignore.

**Fix:** the test now scans exactly what ghsync would push, `scan_local(SRC)`, and asserts that `ghsync.py` is in that set. Checks:
- reproduced here with a `.venv/.../cacert.pem` in the source folder: it fails before the fix and passes after;
- a token planted in an ordinary source file is still caught.

**Unchanged:** the engine and GUI code differ from 0.6.1 only in the version strings. Native GUI checks on Windows (`manual_gui_check.py`) all passed on 0.6.1: GHS-019 with a real NTFS-denied folder, and GHS-020 closing the editor in 12 ms. Full suite here 249 tests, OK (skipped=7). Expected on Windows **`Ran 249 tests ... OK (skipped=9)`**.

---

# 0.7.0: follow a moved project folder (feature, for review)

Requested after real use: when a project folder is moved, there was no clean way to update ghsync's list entry (only REMOVE plus ADD). **Constraint from the user: ghsync must not move the project.** The new code changes only the registry entry. The sync engine is unchanged apart from the version string.

## Registry (`ghsync_projects.py`)
`relocation_check(id, new_root)` is read-only and returns `{entry, root, name, dest, old_exists}` for the user to confirm. `relocate_project(id, new_root, expect_dest)` runs the same checks again under the registry lock and refuses unless the destination still equals the confirmed one. It then updates `root` and `name` (the id is kept) with the existing atomic `_save`.

What a relocation must satisfy:
- the project must still be listed; the new folder must exist and must not be the current location;
- `_check_root` with the entry skipped: no duplicate, nothing nested inside or containing another listed project;
- **identity when it can be checked:** if the old folder still exists (a copy), the new folder must sync to the same repo and branch, with "not linked" counting as a value of its own; otherwise it's refused and the user is pointed to ADD and REMOVE;
- **when the old folder is gone,** the registry holds no record of its destination, so identity rests on the confirmation, which shows the new folder's destination (or NOT LINKED) and is bound by `expect_dest`;
- the new destination must not be owned by another listed project (GHS-014 rule).

A damaged registry fails closed, as everywhere else.

**Effect on the engine guards:** once relocated, the new folder passes `destination_guard` / `nesting_guard`. An old copy left behind is refused by `destination_guard` (`DestinationClash`), because the moved entry owns its repo and branch. Nothing in `.ghsync/` stores an absolute path, so sync state, the journal and backups move with the folder and the next plan is empty.

## Window
- Right-click menu gains **Change location…**, after a separator.
- A row whose folder no longer exists shows **FOLDER MISSING** (red), with a tooltip explaining what to do. Clicking it asks whether to locate the folder and never opens the missing path.
- **The flow:** refused while a job runs; folder picker opens at the nearest existing parent; `relocation_check`; refusals shown in a dialog and logged; a confirmation listing from / to / destination and, if relevant, the old-copy note; then `relocate_project`.
- If the relocated project was open, it reopens at the new path; otherwise the status sweep runs.
- `_confirming` is set around the picker and dialogs, so they don't trigger focus refreshes.

## Tests (`tests/test_relocate.py`, 16)
- **Registry (9):**
  - follow a moved folder (id kept, name follows, folder contents untouched);
  - a copy with the same repo is allowed, the old copy is left untouched and refused by `destination_guard`, and the new place passes;
  - old folder still present with a different repo or unlinked: refused;
  - repo owned by another listed project: refused;
  - nesting and duplicates refused;
  - same place, a missing folder and an unknown id refused;
  - a config changed between check and confirm: refused, registry unchanged;
  - an unlinked project can follow an unlinked folder;
  - a damaged registry fails closed and is left untouched.
- **Window (7):**
  - FOLDER MISSING label;
  - relocating the open project reopens it at the new place with an empty plan (state travelled with the folder);
  - clicking a missing project offers to locate it without switching;
  - the wrong folder is refused with a message;
  - declining or cancelling the picker changes nothing;
  - refused while a job runs (the picker isn't even shown).
- `test_right_click_is_wired_to_the_menu` was updated for the new menu item.

On 0.6.2, all 16 fail or error. Full suite here **265 tests, OK (skipped=7)**, twice. Expected on Windows **`Ran 265 tests ... OK (skipped=9)`**. Smoke test unchanged, 20/20 against the fake.

---

# 0.7.1: relocation identity and status binding (GHS-021, GHS-022)

## GHS-021 (MEDIUM): an unrelated folder could be accepted when the old one was gone
**Reproduced** on 0.7.0 with the review's case: `original` linked to `me/important-project`, deleted; `unrelated` (`me/other-project`) was accepted.

**Fix (the review's recommendation): the registry remembers each project's last verified destination.**
- Entries gain an optional `dest` field. Absent means never recorded; `null` means verified not linked; otherwise `[owner, repo, branch]`, case-folded like the rest of the registry. Schema version stays 1: 0.7.0 lists load unchanged, and a malformed `dest` fails closed like any other bad field.
- **Recorded:**
  - on ADD;
  - on relocation (the new destination);
  - by `record_destinations()` whenever the window reloads the list. That covers every listed folder that exists, so a re-link is followed. It writes only when something changed, and a missing folder keeps its last record.
- **Relocating a missing folder:**
  - with a record, the picked folder must match it exactly (including "not linked"); anything else is refused, pointing to ADD/REMOVE;
  - with no record (listed before 0.7.1, folder gone before it was ever refreshed), relocation is allowed but flagged.
- **Copied (old folder present):** unchanged from 0.7.0. The new folder must match the old folder's live destination.
- `relocation_check` returns `verified` (matched a known repo and branch) and `known` (there was anything to compare).
- **Window wording:** "Verified: it syncs to the same repo and branch as before" with Yes as the default; otherwise "CAN'T VERIFY …", with the reason (no record, or not linked) and **No** as the default.
- The `expect_dest` binding from 0.7.0 is unchanged.

## GHS-022 (LOW): a background status could outlive a relocation
- `StatusWorker` stamps each result with the folder it scanned (`st["root"]`).
- `_status_result` discards a result whose folder isn't the entry's current location (`same_root`), and also results for a project removed meanwhile.

## Tests
- **New `tests/test_relocate_identity.py` (13):**
  - **GHS-021:** the review's reproduction (refused, both repos named, registry unchanged); a matching move is verified and the new destination recorded; the record follows a re-link while the folder exists, with no write when nothing changed; a missing folder keeps its record; no record is allowed but flagged (`verified` and `known` both False); a project recorded as not linked accepts an unlinked folder (unverified) and refuses a linked one; a 0.7.0 list still loads; malformed records fail closed (4 shapes).
  - **Window:** a verified move says so and defaults to Yes; an unverifiable move says CAN'T VERIFY and defaults to No; reloading the list records destinations.
  - **GHS-022:** a status for the old location is discarded while one for the new location is accepted; a status for a removed project is ignored.
- **Two 0.7.0 tests adjusted:** `test_repo_owned_by_another_listed_project_is_refused` and `test_change_after_confirmation_is_refused` changed a moved folder's repo, which the new identity check now refuses first. They now start from a pre-0.7.1 list with no record, so they still exercise the clash rule and the confirm binding they were written for.

On 0.7.0, 12 of the 13 new tests fail or error; the one that passes is the backward-compatibility guard. Full suite here **278 tests, OK (skipped=7)**, twice. Expected on Windows **`Ran 278 tests ... OK (skipped=9)`**. Smoke test unchanged, 20/20 against the fake.

---

# 0.8.0: project list sort, filter and resizable sidebar (feature, for review)

Requested from real use with 274 listed projects: the list is in the order projects were added, which suits recent work but makes older projects hard to find, and long names were cut off at the fixed 300 px sidebar. **GUI only.** The engine and registry are unchanged apart from the version string.

## What changed (`ghsync_gui.py`)
- **Sort:** the **ADDED / A–Z** toggle (checkable buttons; the active one gets an amber outline).
  - `visible_projects()` returns the list as shown: filtered, then, for A–Z, sorted by `natural_key` (case-folded, digit runs compared as numbers, folder as tie-break).
  - Stored in QSettings `project_sort`; the registry order is never changed.
- **Filter:** a `QLineEdit` (clear button, **Ctrl+F**) matching name or folder, case-insensitively. The count label reads `N` or `shown OF N`.
- **Row identity:** rows were already bound to their folder (`UserRole`), and clicks, the right-click menu and REMOVE all read the folder from the row. So display order can never open, relocate or remove the wrong project.
  - REMOVE stays disabled when the open project is filtered out of view.
- **Sidebar:** the fixed-width `QHBoxLayout` became a `QSplitter` (sidebar 220–760 px, handle 8 px with a hover colour, not collapsible).
  - The width is saved on drag (QSettings `sidebar_width`) and clamped on load; a junk value falls back to 300.
  - It's applied on first show against the splitter's real width, because sizes set before layout are scaled. The main panel's minimum width still wins in a window too narrow for both.
- **Tooltips:** the full name on the first line, the folder on the second.

## Tests (`tests/test_project_list.py`, 14)
- **Sort:**
  - the default is the order added;
  - A–Z is case-insensitive and natural (`mike2` before `mike10`), and toggling back restores the order;
  - the saved registry order is unchanged;
  - a sorted row opens the project it shows, and its right-click target is that project;
  - the choice survives a restart, and a status refresh keeps the order.
- **Filter:**
  - name or folder matches, the count, no matches, clearing;
  - a filtered row opens the project it shows;
  - REMOVE is disabled when the open project is hidden.
- **Tooltip:** full name, then folder.
- **Sidebar:**
  - resized width saved and restored exactly at 1400 and 1920 px windows;
  - an out-of-range or junk saved width is clamped;
  - `natural_key` unit test.

On 0.7.1, all 14 fail or error. Full suite here **292 tests, OK (skipped=7)**, twice. Expected on Windows **`Ran 292 tests ... OK (skipped=9)`**. Smoke test unchanged, 20/20 against the fake.
