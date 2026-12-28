# FolioBridge — Developer Guide

![Zero-VRAM UKS Graph Memory — Film Noir](assets/arch_uks_noir.png)

This guide covers FolioBridge's internal architecture, zero-dependency engineering standards, UKS + FTS5 memory contracts, MCP `2025-11-25` integration rules, and contributor testing gates.

---

## 1. Architectural Philosophy

FolioBridge enforces five hard engineering constraints across all modules:

1. **Pure Python 3.11+ Stdlib Core (`dependencies = []`):** Zero supply-chain sprawl, instant startup, works in air-gapped environments.
2. **Engine vs. Workspace Isolation:** Public code lives under `src/foliobridge/`; all mutable user state lives inside `.foliobridge/` (`workspace.json`, `tasks.json`, `foliobridge.db`, `briefs/`, `logs/`).
3. **Atomic Persistence:** JSON writes use `tempfile.mkstemp` + `fsync` + `os.replace`; SQLite runs in `PRAGMA journal_mode=WAL` with `PRAGMA foreign_keys=ON`.
4. **Verifier-Gated UKS Integrity (Anti-Poisoning):** LLMs and MCP agents submit proposals (`uks_proposals`), never mutating active graph weights (`uks_edges`) directly.
5. **Fail-Closed Sixth-Law DLP:** Every user-supplied or agent-supplied field passes `foliobridge.dlp.assert_dlp_clean()` before persistence or outbound dispatch.

---

## 2. Package Map (`src/foliobridge/`)

| Module | Responsibility | Milestone |
| :--- | :--- | :---: |
| `config.py` | Cross-platform `WorkspaceConfig` resolver (`--workspace` → `$FOLIOBRIDGE_HOME` → `./.foliobridge` → `~/.foliobridge`) | M1 ✅ |
| `dlp.py` | Sixth-Law regex secret & cross-platform OS user-home path detector/redactor | M1 ✅ |
| `tasks.py` | Thread-safe atomic Kanban CRUD + configurable `WIP <= 3` Focus Guard + exit evidence | M1 ✅ |
| `memory.py` | Zero-VRAM SQLite WAL + FTS5 BM25 Playbook Memory, ChatML LoRA JSONL exporter, PM evaluator | M1 ✅ |
| `scanner.py` | Multi-repo auto-discovery (Git, LOC, test frameworks, `github/spec-kit` `.specify/`, demo init) | M1 ✅ |
| `hw_probe/` | Hardened cross-platform silicon & compute-tier profiler + `recommend_local_llm_tier()` | M1 ✅ |
| `council/` | Neutralized Meridian Conductor & Ariadne/Mercury/Athena specialist persona specs | M1 ✅ |
| `cli.py` | Unified `foliobridge` / `fb` CLI entrypoint | M1 ✅ |
| `uks.py` | Zero-VRAM Universal Knowledge Store graph (6 node types, 8 edge types, monotonic `requires_gate`) | M2 ✅ |
| `priority.py` | 5-factor priority engine integrating UKS critical-path force multipliers | M2 ✅ |
| `engines/` | 4-tier AI router (`grounded`, `llamacpp`, `ollama`, DLP/SSRF-hardened `remote`) | M3 ✅ |
| `preflight.py` | Deterministic snapshot, WIP guard, Sixth-Law DLP, and UKS gate preflight checker | M3 ✅ |
| `mcp_server.py` | Native Outbound MCP `2025-11-25` JSON-RPC 2.0 stdio server (12 tools) | M3 ✅ |
| `report.py` | Standalone Zero-CDN printable HTML Project Report & Status generator | M4 ✅ |
| `server.py` + `ui/` | Hardened loopback HTTP/SSE server + Zero-CDN Dual-Surface UI (`/` + `/overview/`) | M4 ✅ |

---

## 3. UKS + FTS5 Compounding Memory Contract (M2 Specification)

FolioBridge stores both Playbook Memory (`lessons`, `lessons_fts`, `briefings`) and the **Universal Knowledge Store (`uks_nodes`, `uks_edges`, `uks_proposals`)** in the same SQLite WAL database (`foliobridge.db`):

- **6 Node Types:** `project`, `task`, `gate`, `lesson`, `resource`, `milestone`.
- **8 Edge Types:** `is_a`, `part_of`, `depends_on`, `blocks`, `requires_gate`, `caused_outcome`, `uses_runtime`, `overrides`.
- **Monotonic Safety Rule:** When walking `is_a` / `part_of` ancestors up to 3 hops, any edge with `monotonic_safe = 1` (`requires_gate`, `dlp_forbids`) **cannot be weakened or suppressed** by a child `overrides` edge.
- **Deterministic Non-LLM Use:** `uks.effective_gates(project_id)`, `uks.critical_path_blockers(project_id)`, and `uks.hardware_envelope()` run in `< 5 ms` with `0 MB` VRAM and `0` LLM tokens.
- **Periodic Audit Feedback Loop (`Begin → Complete Milestones → Audit → Repeat Until Complete`):** Every FolioBridge milestone closes with a read-only pass of [`docs/AUDIT_PROTOCOL.md`](AUDIT_PROTOCOL.md). Confirmed audit verifiers are authorized deterministic writers to UKS (`requires_gate`, `caused_outcome`), while novel architectures (`NOV-*`) extract into an R&D Continuity Register rather than being discarded during refactoring.

---

## 4. Native MCP `2025-11-25` Integration Guide (M3 Specification)

![Native MCP Bridge — Film Noir](assets/mcp_bridge_noir.png)

When implementing or extending `mcp_server.py`:
- **Strict Stdio Isolation:** Never write logs or debug prints to `stdout` — `stdout` is strictly reserved for newline-delimited JSON-RPC 2.0 frames. Log diagnostics only to `stderr` or `.foliobridge/logs/`.
- **Error Contract:** Tool execution failures MUST return structured MCP tool results with `"isError": true` rather than crashing the stdio transport.
- **Proposal-Gated Writes:** Mutating MCP tools (`folio_propose_task`, `uks_propose_link`, `memory_record_lesson`) enforce Sixth-Law DLP and route unverified LLM suggestions through operator confirmation.

Ready-to-use client configs live in [`configs/mcp-clients/`](../configs/mcp-clients/).

---

## 5. Testing, Linting & Public Hygiene Gate

Run all verification checks before opening a PR:

```bash
# 1. Lint & style checks (zero errors required)
ruff check src tests

# 2. Full unit & integration test suite (including strict zero-leak hygiene gate)
PYTHONPATH=src pytest -v
```

### What `tests/test_public_hygiene.py` Enforces
- `pyproject.toml` has `dependencies = []` and `license = "Apache-2.0"`.
- Zero real secrets, tokens, or private keys anywhere in the repository.
- Zero hardcoded personal drive roots or raw OS user home paths.
- Zero legacy or internal personal identifiers.
