# 60-Second Quickstart

![Control Center Live Screenshot](assets/screenshot_control_center.png)

This guide walks you from a fresh terminal to a running FolioBridge Control Center in **under 60 seconds** — with zero Docker, zero cloud sign-ups, and zero `pip install` dependencies.

---

## Prerequisites

- **Python 3.11 or newer** on Windows, macOS, or Linux.
  - Check your version in a terminal: `python --version` (Windows) or `python3 --version` (macOS/Linux).
- **Git** (optional, recommended so FolioBridge can read branch names and commit counts from your repos).
- **Any modern web browser** (Chrome, Edge, Firefox, Safari) to view the local dashboard on `http://127.0.0.1:8765/`.

---

## Part 1: Try the Instant 5-Project Demo (Zero Risk to Your Files)

The fastest way to learn FolioBridge is the built-in 5-project synthetic demo (`AtlasAPI`, `PulseCLI`, `OrbitSDK`, `SynthLab`, and `BeaconDocs`). It creates a self-contained `.foliobridge-demo/` folder in under 2 seconds and never touches any other folder on your computer.

### Option A — Windows PowerShell
```powershell
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge

# 1. Create the 5-project demo portfolio (< 2 seconds)
$env:PYTHONPATH = "src"
python -B -m foliobridge demo

# 2. Launch the local Control Center & open your browser automatically
python -B -m foliobridge serve --open
```

### Option B — Windows Interactive Menu (Zero Typing!)
After cloning the repo, double-click **`scripts\foliobridge-menu.bat`** (or run it from Command Prompt):
1. Press **`1`** to initialize the 5-repo demo portfolio.
2. Press **`4`** to launch the Control Center (`http://127.0.0.1:8765/`) in your browser.
3. Press **`5`** to open the Executive Overview (`http://127.0.0.1:8765/overview/`).
4. Press **`6`** to export a standalone printable HTML Project Report.

### Option C — macOS / Linux Terminal
```bash
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge

# 1. Create the 5-project demo portfolio (< 2 seconds)
PYTHONPATH=src python3 -m foliobridge demo

# 2. Launch the local Control Center & open your browser automatically
PYTHONPATH=src python3 -m foliobridge serve --open
```
*(Or run the interactive terminal menu with `bash scripts/foliobridge-menu.sh`!)*

### Optional: Install the `foliobridge` / `fb` Short Command
If you want to run `foliobridge` (or short alias `fb`) from any folder without setting `PYTHONPATH=src`:
```bash
pip install --no-build-isolation -e .
```
Because `pyproject.toml` has `dependencies = []`, this installs **zero** external packages — it only links the `foliobridge` and `fb` commands to your local checkout.

---

## Part 2: Connect Your Own Real Projects (`foliobridge init`)

Once you've clicked around the demo and want FolioBridge watching your real code folder (for example, `~/code` or `D:\MyApps`):

```bash
# Replace /path/to/your/projects with the folder that holds your repos
foliobridge init /path/to/your/projects --name "My Studio" --operator "Alex" --wip-limit 3
```

### What `foliobridge init` Does (and Does NOT Do)
- **Strictly read-only on your source repos:** It never edits, commits, or touches any file inside your projects.
- **Auto-discovers every repo:** Automatically skips clutter (`node_modules`, `.venv`, `venv`, `__pycache__`, `dist`, `build`, `target`, `.git`).
- **Measures real ground truth:** Counts code files, lines of code (LOC), test files, test frameworks (`pytest`, `vitest`, `jest`, `mocha`, `playwright`, `cargo-test`, `go-test`), GitHub Actions CI workflows, Git branch/commit counts, and `github/spec-kit` `.specify/` folders.
- **Writes all state into ONE private folder:** Creates `<projects_dir>/.foliobridge/` containing:
  - `workspace.json` — Your workspace name, WIP limit, ports, and customizable priority weights.
  - `portfolio_snapshot.json` — Sanitized metrics across all discovered projects.
  - `tasks.json` — Your atomic WIP-guarded Kanban tasks.
  - `foliobridge.db` — Zero-VRAM SQLite WAL database holding both **UKS Graph** and **FTS5 Playbook Memory**.
  - `briefs/<Project>.md` — Starter Markdown executive briefs (never overwrites briefs you've already edited!).

### Launching FolioBridge on Your Real Workspace
```bash
# Point directly to your projects folder (FolioBridge auto-detects .foliobridge inside it)
foliobridge serve --workspace /path/to/your/projects --open
```

> **Tip:** Set `FOLIOBRIDGE_HOME=/path/to/your/projects/.foliobridge` in your shell profile so you never even need to pass `--workspace`!

---

## Part 3: Your First 5 Minutes Checklist

Once `http://127.0.0.1:8765/` opens in your browser, try these five quick moves:

1. **Check your WIP Focus Guard:** Look at the top badge (`WIP 2/3`). Try adding a 4th `in_progress` task to see Meridian protect your focus.
2. **Ask Meridian a question:** Click the **`Top Priority`** or **`Propose Audit Task`** chip on the right rail and watch the live SSE response stream in — then click **`Confirm & Add Task`** to add Meridian's proposed task straight to your board.
3. **Inspect Zero-VRAM UKS Safety Gates:** Click the **`Zero-VRAM UKS & Gates`** tab to see inherited release rules that AI agents are forbidden from weakening.
4. **Open the Executive Overview:** Click **`Executive Overview`** in the top bar (`/overview/`) to see Priority Projects on top, transparent 5-factor bars, and copyable handoff prompts.
5. **Generate a Printable HTML Report:** Click **`Download HTML Report`** to save a self-contained `.html` status document you can print, archive, or share offline.

---

## Quick Troubleshooting

| Symptom | Cause | Easy Fix |
| :--- | :--- | :--- |
| `No module named foliobridge` | `PYTHONPATH=src` wasn't set and package isn't editable-installed | Run `PYTHONPATH=src python -m foliobridge ...` (PowerShell: `$env:PYTHONPATH="src"`) or run `pip install --no-build-isolation -e .` |
| `Address already in use` on port `8765` | Another local server is using port `8765` | Pick another loopback port: `foliobridge serve --port 8766 --open` |
| `foliobridge status` shows empty portfolio | You haven't run `demo` or `init` in this folder yet | Run `foliobridge demo` or pass `--workspace /path/to/.foliobridge` |
| PowerShell says `python` is not recognized | Python isn't on `PATH` | Set `$env:FOLIOBRIDGE_PYTHON = "C:\Path\To\python.exe"` or install Python 3.11+ with *"Add Python to PATH"* checked |

**Next Step:** Explore every button and panel in the **[Control Center & Kanban Guide](Control-Center-and-Kanban-Guide)** →
