# Architecture & Design

![Zero-VRAM UKS Graph Memory — Film Noir](assets/arch_uks_noir.png)

FolioBridge is engineered around a strict indie-craft standard: **zero supply-chain bloat, rock-solid local persistence, and crystal-clear separation between public code and private user state.**

---

## 1. Five Non-Negotiable Engineering Constraints

1. **Zero Core Runtime Dependencies (`dependencies = []`):** Built exclusively on Python 3.11+ standard library (`sqlite3`, `http.server`, `json`, `urllib`, `re`, `pathlib`, `threading`, `tempfile`, `subprocess`, `html`). Runs cleanly in air-gapped environments and starts in milliseconds.
2. **Zero External UI CDNs:** Every HTML page, CSS stylesheet, SVG favicon, priority chart, and interactive JS client (`src/foliobridge/ui/`) is 100% self-contained. Zero Google Fonts, zero Chart.js CDN, zero third-party analytics.
3. **Hard Engine-vs-Workspace Isolation:**
   - **Public Engine Code (`src/foliobridge/`):** Stateless, workspace-agnostic Python package with zero hardcoded drive letters, personal usernames, or fixed GPU assumptions.
   - **Private User Data (`.foliobridge/`):** Gitignored local folder holding `workspace.json`, `portfolio_snapshot.json`, `tasks.json`, `foliobridge.db`, `briefs/`, `logs/`, `.llama_api_key`, and optional `remote_llm.json`.
4. **Atomic Persistence Everywhere:**
   - JSON task writes use `tempfile.mkstemp()` + `flush()` + `os.fsync()` + `os.replace()` under a module lock so power loss or crashes never corrupt `tasks.json`.
   - SQLite runs in `PRAGMA journal_mode=WAL` with `PRAGMA foreign_keys=ON` and deterministic `@contextmanager` connection closing (`finally: conn.close()`), preventing lingering Windows file handle locks (`WinError 32`).
5. **Verifier-Gated Anti-Poisoning:** LLMs and external MCP agents propose changes to quarantine queues (`uks_proposals` and `lessons.approved = 0`); only deterministic verifiers and explicit human operator approvals commit active graph facts and approved lessons.

---

## 2. Package Map (`src/foliobridge/`)

| Module | Responsibility |
| :--- | :--- |
| `config.py` | Cross-platform `WorkspaceConfig` resolver (`--workspace` → `$FOLIOBRIDGE_HOME` → `./.foliobridge` → `~/.foliobridge`) |
| `dlp.py` | Sixth-Law regex secret detector & cross-platform OS user-home redactor (`check_dlp`, `assert_dlp_clean`, `redact_user_home`) |
| `tasks.py` | Thread-safe atomic Kanban CRUD, configurable `WIP <= 3` Focus Guard, Eisenhower quadrants & exit evidence |
| `memory.py` | SQLite WAL + FTS5 BM25 Playbook Memory, MCP quarantine approval lifecycle, ChatML LoRA exporter & PM evaluator |
| `uks.py` | Zero-VRAM Universal Knowledge Store graph (6 node types, 8 weighted edges, monotonic `requires_gate`, `< 5 ms` 3-hop BFS) |
| `priority.py` | Transparent 5-factor priority scorer combining UKS downstream Force Multiplier & Principal-Engineer handoff prompt generator |
| `scanner.py` | Read-only multi-repo auto-discovery (Git, LOC, test frameworks, CI, `github/spec-kit` `.specify/`, 5-repo demo init) |
| `hw_probe/` | Cross-platform host silicon probe (`cpu`, `gpu`, `memory`, `storage`, `runtimes`, `compute_advisor`, `redaction`) |
| `council/` | Neutralized Meridian Conductor & Ariadne / Mercury / Athena persona constitutions |
| `engines/` | Pluggable 4-tier AI router (`grounded.py`, `llamacpp.py`, `ollama.py`, `remote.py`) with true incremental SSE streaming |
| `preflight.py` | Deterministic workspace & project gate checker (snapshot, WIP, Sixth-Law DLP, UKS, alerts) |
| `mcp_server.py` | Pure-stdlib native MCP `2025-11-25` JSON-RPC 2.0 stdio server exposing 12 tools |
| `report.py` | Self-contained Zero-CDN printable HTML5 Project Report & Status generator |
| `server.py` + `ui/` | Loopback-hardened multi-threaded HTTP/SSE server & Film Noir Dual-Surface Web UI (`/` + `/overview/`) |
| `cli.py` | Unified `foliobridge` / `fb` CLI entrypoint wiring every workflow |

---

## 3. Running Tests & Contributing

We welcome clean, zero-dependency contributions! Before opening a PR, run the full local verification suite:

```bash
# 1. Lint Python across src, tests, and scripts (0 errors required)
ruff check src tests scripts

# 2. Syntax-check frontend JavaScript (0 errors required)
node --check src/foliobridge/ui/control.js
node --check src/foliobridge/ui/overview.js

# 3. Run full unit, integration, MCP stdio, HTTP/SSE & public-hygiene test suite
PYTHONPATH=src pytest -v
```

**Next Step:** Review the complete local threat model and privacy guarantees in **[Security & Sixth-Law DLP](Security-and-Sixth-Law-DLP)** →
