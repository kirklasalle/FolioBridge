# Changelog

All notable changes to **FolioBridge** are documented in this file.

## [0.1.0] - 2026-12-28 (Public Launch GA — Milestone 5 Complete)

### Highlights
- **First General Availability Public Release (`Apache-2.0`, `0` third-party pip dependencies, `0` external UI CDNs).**
- **20-Second Film Noir Launch Pitch Video (`docs/assets/foliobridge_pitch_20s_noir.mp4`):** 1280x720 30fps H.264 showcase with kinetic Noir HUD titles, smooth transitions across all core capabilities, and synthesized Film Noir ambient underscore.
- **Interactive Zero-CDN GitHub Pages Live Demo (`scripts/build_pages_demo.py`, `.github/workflows/pages.yml`):** Auto-generated from the real `foliobridge demo` engine with interactive priority filtering, transparent 5-factor bars, embedded 20s pitch video, copyable handoff prompts, and downloadable standalone HTML report at `https://kirklasalle.github.io/FolioBridge/`.
- **Illustrated GitHub Wiki & Discussions:** All 9 illustrated Film Noir Wiki guides synced live alongside active community Discussions.

### Mode 1 Full Agnostic Pre-Release Audit (`GO`) & Live Chrome Verification
- Verified **0** secrets, tokens, personal user home paths, personal drive roots, or legacy brand strings across the entire Git history (`git log --all -p`) and working tree.
- Verified **0** broken local markdown links across `README.md`, `docs/*.md`, and `wiki/*.md`, and **0** external CDN links across `src/foliobridge/ui/` and the generated Pages demo.
- Live headless Chrome E2E verification across `/`, `/overview/`, and `/api/report/html`: **0** console errors, **0** uncaught page errors, **0** failed requests, **0** external CDN requests, and real live screenshots captured into `docs/assets/screenshot_*.png`.
- `CORR-M5-01`: Fixed `ui/control.js` to read `source_id`/`relation`/`target_id` from nested `proposal.payload` in the UKS Quarantine panel (caught during live screenshot inspection).
- Strengthened `tests/test_public_hygiene.py` and `.github/workflows/ci.yml` to enforce Zero-CDN checks, `scripts/` linting, and static Pages build smoke tests on every push.

## [0.1.0-alpha.4] - 2026-12-28 (Milestone 4 — Zero-CDN Dual-Surface Web UI, Printable HTML Report & Launchers + Mode 3B Audit)

### Added
- **Hardened Loopback-Only HTTP/SSE Dual-Surface Server (`foliobridge.server`):**
  - Enforces **Loopback Sovereignty** (`127.0.0.1`, `localhost`, `::1` only; rejects `0.0.0.0` and LAN binds), strict **Zero-CDN CSP**, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, inline SVG `/favicon.ico`, and path-traversal isolation.
  - Complete local REST + live incremental SSE API (`/api/health`, `/api/overview`, `/api/tasks`, `/api/uks/*`, `/api/memory/*`, `/api/engines`, `/api/meridian/chat`, `/api/meridian/stream`, `/api/preflight`, `/api/hardware`, `/api/report/html`).
- **Zero-CDN Film Noir Dual-Surface Frontend (`src/foliobridge/ui/`):**
  - **`/` Control Center (`index.html`, `control.js`, `styles.css`):** 4-column WIP-guarded Kanban with exit-evidence completion modal, persistent Meridian Conductor rail with live SSE streaming & confirmable `Add task:` cards, Zero-VRAM UKS graph/gate inspector & pending proposal quarantine review, Playbook Memory FTS5 search & quarantined MCP lesson review + ChatML JSONL export, and 1-click Preflight & Hardware Envelope checks.
  - **`/overview/` Executive Overview (`overview.html`, `overview.js`):** Plain-English Executive Summary & Breakdown at the top, Priority Projects spotlight first, Zero-CDN pure-CSS 5-factor priority comparison chart, inherited UKS gates, numbered Suggested Next Steps, copyable Handoff Prompts for every repo, and 1-click Download / Open Printable HTML Report buttons.
- **Standalone Printable HTML Project Report Generator (`foliobridge.report`):** Self-contained Zero-CDN HTML5 document with `@media print` support, strict HTML escaping, priority projects on top, full portfolio breakdown, next steps, and copyable handoff prompts (`foliobridge report --out ...` and `GET /api/report/html?download=1`).
- **CLI & Cross-Platform Launchers:** Wired `foliobridge serve [--host --port --open --overview]` and `foliobridge report [--out]`, packaged `ui/*` & `council/*` in `pyproject.toml`, and added interactive launcher menus (`scripts/foliobridge-menu.bat` for Windows, `scripts/foliobridge-menu.sh` for macOS/Linux).

### Hardened (Closed-Loop Mode 3B Acute Surgical Audit)
- `SEC-M4-01`: Tightened loopback CSRF defense on `POST`/`PATCH`/`DELETE` to verify exact bound port on `Host` and `Origin` headers plus `Sec-Fetch-Site` (`same-origin` / `none`), preventing cross-port localhost attacks.
- `SEC-M4-02`: Synced verified UI exit evidence (`PATCH /api/tasks/<id>`) into Zero-VRAM UKS (`caused_outcome` + `part_of`) for full parity with MCP `folio_log_exit_evidence`, and hardened task-ID path segment checks.
- `SEC-M4-03`: Removed inline `onclick` handler from generated HTML reports, sanitized `prompt_id` slugs, and rejected chunked `Transfer-Encoding` on local JSON endpoints so `MAX_JSON_BODY_BYTES` cannot be bypassed.
- `CORR-M4-01`: Validated `agent` against `COUNCIL_AGENTS` on chat/stream routes and gracefully handled mid-stream `BrokenPipeError` / `ConnectionResetError` disconnects.
- `CORR-M4-02`: Normalized `\r\n` SSE framing and per-frame event resets in `ui/control.js`, plus Escape-key / backdrop dismissal on the exit-evidence modal.
- `CORR-M4-03`: Enabled dynamic `socket.AF_INET6` selection in `FolioBridgeHTTPServer` when binding `::1`.

## [0.1.0-alpha.3] - 2026-12-27 (Milestone 3 — 4-Tier AI Router, Preflight Gate & 12-Tool Native MCP Server + Mode 3B Audit)

### Added
- **Unified 4-Tier AI Engine Router (`foliobridge.engines`):**
  - Tier 0 (`grounded.py`): Instant, 0 MB VRAM deterministic Meridian briefing grounded in live portfolio metrics, inherited UKS gates, and FTS5 Playbook Memory, plus confirmable non-mutating `add task:` proposal cards.
  - Tier 1 (`llamacpp.py`): Loopback `llama-server` health/chat/SSE streaming with dynamic `.llama_api_key` auth bridge and zero-proxy bypass.
  - Tier 2 (`ollama.py`): Loopback Ollama `/api/tags`, `/api/ps`, SSE streaming, and `check_dual_vram_conflict()` guard for `<= 6 GB` GPUs.
  - Tier 3 (`remote.py`): BYOK OpenAI-compatible remote/cloud adapter enforcing HTTPS on public hosts and mandatory outbound Sixth-Law DLP + user-home redaction before any network call.
- **Deterministic Workspace Preflight (`foliobridge.preflight`):** Verifies `portfolio_snapshot.json` parity, `tasks.json` + WIP Focus Guard, Sixth-Law DLP cleanliness across snapshot/tasks/briefs, UKS & Playbook Memory readiness, and project-specific monotonic UKS gates & security alerts.
- **12-Tool Native Outbound MCP `2025-11-25` Stdio Server (`foliobridge.mcp_server`):** Pure-stdlib JSON-RPC 2.0 stdio transport exposing `folio_portfolio_summary`, `folio_get_next_prompt`, `folio_list_tasks`, `folio_propose_task`, `folio_log_exit_evidence`, `folio_run_preflight`, `folio_hardware_profile`, `uks_query_graph`, `uks_check_gates`, `uks_propose_link`, `memory_search_lessons`, and `memory_record_lesson`.
- **CLI & Quarantine Lifecycle:** Wired `foliobridge meridian`, `engines`, `preflight`, `mcp`, plus `memory --pending/--approve/--reject` operator review commands for quarantined MCP lessons.

### Hardened (Closed-Loop Mode 3B Acute Surgical Audit)
- `SEC-M3-01`: Blocked cloud IMDS/link-local/unspecified/IPv4-mapped IPv6 SSRF targets (`169.254.169.254`, `fe80::`, `0.0.0.0`) and installed `_NoRedirectHandler` on all HTTP openers to prevent HTTP 3xx HTTPS downgrade or SSRF pivot.
- `SEC-M3-02`: Removed `auto_approve` bypass from MCP `memory_record_lesson` so external agents always write into quarantine (`approved = 0`) pending explicit operator approval.
- `SEC-M3-03`: Added strict JSON-RPC parameter validation in `mcp_server.py` (rejecting non-dict `arguments` with `-32602`, rejecting `bool` / out-of-range integers for `max_hops` & `limit`, and blocking `status="done"` on `folio_propose_task` so completion requires `folio_log_exit_evidence`).
- `CORR-M3-01`: Refactored `stream_meridian_chat()` to emit incremental `token` events immediately as they arrive from live sockets rather than buffering whole responses.
- `CORR-M3-02`: Enforced minimum evidence length and linked verified task outcomes back to `project:<key>` via `part_of` edges in UKS.
- `CORR-M3-03`: Normalized `/models` health probe URLs when BYOK `base_url` ends with `/chat/completions`, and sanitized exception strings against API key or user-home leaks.
- `CORR-M3-04`: Applied `redact_user_home()` on conductor system prompts, fallback reasons, and MCP error frames, and extended preflight DLP scanning to `portfolio_snapshot.json`.
- `CORR-M3-05`: Made loopback HTTP openers lazy-initialized in `llamacpp.py` and `ollama.py` so CLI commands never eagerly initialize `ssl.SSLContext` at import time in minimal-env subprocesses.
- `CORR-M3-06`: Enabled `--workspace` on subcommands (`foliobridge mcp --workspace <path>` as well as `foliobridge --workspace <path> mcp`) for full parity with all 5 `configs/mcp-clients/*.json` templates.

## [0.1.0-alpha.2] - 2026-12-27 (Milestone 2 — Zero-VRAM UKS Graph & 5-Factor Priority + Mode 3B Audit)

### Added
- **Zero-VRAM SQLite WAL UKS Graph Engine (`foliobridge.uks`):** 6 node types (`project`, `task`, `gate`, `lesson`, `resource`, `milestone`), 8 typed weighted edges (`is_a`, `part_of`, `depends_on`, `blocks`, `requires_gate`, `caused_outcome`, `uses_runtime`, `overrides`), anti-poisoning verifier/operator write gate, `uks_proposals` quarantine queue, monotonic non-overridable safety-gate inheritance, confidence time-decay, `< 5 ms` 3-hop BFS traversal, and compact 40–100 token LLM subgraph formatting.
- **Transparent 5-Factor Priority & Critical-Path Scorer (`foliobridge.priority`):** Combines Impact, Finish-Line Proximity, UKS downstream Force Multiplier, Health, and Cleanliness/Blocker posture with customizable founder weights, plain-English explanations, and ready-to-paste Principal-Engineer handoff prompts.
- **CLI & Scanner Integration:** Added `foliobridge priority` and `foliobridge uks` (`stats`, `query`, `gates`, `propose`, `proposals`, `approve`, `reject`), automatic verifier UKS sync during `init` / `demo`, and realistic demo cross-project dependencies.

### Hardened (Closed-Loop Mode 3B Acute Surgical Audit)
- `CORR-M2-01`: Refactored `resolve_proposal()` into a single atomic SQLite transaction with conditional status update to eliminate TOCTOU races and partial writes.
- `CORR-M2-02`: Fixed idempotent `init_demo_workspace()` UKS edge count reporting via post-seed `uks_stats()`.
- `CORR-M2-03`: Extended `effective_gates()` override-blocking across all intermediate ancestors in `is_a`/`part_of` chains.
- `CORR-M2-04`: Converted `_connect()` in both `uks.py` and `memory.py` to deterministic `@contextmanager` closing SQLite handles in `finally:` to eliminate Windows `WinError 32` lingering file locks.
- `PERF-M2-01`: Consolidated `sync_workspace_to_uks()` and `query_graph()` into single-transaction / single-connection SQLite paths (500-node 3-hop median `< 2 ms`).
- `SEC-M2-01`: Routed generated handoff prompts through `redact_user_home()` for defense-in-depth DLP.

## [0.1.0-alpha.1] - 2026-12-27 (Milestone 1 — Core Extraction & Agnostic Scaffold)

### Added
- Apache-2.0 open-source repository foundation (`LICENSE`, `NOTICE`, `SECURITY.md`, `CONTRIBUTING.md`, `pyproject.toml` with `0` third-party dependencies).
- Workspace-agnostic `WorkspaceConfig` (`foliobridge.config`) supporting Windows, macOS, and Linux with zero hardcoded paths or fixed GPU assumptions.
- Sixth-Law DLP scanner & cross-platform user-home redactor (`foliobridge.dlp`).
- Atomic, WIP-guarded (`WIP <= 3` default) task engine (`foliobridge.tasks`).
- Zero-VRAM SQLite WAL + FTS5 BM25 Playbook Memory, ChatML LoRA JSONL exporter, and deterministic PM evaluator (`foliobridge.memory`).
- Generalized cross-platform hardware & compute-tier silicon profiler (`foliobridge.hw_probe`) with dynamic VRAM model-tier sizing (`CPU-only`, `4 GB`, `8 GB`, `12-16 GB`, `24 GB+`, Unified Memory).
- Multi-repo auto-discovery scanner (`foliobridge.scanner`) with git inspection, LOC/test counting, non-destructive brief generation, and `github/spec-kit` `.specify/` detection.
- Neutralized **Meridian** Executive PM Conductor & Specialist Council personas (`foliobridge.council`).
- 5-project synthetic demo portfolio (`demos/sample_portfolio/`) and unified CLI (`foliobridge demo`, `init`, `status`, `tasks`, `memory`, `probe`).
- Automated test suite including strict public-hygiene zero-leak verification (`tests/`).
- First-class **Periodic Audit Cycle** documentation (*Begin → Complete Milestones → Audit → Repeat Until Complete*): workspace-agnostic 3-Mode Audit Protocol (`docs/AUDIT_PROTOCOL.md`), dedicated Wiki page (`wiki/Periodic-Audit-Cycle.md`), Film Noir Audit Cycle illustration, and closed-loop integration across README, PRD, User Guide, and Developer Guide.
