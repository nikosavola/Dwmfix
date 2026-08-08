# DWMfix Improvement Plan

This document is a set of Markdown-formatted GitHub issues covering security,
code quality, stability, modernization, DevOps, and performance findings from
a full review of `DWMfix.py` (the entire codebase — a single ~980-line
PyQt6/pywin32 Windows tray application).

> **Note:** GitHub Issues are disabled on this repository, so these are
> checked in here instead of filed individually. Each section below is
> written as a self-contained issue (title + body) that can be copy-pasted
> into GitHub Issues, or any other tracker, if/when issue tracking is
> enabled. Line numbers refer to `DWMfix.py` at the time of writing
> (commit `e2ff6f8`, v1.2.6).

---

## 1. [Security] Auto-update installs unsigned/unverified release artifacts (RCE risk)

**Severity: Critical**

### Summary
`UpdateCheckThread` / `DownloadUpdateThread` / `install_update()` (lines
185–263, 445–510) implement self-update entirely without content-trust
verification: the app fetches the latest GitHub release, downloads an asset,
and runs a generated `.bat` script that extracts the zip and `xcopy`'s its
contents directly over the running installation before relaunching the exe.

### Risk
- No checksum or signature verification is performed on the downloaded zip
  before it is extracted and executed as the application (lines 240–263,
  475–510).
- If the named asset `DWMfix.zip` isn't found, the code silently falls back
  to `assets[0]` — the *first* asset of the release, whatever it is (lines
  212–213) — and still treats it as a trusted app bundle to install.
- The batch file uses `xcopy /y /e /q` with no allow-list of files, so a
  single compromised release, defaced Releases page, or asset URL
  substitution results in a silent full binary replacement and automatic
  re-execution.
- This is a working RCE chain even though the transport is TLS: TLS ensures
  nothing tampered the request in flight, but does nothing to ensure the
  *content of the release itself* is what the maintainer intended.

### Suggested Fix
- Publish a SHA-256 checksum (and ideally a detached signature) alongside
  each release asset; verify it in `DownloadUpdateThread` before emitting
  `finished`.
- Never fall back to an arbitrary asset — if `DWMfix.zip` isn't present,
  treat it as "no update available" and surface an error instead of
  silently substituting another file.
- Code-sign the executable (Authenticode) so Defender/SmartScreen attest to
  publisher identity, and verify the extracted `DWMfix.exe`'s signature
  before restarting it.
- Consider replacing the batch-file relaunch/copy dance with a small,
  reviewable Python-based updater step instead of a multi-line shell script
  assembled by string formatting.

### Files
- `DWMfix.py:185-263` (`UpdateCheckThread`, `DownloadUpdateThread`)
- `DWMfix.py:445-510` (`on_update_available`, `install_update`)

---

## 2. [Security] Enabling autostart deletes the `StartupApproved\Run` flag, evading Task Manager/Defender heuristics

**Severity: High**

### Summary
`toggle_startup()` (lines 631–657) writes the app to
`HKCU\...\CurrentVersion\Run` to start with Windows. When enabling, it
explicitly finds and **deletes** the corresponding value under
`...\Explorer\StartupApproved\Run` (lines 644–649):

```python
approve_key = winreg.OpenKey(..., r"...\Explorer\StartupApproved\Run", ...)
winreg.DeleteValue(approve_key, "DWMfix")
```

### Risk
- `StartupApproved\Run` is where Windows records whether a user *disabled*
  a startup entry from Task Manager's Startup tab. Deleting (rather than
  leaving alone, or writing the correct "enabled" binary blob) the value is
  a technique associated with persistence-hiding malware, can leave stale
  Task Manager UI state, and can trip antivirus/EDR heuristics that
  specifically watch this key for tampering.
- The whole block is wrapped in a bare `except Exception: pass`, so any
  failure here (e.g. permissions) is silently swallowed with no feedback to
  the user, including for the primary `Run` key write itself.

### Suggested Fix
- Don't touch `StartupApproved\Run` at all — Windows manages it. If the
  goal is to guarantee the item shows as "enabled" in Task Manager, write
  the correct 12-byte "enabled" blob instead of deleting the value.
- Replace the bare `except Exception: pass` with proper error
  handling/logging and user-visible feedback if the registry write fails.

### Files
- `DWMfix.py:622-657`

---

## 3. [Security] Updater uses fixed, predictable filenames in the shared temp directory

**Severity: Medium**

### Summary
`DownloadUpdateThread` and `install_update()` write to hardcoded paths under
`tempfile.gettempdir()`:

```python
temp_zip = os.path.join(tempfile.gettempdir(), "dwmfix_update.zip")   # line 249
extract_dir = os.path.join(temp_dir, "dwmfix_extract")                 # line 481
bat_path = os.path.join(temp_dir, "dwmfix_updater.bat")                # line 482
```

The smoothness test page also writes to a fixed name,
`dwmfix_smoothness_test.html` (line 941).

### Risk
On a shared/multi-user Windows machine, a fixed, predictable filename in a
world-writable temp directory is subject to classic TOCTOU/squatting
attacks: another local process could pre-create the file/symlink or race
the write, causing attacker-controlled content to be extracted and
`xcopy`'d over the app directory, or executed via the generated `.bat`.

### Suggested Fix
- Use `tempfile.mkstemp()` / `tempfile.TemporaryDirectory()` with exclusive
  creation for the zip, extract dir, and batch script instead of fixed
  names.
- Combine with issue #1 — checksum verification further mitigates this
  class of attack.

### Files
- `DWMfix.py:249, 480-482, 941`

---

## 4. [Code Quality] Replace pervasive silent `except: pass` blocks with logging

**Severity: Medium**

### Summary
The codebase has more than a dozen broad exception handlers that discard
the error entirely, e.g.:
- `move_to_monitor()` — bare `except:` falls back to `self.move(0, 0)` (line 148)
- `UpdateCheckThread.run()` — `except Exception: pass` (line 217)
- `update_monitor_list()` — `except Exception:` fallback (line 545)
- `toggle_startup()` — `except Exception: pass` (line 656)
- `toggle_test_window()` — `except Exception: pass` (line 945)

### Risk
When something goes wrong on a user's machine (registry access denied, no
network, corrupted settings, monitor enumeration failure), there is
currently no way for the developer — or an advanced user — to find out why,
since nothing is logged anywhere. This makes triaging bug reports almost
impossible and hides regressions during development.

### Suggested Fix
- Add Python's `logging` module with a rotating file handler (e.g.
  `%LOCALAPPDATA%\DWMfix\dwmfix.log`) initialized at startup.
- Replace bare/broad `except:` / `except Exception: pass` with
  `except SpecificException as e: logger.warning(...)` (or
  `logger.exception(...)`) at minimum, keeping the fallback behavior but
  recording *why* it happened.
- Add a "View Log" action to the tray menu to make bug reports easier to
  triage.

### Files
Multiple locations across `DWMfix.py` (search for `except`).

---

## 5. [Code Quality] Split the 980-line single-file app into a proper package

**Severity: Medium**

### Summary
`DWMfix.py` is a single ~980-line file containing: Qt widgets
(`CheckableComboBox`, `StealthWorker`), background threads
(`UpdateCheckThread`, `DownloadUpdateThread`), the main window/controller
(`ControlPanel`), Windows registry helpers, the self-update installer, IPC
server/client setup, and a ~250-line embedded HTML/CSS/JS string for the
smoothness test page (lines 696–939).

### Risk
- Hard to review/diff — a change to the updater and a change to the tray
  icon show up in the same file/diff.
- Hard to test in isolation — no module boundaries to mock across.
- The embedded HTML page has no syntax highlighting/linting as Python
  source and bloats the file PyInstaller has to parse/bundle.

### Suggested Fix
Restructure into a package, e.g.:

```
dwmfix/
  __init__.py          # __version__
  app.py                # entry point / QApplication + IPC bootstrap
  ui/
    control_panel.py
    checkable_combo.py
  worker.py             # StealthWorker
  updater.py            # UpdateCheckThread, DownloadUpdateThread, install flow
  windows.py            # winreg / startup helpers
  assets/
    smoothness_test.html
    cookielogo.png
```

Load `smoothness_test.html` via `get_resource_path()` instead of an inline
triple-quoted string, and update the PyInstaller spec to bundle the
`assets/` directory.

### Files
- `DWMfix.py` (whole file), especially `DWMfix.py:696-939`

---

## 6. [Code Quality] Replace hand-rolled version comparison with `packaging.version`

**Severity: Low**

### Summary
`UpdateCheckThread.is_newer()` (lines 220–229) manually splits version
strings on `.`, casts to `int`, pads with zeros, and compares tuples,
falling back to a raw string comparison (`online > current`) if anything
raises.

### Risk
- Fails or produces wrong results for any non-purely-numeric tag such as
  `1.3.0-beta` or `1.3.0rc1`, and the string-compare fallback path can give
  incorrect results for multi-digit version segments (e.g. lexicographic
  comparison of `"1.10"` vs `"1.9"` does not match semantic ordering).
- Re-implements a solved problem (PEP 440 / semver comparison) that already
  has an audited, widely-used implementation.

### Suggested Fix
Use `packaging.version.parse()` (add `packaging` to `requirements.txt`) and
compare `Version` objects directly:

```python
from packaging.version import parse
return parse(online) > parse(current)
```

### Files
- `DWMfix.py:220-229`

---

## 7. [Stability] Update/download QThreads have no lifecycle management, risking crashes on app exit

**Severity: Medium**

### Summary
`self.update_thread` (line 287) and `self.download_thread` (line 464) are
`QThread` subclasses started with `.start()` and never explicitly waited
on, stopped, or connected to a cleanup slot.

### Risk
If the user quits the app (tray → "Exit Completely", or the auto-update
flow's own `QtWidgets.QApplication.quit()` at line 508) while
`UpdateCheckThread` or `DownloadUpdateThread` is still running, Qt will emit
a runtime warning ("QThread: Destroyed while thread is still running") and
can crash or corrupt state, since the underlying C++ object may be
destroyed out from under the still-running Python thread.

### Suggested Fix
- Connect each thread's `finished` signal to `deleteLater`, and keep a
  strong reference until it finishes.
- On `QApplication.aboutToQuit`, call `.quit()`/`.wait()` (with a timeout)
  on any still-running threads before exiting.
- Consider `QThreadPool` + `QRunnable` for these short, one-shot network
  tasks instead of full `QThread` subclasses.

### Files
- `DWMfix.py:185-263, 287-289, 458-469, 508`

---

## 8. [Performance] Per-monitor 60fps gradient repaint does more CPU/GPU work than the DWM workaround needs

**Severity: Medium**

### Summary
Each `StealthWorker` runs a `QTimer` at 16ms (~60Hz, line 598) that calls
`repaint()`, and `paintEvent()` (lines 164–183) recomputes a full gradient
every frame — a 13-stop `QConicalGradient` built in a Python `for` loop when
boosted (400×400 px), or a 2-stop `QLinearGradient` otherwise — for *every
currently active monitor* simultaneously.

### Risk
- With N secondary monitors selected, this is N independent Python-level
  paint loops each running 60 times/second indefinitely while the app is
  active — a workaround intended to *reduce* system-wide power/perf side
  effects that itself keeps multiple cores lightly busy for as long as the
  app runs.
- Boost Mode makes this worse: the window grows to 400×400px and repaints a
  13-stop conical gradient every 16ms per monitor — explicitly recommended
  in the UI to the users experiencing the most stutter, i.e. the users most
  sensitive to added overhead (`boost_check` tooltip, line 353).

### Suggested Fix
- Investigate whether DWM composition can be kept "awake" with a cheaper
  invalidate (e.g. alternating a 1×1 pixel region, or a layered-window
  flip) rather than continuously recomputing full gradients in the
  CPU-bound Python paint path.
- Precompute gradient stop tables once (a small LUT indexed by `offset`)
  instead of rebuilding `QColor.fromHsv(...)` objects and calling
  `setColorAt` for 13 stops every frame.
- Measure whether the render interval genuinely needs to be 16ms/60Hz, or
  whether a slower cadence (e.g. 33ms/30Hz) is equally effective at
  preventing DWM's low-power composition path — this directly affects the
  tool's own resource cost, which is the entire premise it's trying to fix.

### Files
- `DWMfix.py:99-183, 598`

---

## 9. [Modernization] Add type hints, `pyproject.toml` packaging metadata, and pin dependencies

**Severity: Low**

### Summary
The project currently has:
- No type hints anywhere in `DWMfix.py`.
- No `pyproject.toml`/`setup.cfg` — it's a bare script plus
  `requirements.txt`.
- `requirements.txt` pins nothing (`PyQt6`, `pywin32` with no version
  bounds), so a fresh `pip install -r requirements.txt` can pull a PyQt6
  major/minor release with breaking API changes at any time.
- No single source of truth for the version string — `self.version =
  "1.2.6"` (line 286) is a Python literal disconnected from git tags/releases
  and any packaging metadata.

### Suggested Fix
- Add a `pyproject.toml` with project metadata and compatible-release
  dependency pins (e.g. `PyQt6~=6.7`, `pywin32~=308`), and read
  `__version__` from a single location shared by the app and the build
  tooling.
- Add type hints incrementally, starting with public method signatures, and
  add `mypy`/`pyright` to CI (see DevOps issue below) with a permissive
  baseline that can be tightened over time.
- Consider `uv`/`pip-tools` to generate a locked `requirements.lock` for
  reproducible builds of the PyInstaller executable.

### Files
- `requirements.txt`, `DWMfix.py:286`, repo root (new `pyproject.toml`)

---

## 10. [Testing] No automated test suite exists

**Severity: Low**

### Summary
There isn't a single test in the repository. This is understandable given
the app is almost entirely Windows GUI/registry/IPC glue, but several
pieces of logic are pure and directly testable today:
- `UpdateCheckThread.is_newer()` (version comparison, lines 220–229)
- `CheckableComboBox.get_display_text()` (label parsing, lines 46–64)
- `UpdateCheckThread`'s asset-selection logic (lines 206–213)

### Suggested Fix
- Extract the pure logic above into standalone functions (or a
  `dwmfix/versioning.py`, `dwmfix/labels.py` module per issue #5's package
  split) so they can be imported and unit-tested without a Qt application
  or Windows APIs.
- Add `pytest` and a `tests/` directory covering at least version
  comparison edge cases (pre-release tags, double-digit segments) and
  monitor-label text formatting.
- Wire `pytest` into the CI workflow proposed below.

### Files
- `DWMfix.py:46-64, 206-229`, new `tests/`

---

## 11. [DevOps] No CI pipeline — add linting and an automated PyInstaller build + release workflow

**Severity: Medium**

### Summary
There are no GitHub Actions workflows in the repository (`.github/`
currently only contains `FUNDING.yml`), no linter/formatter configuration,
and no documented or checked-in build process for producing `DWMfix.exe`
(the `.gitignore` excludes `build/`, `dist/`, and `*.spec`, but no spec file
or build docs exist anywhere in the repo).

### Risk
- Every release is presumably built and uploaded to GitHub Releases by
  hand, with no reproducibility guarantee and no verification that the code
  that was tagged is the code that got packaged — this compounds issue #1's
  auto-update trust problem.
- Nothing catches syntax errors, unused imports, or obvious bugs before
  they land on `main` or get released to users running an app with
  registry write access and a self-replacing updater.

### Suggested Fix
Add `.github/workflows/`:
1. **`ci.yml`** — on every push/PR: `ruff check` (or `flake8`) +
   `ruff format --check` (or `black --check`), and `mypy` once type hints
   land (issue #9), plus `pytest` (issue #10).
2. **`release.yml`** — on tag push (`v*`): checkout, install pinned deps,
   run `pyinstaller` with a checked-in `.spec` file, zip the `dist/` output
   as `DWMfix.zip`, and attach it to a GitHub Release via
   `softprops/action-gh-release` (or similar) — replacing the manual
   release process and guaranteeing the artifact matches the tagged
   source.
3. Optionally, a checksum/signing step feeding into the auto-update
   verification requested in issue #1.

### Files
- New: `.github/workflows/ci.yml`, `.github/workflows/release.yml`, a
  checked-in `DWMfix.spec`

---

## Suggested priority order

| # | Title | Severity | Area |
|---|-------|----------|------|
| 1 | Unsigned/unverified auto-update artifacts | Critical | Security |
| 2 | Autostart deletes `StartupApproved\Run` flag | High | Security |
| 7 | QThread lifecycle / crash on exit | Medium | Stability |
| 11 | No CI / build+release automation | Medium | DevOps |
| 3 | Predictable temp filenames | Medium | Security |
| 4 | Silent `except: pass` everywhere | Medium | Code Quality |
| 8 | 60fps per-monitor gradient repaint cost | Medium | Performance |
| 5 | Monolithic single-file structure | Medium | Code Quality |
| 6 | Hand-rolled version comparison | Low | Code Quality |
| 9 | Type hints / packaging / dependency pinning | Low | Modernization |
| 10 | No automated tests | Low | Testing |
