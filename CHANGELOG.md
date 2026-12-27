# Changelog

All notable changes to **FolioBridge** are documented in this file.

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
