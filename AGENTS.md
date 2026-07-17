# AGENTS.md — SentinelOS

Context file for AI agents working on this project. Read this before touching any code.

---

## What this project is

**SentinelOS** — a university showcase project built for three courses simultaneously:

| Course | Demo feature |
|---|---|
| Machine Learning | Face auth (OpenCV), voice STT/TTS, AI chat (OpenAI), auto-complete |
| Operating Systems | Smart terminal with AI command guardian, system monitor, process management |
| Computer Networks | Network scanner (nmap), topology map, vulnerability table |

It's a **PyQt6 desktop app** that presents itself as a full OS — frameless window, floating app windows, taskbar, wallpaper. Shown at a university exhibition. **Make it look impressive, not just functional.**

---

## How to run

```bash
# Inside the project root (SentinelOS/)
nix-shell                          # provisions system libs + creates .venv + uv sync
python main.py --simple-login      # skip face auth for dev
python main.py                     # full boot: owl splash → face auth → main OS
```

**Entry point:** `main.py` → `launch_gui()` → `SentinelOSShell`

---

## Architecture — the three layers

```
main.py
  └─ launch_gui()
       ├─ OwlSplashScreen          (ui/splash/owl_splash.py)
       ├─ LoginWindow              (ui/login/login_window.py)
       └─ SentinelOSShell          (ui/os_shell.py)  ← MAIN WINDOW
            ├─ OSTopBar            draggable top bar, clock, course badges, window controls
            ├─ DesktopArea         QMdiArea with wall.png wallpaper + grid overlay
            │    └─ AppWindow(s)   QMdiSubWindow + custom AppTitleBar per floating window
            ├─ MiniAIRail          persistent right panel (ui/dashboard/main_window.py)
            └─ OSTaskbar           bottom bar, app launcher icons, quick scan input
```

**App windows** (launched from taskbar icons, each is a floating `AppWindow`):

| idx | Name | Content widget | Course |
|---|---|---|---|
| 0 | Dashboard | `DashboardPage` | All |
| 1 | Terminal | `SmartTerminalWidget` | OS |
| 2 | Scanner | `ScanPanel` | Networks |
| 3 | Network Map | `NetworkMapWidget` | Networks |
| 4 | Vulns | `_build_vuln_widget()` | Networks |
| 5 | AI Chat | `AITerminalWidget` | ML |
| 6 | Voice | `_build_voice_widget()` | ML |
| 7 | Reports | `_build_report_widget()` | All |

---

## Key files — what to edit vs what to avoid

### Edit these

| File | Purpose |
|---|---|
| `ui/os_shell.py` | **Main OS shell** — top bar, desktop, taskbar, app window layout. Primary UI file. |
| `ui/dashboard/main_window.py` | Widget classes reused by os_shell: `DashboardPage`, `ScanPanel`, `NetworkMapWidget`, `AITerminalWidget`, `MiniAIRail`, `StatCard`, `SparklineWidget`, `LiveChartWidget`, `ActivityFeed`. Also has `SentinelMainWindow` (legacy, not launched). |
| `ui/styles/theme.py` | Loads colours from `config/theme.json`. All colour constants come from here. |
| `config/theme.json` | **The colour palette.** Change here, affects everything. |
| `ui/splash/owl_splash.py` | Boot splash screen with wall.png. Emits `clicked` signal to proceed. |
| `ui/login/login_window.py` | Password login with star-field animation. Emits `login_success`. |
| `core/brain/sentinel_brain.py` | AI brain singleton. `get_brain()` returns it. `.chat()`, `.speak()`, `.salutation`. |
| `core/brain/command_guardian.py` | AI command auto-correction for SmartTerminal. |
| `core/brain/task_journal.py` | Logs every terminal command. `.stats()`, `.generate_briefing()`. |
| `core/recon/manager.py` | Runs nmap scans. `.run(target, profile)` → dict of results. |
| `core/voice/stt_engine.py` | Speech-to-text. `.listen(timeout)` → str. |
| `core/voice/tts_engine.py` | Text-to-speech. |
| `core/security/auth.py` | Auth gate for login. `DEFAULT_LOGIN_VALIDATOR` accepts blank or "admin". |
| `pyproject.toml` | uv dependency manifest. Add packages here, not requirements.txt. |
| `shell.nix` | NixOS dev shell. Adds system libs (portaudio, Qt6, espeak, nmap, etc). |

### Avoid / legacy (don't import or depend on)

| Path | Reason |
|---|---|
| `ui/dashboard/main_window.py → SentinelMainWindow` | Legacy, replaced by `SentinelOSShell`. Still exists but not launched. |
| `ui/dashboard/live_dashboard.py` | Was PySide6 (fixed to PyQt6) but not used by OS shell. |
| `ui/pages/dashboard_page.py` | Stub that wraps live_dashboard. Not used. |
| `ui/pages/settings_page.py` | Stub. Not used. |
| `ui/layout/`, `ui/windows/`, `ui/sidebar.py`, `ui/topbar.py`, `ui/main_window.py` | Old unused layout attempts. Do not import. |
| `ui/widgets/` (most files) | Old widget versions. Superseded by classes in `main_window.py`. |
| `ui/components/sidebar.py`, `ui/components/topbar.py`, `ui/components/top_bar.py` | Unused. Two duplicate topbar files. |
| `ai/` (top-level) | Old AI module, superseded by `core/brain/`. |
| `dashboard/` (top-level) | Old dashboard module. Not used. |
| `apps/` | Remnant stubs (`ai_assistant.py`, `terminal.py`, `security_center.py`). Not imported anywhere. |
| `main.py.save` | Backup file. Ignore. |

---

## Colour palette (current)

Defined in `config/theme.json`, loaded by `ui/styles/theme.py`:

```
BG_DARK   #080c18   deep navy-black — main background
BG_CARD   #0d1425   card/panel surface
BG_PANEL  #0a1020   sidebar/topbar surface
ACCENT1   #00ff88   GREEN  — live data, AI status, primary actions
ACCENT2   #00d4ff   CYAN   — network features, secondary accents
ACCENT3   #a855f7   PURPLE — ML features, AI Chat, voice
TEXT_PRI  #e2e8f0   primary text
TEXT_SEC  #64748b   muted text, labels
RED       #ef4444   threats, errors, danger
ORANGE    #f97316   warnings, high severity
YELLOW    #facc15   caution, medium severity
```

In `os_shell.py` and `main_window.py` these are aliased as `_G`, `_C`, `_P`, `_R` etc. Use the aliases in those files.

---

## UI conventions

- **Object names drive QSS**: `setObjectName("card")`, `"card_cyan"`, `"card_purple"`, `"action_btn"`, `"ghost_btn"`, `"danger_btn"`, `"nav_btn"`, `"taskbar_btn"`, `"wm_close"`, `"wm_min"`, `"wm_max"`, `"section_title"`, `"stat_value"`, `"stat_label"`, `"status_pill"`, `"course_badge"`, `"course_badge_ml"`, `"course_badge_net"`.
- **Stylesheets** live at the top of `os_shell.py` (`OS_STYLESHEET`) and `main_window.py` (`STYLESHEET`). Both are large f-strings applied at the `QMainWindow` level.
- **No inline colour literals** — always use the theme constants.
- **No new top-level files** for small features — add methods or classes to `os_shell.py` or `main_window.py` depending on scope.
- **PyQt6 only** — not PySide6. One rogue PySide6 import was already fixed.
- **Threading**: long ops go in `QThread` subclass or `threading.Thread(daemon=True)`. Never block the UI thread.

---

## NixOS / dependency setup

```
shell.nix        → nix-shell provisions: python3.12, uv, Qt6, portaudio, espeak-ng,
                   alsa-utils, v4l-utils, nmap, gcc, pkg-config
pyproject.toml   → uv sync --no-install-project installs Python deps into .venv
```

`UV_PYTHON_DOWNLOADS=never` and `UV_PYTHON=$(which python3)` are set in shellHook so uv never downloads its own Python. If you add a new Python dep, add it to `pyproject.toml [project] dependencies`, not `requirements.txt`.

If a dep needs C headers (like pyaudio), the nix shell already provides portaudio dev headers. If you add something new that needs system libs, add the nix package to `shell.nix buildInputs`.

---

## Brain / AI integration

```python
from core.brain.sentinel_brain import get_brain
brain = get_brain()          # singleton, call anywhere
brain.chat("scan 192.168.1.1")   # → str response
brain.speak("Hello")             # TTS
brain.salutation                 # "Operator" or user's name
brain.auto_complete("nma")       # → ["nmap -sV", "nmap -A", ...]
```

`BrainWorker(QThread)` in `main_window.py` wraps `.chat()` for off-thread use. Reuse it.

---

## Scan / recon integration

```python
from core.recon.manager import ReconManager
result = ReconManager().run("192.168.1.0/24", "quick")
# result = {"tool_results": {"nmap": {"hosts": [...]}}, "duration_s": 12.3}
# host = {"ip": "...", "hostname": "...", "os": "...", "ports": [...], "state": "up"}
```

`ScanWorker(QThread)` in `main_window.py` wraps this. Reuse it. Profile names: `quick`, `full`, `web`, `stealth`, `recon`, `smb`.

---

## What was done (session summary)

1. **Deleted bloat**: `apps/calculator`, `apps/notepad`, `apps/text_editor`, `apps/file_manager`, `apps/system_monitor`, all stub `ui/pages/` files (`files_page`, `security_page`, `ai_page`, `network_page`, `terminal_page`), duplicate `login_window(1).py`, `live_dashboard.pyY`.

2. **Theme updated**: `config/theme.json` changed from black/red → cyberpunk navy+green palette.

3. **`ui/dashboard/main_window.py` rewritten**: Nav consolidated from 10 → 8 pages. New widgets: `SparklineWidget`, `LiveChartWidget`, `ActivityFeed`, `MiniAIRail`. `DashboardPage` rebuilt with chart + activity feed + quick-action buttons. `SentinelMainWindow` updated with course badges, live clock in topbar, right AI rail, better stylesheet.

4. **`ui/os_shell.py` created**: Full OS shell — `SentinelOSShell` (frameless, maximized), `DesktopArea` (QMdiArea + wallpaper), `AppWindow`/`AppTitleBar` (custom floating windows), `OSTopBar` (draggable, clock, stats, course badges, window controls), `OSTaskbar` (app launcher, quick scan).

5. **`main.py` updated**: `launch_gui()` now instantiates `SentinelOSShell` instead of `SentinelMainWindow`.

6. **`shell.nix` created**: NixOS dev shell with uv, Qt6, portaudio, espeak-ng, alsa-utils, v4l-utils, nmap. `UV_PYTHON_DOWNLOADS=never` prevents uv from pulling its own Python.

7. **`pyproject.toml` written**: All deps declared, `requires-python = ">=3.12,<3.13"`, `uv sync --no-install-project`.

---

## Known issues / tech debt

| Issue | Location | Notes |
|---|---|---|
| `ui/layout/`, `ui/windows/`, duplicate topbar files | Various | Dead code, safe to delete if cleaning up |
| `SentinelMainWindow` in `main_window.py` | `main_window.py:1461` | Legacy, not launched. Could be removed but `os_shell.py` imports widget classes from same file |
| `pyqtgraph` imported but not used in OS shell | — | Declared in pyproject.toml, imported in codebase scan — verify it's actually needed |
| `live_dashboard.py` | `ui/dashboard/` | Fixed PySide6→PyQt6 but not used by OS shell. Imported by `ui/pages/dashboard_page.py` which is also unused |
| Vulns page uses hardcoded demo CVEs | `os_shell.py:_build_vuln_widget` | Hook up to real scan results when scanner has run |
| Voice page animation is static `▁▂▃▄▅▆▇█` text | Voice widget | Real waveform widget would be more impressive |
| `AppWindow.title` property uses `findChild(QLabel)` | `os_shell.py:AppWindow` | Fragile — may return wrong label. Store title as `self._title_text` instead |
| Report generation uses bare `/tmp/` | `_build_report_widget` | Fine for demo, not for production |

---

## Do not

- Import from `ui/layout/`, `ui/windows/`, `ui/sidebar.py`, `ui/topbar.py`, `ui/main_window.py` (old, unused).
- Use PySide6. Everything is PyQt6.
- Block the UI thread with long operations.
- Add new pages/features as separate top-level modules. Keep new content widgets in `os_shell.py` (`_build_*_widget`) or `main_window.py`.
- Change `config/theme.json` colours without updating this file.
- Add `[build-system]` back to `pyproject.toml` — this is a flat script project, not a package.
- Run `uv sync` without `--no-install-project` (it will try to build the project as a package and fail).
