# CLI & Interactive Launcher Reference

Prefer clicking a numbered menu or driving everything from your terminal? This page lists every `foliobridge` / `fb` command, interactive launcher menu, and environment variable in one scannable cheat sheet.

---

## 1. Interactive Menu Launchers (Zero Memorization)

FolioBridge includes turnkey terminal menus for Windows, macOS, and Linux inside `scripts/`:

- **Windows:** Double-click **`scripts\foliobridge-menu.bat`** (or run `scripts\foliobridge-menu.bat` in PowerShell/CMD).
- **macOS / Linux:** Run **`bash scripts/foliobridge-menu.sh`**.

Both menus give you one-keypress access to:
- **`[1]`** Initialize 5-Repo Demo Portfolio (`< 2s`)
- **`[2]`** Check 4-Tier AI Engines (`Grounded` / `llama.cpp` / `Ollama` / `BYOK`)
- **`[3]`** Run Deterministic Preflight & Sixth-Law DLP Gate
- **`[4]`** Launch Control Center (`http://127.0.0.1:8765/`) + Open Browser
- **`[5]`** Launch Executive Overview (`http://127.0.0.1:8765/overview/`) + Open Browser
- **`[6]`** Generate Standalone Printable HTML Project Report
- **`[7]`** Probe Host Silicon & Safe Local LLM Tier (`--markdown`)
- **`[8]`** Start Native MCP `2025-11-25` Stdio Server

---

## 2. Complete Command Cheat Sheet

> **Global Tip:** You can pass `--workspace /path/to/projects` either **before** or **after** any subcommand (e.g., `foliobridge --workspace ./my-code status` OR `foliobridge status --workspace ./my-code`).

### Setup & Discovery
```bash
foliobridge --version
foliobridge demo [--dir ./.foliobridge-demo] [--force]
foliobridge init <projects_dir> [--name "My Studio"] [--operator "Alex"] [--wip-limit 3]
foliobridge status
```

### Web UI & Printable HTML Reports
```bash
# Start hardened loopback server & open Control Center (/)
foliobridge serve [--host 127.0.0.1] [--port 8765] [--open]

# Start server & open Executive Overview (/overview/) directly
foliobridge serve --open --overview

# Export self-contained printable HTML Project Report & Status
foliobridge report --out FolioBridge_Project_Report.html
```

### WIP-Guarded Kanban Tasks
```bash
foliobridge tasks [--status queued|in_progress|blocked|done] [--project AtlasAPI]
foliobridge tasks --add "Write integration tests" --project AtlasAPI --quadrant do_now
```

### Transparent 5-Factor Prioritization
```bash
foliobridge priority [--tier all|priority|core|rd|merged]
foliobridge priority --project AtlasAPI
```

### Zero-VRAM UKS Graph & Quarantine
```bash
foliobridge uks stats
foliobridge uks query project:AtlasAPI [--hops 2] [--relation depends_on]
foliobridge uks gates AtlasAPI
foliobridge uks propose project:PulseCLI depends_on project:AtlasAPI --rationale "Shared REST schema"
foliobridge uks proposals [--status pending|approved|rejected|all]
foliobridge uks approve <proposal_id>
foliobridge uks reject <proposal_id>
```

### Playbook Memory (SQLite FTS5) & Quarantine
```bash
foliobridge memory
foliobridge memory --add "Always verify exit evidence before closing milestones." --category delivery --project AtlasAPI
foliobridge memory --search "exit evidence" [--project AtlasAPI]
foliobridge memory --pending
foliobridge memory --approve <lesson_id>
foliobridge memory --reject <lesson_id>
foliobridge memory --export
```

### 4-Tier AI Router, Meridian, Preflight, Hardware & MCP
```bash
foliobridge engines
foliobridge meridian "What should I finish first?" [--agent meridian|ariadne|mercury|athena] [--mode auto|grounded|llamacpp|ollama|remote] [--model <name>] [--project AtlasAPI] [--save-briefing]
foliobridge preflight [--project AtlasAPI]
foliobridge probe [--markdown]
foliobridge mcp [--workspace /path/to/projects]
```

---

## 3. Environment Variables

| Variable | Purpose |
| :--- | :--- |
| `FOLIOBRIDGE_HOME` | Default path to your `.foliobridge` workspace directory (avoids repeating `--workspace`) |
| `FOLIOBRIDGE_PYTHON` | Custom Python 3.11+ binary path for `scripts/foliobridge-menu.{bat,sh}` |
| `FOLIOBRIDGE_PORT` | Default port for `scripts/foliobridge-menu.sh` (default `8765`) |
| `FOLIOBRIDGE_LLAMA_API_KEY` | Loopback bearer key for Tier-1 `llama.cpp` (fallback: `PM_LLAMA_API_KEY` or `.foliobridge/.llama_api_key`) |
| `FOLIOBRIDGE_REMOTE_URL` | Tier-3 BYOK OpenAI-compatible `https://` base URL (fallback: `PM_REMOTE_LLM_URL`) |
| `FOLIOBRIDGE_REMOTE_PROVIDER` | Display name for Tier-3 BYOK provider |
| `FOLIOBRIDGE_REMOTE_MODEL` | Model name for Tier-3 BYOK requests |
| `FOLIOBRIDGE_REMOTE_API_KEY` | Bearer key for Tier-3 BYOK requests (fallback: `PM_REMOTE_LLM_API_KEY`) |

**Next Step:** See how FolioBridge is built under the hood in **[Architecture & Design](Architecture-and-Design)** →
