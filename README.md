<p align="center">
  <img src="docs/assets/banner_noir.png" alt="FolioBridge Film Noir Hero Banner" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/License-Apache--2.0-10b981?style=flat-square"></a>
  <img alt="Python 3.11+ Stdlib" src="https://img.shields.io/badge/Python-3.11%2B%20%C2%B7%200%20pip%20deps-6366f1?style=flat-square">
  <img alt="Zero-VRAM UKS" src="https://img.shields.io/badge/Memory-Zero--VRAM%20UKS%20%2B%20FTS5-06b6d4?style=flat-square">
  <img alt="MCP 2025-11-25" src="https://img.shields.io/badge/MCP-2025--11--25%20Native-8b5cf6?style=flat-square">
  <img alt="Release v0.1.0-alpha.1" src="https://img.shields.io/badge/Release-v0.1.0--alpha.1-f59e0b?style=flat-square">
</p>

# FolioBridge

**Local-First AI Project Manager & Portfolio Control Center — Zero-VRAM UKS Graph Memory, WIP-Guarded Kanban, Native MCP Server, and Plain-English Prompt Reports.**

> **Zero pip dependencies.** Pure Python 3.11+ standard library core. Zero Docker containers. Zero external UI CDNs. Runs on any laptop or 4 GB+ GPU — offline, private, and grounded in real repository evidence.

---

## Live Film Noir Architecture Showcase

<p align="center">
  <img src="docs/assets/anim_foliobridge_noir.gif" alt="FolioBridge Noir Animated Architecture Overview" width="92%">
</p>

| Meridian Control Center (`WIP <= 3`) | Zero-VRAM UKS Graph Memory |
| :---: | :---: |
| ![Meridian Control Center — Noir](docs/assets/control_center_noir.png) | ![Zero-VRAM UKS Graph Memory — Noir](docs/assets/arch_uks_noir.png) |
| *Daily local cockpit protecting focus, verifying Done evidence, and streaming live guidance.* | *Typed weighted graph + monotonic safety gates + anti-poisoning verifier writes at 0 MB VRAM.* |

| Native MCP `2025-11-25` Bridge | Hardware-Aware Silicon Budgeting |
| :---: | :---: |
| ![Native MCP Bridge — Noir](docs/assets/mcp_bridge_noir.png) | ![Hardware-Aware Local AI — Noir](docs/assets/hardware_silicon_noir.png) |
| *Expose portfolio priorities, gates, and memory directly to Claude Code, Cursor, Antigravity & Windsurf.* | *Auto-profiles CPU, RAM, and GPU (4 GB–24 GB+) to size safe local `llama.cpp` / Ollama / Cloud tiers.* |

---

## Why FolioBridge?

Modern founders, indie studios, and staff engineers don't manage one repo in isolation — they orchestrate **5 to 50+ repositories alongside AI coding agents**.

- **Grounded in Code Truth:** Auto-discovers repositories, LOC, test suites (`pytest`, `jest`, `vitest`, `cargo`, `go`), git health, and `github/spec-kit` `.specify/` specs without manual boilerplate.
- **Meridian — Executive PM Conductor ("Personality for Prosperity"):** Separates hard, unvarnished engineering truth from constructive coaching, enforces `WIP <= 3` active tracks, and never mutates state silently.
- **Compounding Zero-VRAM Memory:** Combines **SQLite + FTS5 BM25 Playbook Memory** (with ChatML LoRA JSONL export) and a **Verifier-Gated UKS (Universal Knowledge Store)** graph that serves both non-LLM processes and LLMs in `< 5 ms`.
- **Sixth-Law DLP & Loopback Sovereignty:** Fail-closed scanning blocks private keys, API tokens, JWTs, and raw OS user home paths across every stored brief, task, lesson, and report.

---

## 60-Second Quickstart

```bash
# 1. Clone FolioBridge (zero pip installs required!)
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge

# 2. Launch the bundled 5-project demo portfolio (< 2 seconds)
PYTHONPATH=src python -m foliobridge demo

# 3. Or initialize on your own multi-repo projects folder
PYTHONPATH=src python -m foliobridge init /path/to/your/projects

# 4. Inspect portfolio status, WIP tasks, Playbook Memory, or host silicon
PYTHONPATH=src python -m foliobridge status
PYTHONPATH=src python -m foliobridge tasks
PYTHONPATH=src python -m foliobridge memory --search "WIP"
PYTHONPATH=src python -m foliobridge probe --markdown
```

*(Windows PowerShell: `$env:PYTHONPATH="src"; python -B -m foliobridge demo` — or install CLI shims with `pip install --no-build-isolation -e .`)*

---

## Documentation & Illustrated Wiki Suite

| Resource | Description |
| :--- | :--- |
| **[Product Requirements Document (PRD)](docs/PRD.md)** | Executive vision, personas, market positioning, functional gates, and `v0.1` → `v0.2` roadmap. |
| **[User Guide](docs/USER_GUIDE.md)** | 60-second setup, `demo` vs. `init`, WIP mastery, Playbook Memory, prioritization thinking, and safety. |
| **[Developer Guide](docs/DEVELOPER_GUIDE.md)** | Zero-dep architecture, UKS DDL & anti-poisoning contract, MCP `2025-11-25` stdio guide, and CI gates. |
| **[Illustrated Wiki (`wiki/Home.md`)](wiki/Home.md)** | 8-page deep-dive Film Noir Wiki covering Quickstart, UKS, MCP, Hardware AI, Meridian, and Security. |
| **[MCP Client Configs](configs/mcp-clients/)** | 1-click JSON configs for Claude Code, Claude Desktop, Cursor, Windsurf, and Antigravity. |
| **[Security Policy](SECURITY.md)** | Loopback-only threat model, Sixth-Law DLP guarantees, and responsible disclosure. |
| **[Changelog](CHANGELOG.md)** | Detailed release notes and milestone progress. |

---

## Roadmap (`v0.1.0`)

- [x] **Milestone 1 (`v0.1.0-alpha.1`):** Apache-2.0 clean scaffold, zero-dep core (`config`, `dlp`, `tasks`, `memory`, `hw_probe`, `scanner`, `council`), 5-repo demo portfolio, CLI, CI matrix, Film Noir visual suite, PRD/Guides/Wiki, and strict public hygiene tests.
- [ ] **Milestone 2 (`v0.1.0-alpha.2`):** Zero-VRAM SQLite UKS Graph Engine (`uks_nodes`, `uks_edges`, `uks_proposals`, monotonic `requires_gate`) + 5-factor critical-path priority engine.
- [ ] **Milestone 3 (`v0.1.0-beta.1`):** 4-tier AI Router (Grounded, `llama.cpp`, Ollama, DLP-scrubbed BYOK Cloud) + 11-tool Native Outbound MCP `2025-11-25` Stdio Server.
- [ ] **Milestone 4 (`v0.1.0-rc.1`):** Unified Zero-CDN Dual-Surface Web UI (`/` Control Center + `/overview/` Executive Summary & Standalone HTML Prompt Report).
- [ ] **Milestone 5 (`v0.1.0` GA):** 20-second Film Noir pitch clip, live GitHub Pages interactive demo, and public tagged release with SHA-256 checksums.

---

## Security & License

![Sixth-Law DLP & Loopback Sovereignty — Noir](docs/assets/security_dlp_noir.png)

Licensed under the **Apache License, Version 2.0** — see [LICENSE](LICENSE) and [NOTICE](NOTICE).  
*Created by Kirk LaSalle.*
