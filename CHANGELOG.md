# Changelog

All notable changes to **FolioBridge** are documented in this file.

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
