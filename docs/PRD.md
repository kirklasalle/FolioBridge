# FolioBridge — Product Requirements Document (PRD)

> **Product:** FolioBridge (`kirklasalle/FolioBridge`)  
> **Built-In Executive PM Conductor:** Meridian (Dual-Plane "Personality for Prosperity")  
> **License:** Apache License 2.0  
> **Version:** `0.1.0`  
> **Principal Author:** Kirk LaSalle

![FolioBridge Noir Hero Banner](assets/banner_noir.png)

---

## 1. Executive Vision & Problem Statement

Modern software builders — solo founders, indie studios, and AI-augmented engineering leads — no longer work inside a single repository. They orchestrate **5 to 50+ active repositories alongside multiple AI coding agents** (Claude Code, Cursor, Antigravity, Windsurf, local `llama.cpp`, and Ollama).

Today's tooling leaves a glaring structural gap:
- **Heavy Cloud PM Trackers** (Jira, Linear, Plane, Huly) require cloud lock-in or multi-GB Docker stacks, remain blind to local code/tests/hardware truth, and reward checkbox theater over verifiable shipping.
- **Single-Repo Agent Utilities** (task checklists, chat memory shims) help inside one repo but offer zero executive multi-repo prioritization, zero plain-English stakeholder reporting, zero hardware-aware local LLM budgeting, and zero verifier-gated graph memory.

**FolioBridge bridges that divide:** a **zero-dependency, local-first AI Portfolio Control Center** that reads ground truth directly from your repositories, compounds approved lessons via **Zero-VRAM UKS Graph Memory + SQLite FTS5**, enforces solo-founder focus (`WIP <= 3`), exports **plain-English HTML Status Reports with copyable next-session AI prompts**, and exposes a native **MCP `2025-11-25` server** to every external coding agent.

---

## 2. Target Personas

| Persona | Primary Pain | FolioBridge Value Proposition |
| :--- | :--- | :--- |
| **Solo Founder / Multi-Repo Builder** | Context-switching across 10–30 projects; starting 8 things and finishing 0; losing architectural lessons between AI sessions. | Enforces `WIP <= 3` Focus Guard, ranks Priority Projects transparently, and generates ready-to-paste AI handoff prompts grounded in live repo metrics. |
| **AI-Native Staff Engineer** | Coding agents suffer context rot across long sessions and violate hardware/security rules when ungrounded. | Native `foliobridge mcp` server delivers verified tasks, inherited UKS safety gates, and FTS5 lessons directly to Claude Code / Cursor / Antigravity in `< 5 ms`. |
| **Privacy-First / Air-Gapped Team Lead** | Cannot ship proprietary code metadata or tokens to third-party SaaS PM clouds; runs modest 4–16 GB local hardware. | Runs 100% locally on `127.0.0.1` with `0` pip dependencies, `0` external UI CDNs, Sixth-Law DLP blocking, and hardware-sized local LLM caps. |

---

## 3. Core Product Principles (Non-Negotiable)

1. **60-Second Time-to-Value:** `foliobridge demo` runs in `< 2s` on a 5-repo synthetic portfolio; `foliobridge init <folder>` auto-discovers any real workspace with zero manual YAML boilerplate.
2. **Zero Core Runtime Bloat:** Pure Python 3.11+ standard library (`dependencies = []`), zero Docker containers, zero external frontend CDNs.
3. **Dual-Plane Prosperity Invariant (Meridian):**
   - *Plane 1 (Immutable Truth):* Exact test counts, commit SHAs, WIP counts, security alerts, and hardware ceilings — zero sugarcoating.
   - *Plane 2 (Prosperity Voice):* Celebrates real momentum, reframes blockers into leverage, protects `WIP <= 3`, and closes with 1–3 high-ROI next moves.
4. **Anti-Poisoning Compounding Memory (Zero-VRAM UKS + FTS5):**
   - Deterministic verifiers (`scanner`, `hw_probe`, `preflight`, `git`, test runs) and explicit operator approvals are the **only** writers to active UKS graph edges and approved lessons.
   - LLMs and external MCP agents submit proposals — never silent state mutations.
5. **Sixth-Law Security & Privacy by Default:** Loopback-only HTTP binding (`127.0.0.1`), `HttpOnly; SameSite=Strict` cookies, strict `Host`/`Origin` CSRF checks, zero `innerHTML`, fail-closed DLP blocking secrets and OS user-home paths.

---

## 4. Functional Requirements (`v0.1.0`)

### 4.1 Workspace Auto-Discovery & Demo Mode (`M1` — Complete)
- `foliobridge demo`: initializes a 5-repo synthetic portfolio (`AtlasAPI`, `PulseCLI`, `OrbitSDK`, `SynthLab`, `BeaconDocs`), 5 tasks (`WIP 2/3`), 4 Playbook lessons, and 5 briefs in `< 2s`.
- `foliobridge init <dir>`: discovers git & project folders, counts LOC & test files, detects `pytest`/`vitest`/`jest`/`cargo`/`go` and `github/spec-kit` `.specify/` directories, and generates non-destructive starter briefs.

### 4.2 Atomic WIP-Guarded Kanban & Exit Evidence (`M1` — Complete)
- Supports `queued`, `in_progress`, `blocked`, `done` statuses + Eisenhower quadrants (`do_now`, `schedule`, `delegate`, `park`).
- Enforces configurable `wip_limit` (default `3`), raising a Focus Guard block unless explicitly overridden (`force_wip=True`).
- Captures verifiable exit evidence (commit SHA, passing test output, shipped artifact) on completion.

### 4.3 Zero-VRAM Compounding Memory: SQLite FTS5 + UKS Graph (`M1` + `M2`)
- **FTS5 Playbook Memory (`M1` Complete):** BM25 search (`LIKE` fallback), DLP gate, ChatML JSONL LoRA exporter (50-lesson readiness tracker), and deterministic PM response evaluator.
- **Zero-VRAM UKS Graph (`M2`):** 6 node types (`project`, `task`, `gate`, `lesson`, `resource`, `milestone`) + 8 weighted edge types (`is_a`, `part_of`, `depends_on`, `blocks`, `requires_gate`, `caused_outcome`, `uses_runtime`, `overrides`), monotonic non-overridable safety gates, `uks_proposals` quarantine queue, `< 5 ms` 3-hop traversal.

### 4.4 Hardware-Aware Local & Remote AI Router (`M1` Probe Complete + `M3` Router)
- Cross-platform `foliobridge probe` computes safe VRAM/RAM ceilings and recommends quantized model tiers from CPU-only through 24 GB+ GPUs.
- 4 pluggable inference tiers: **Grounded Deterministic (0 MB VRAM)**, **Local `llama.cpp`** (dynamic VRAM cap + owner-ACL keyfile), **Local Ollama** (auto-detected + dual-VRAM warning), and **BYOK Cloud / Remote** (DLP-scrubbed outbound requests).

### 4.5 Native Outbound MCP `2025-11-25` Server (`M3`)
- Pure-stdlib JSON-RPC 2.0 stdio server (`foliobridge mcp`) exposing 11 read & proposal-gated tools for Claude Code, Cursor, Antigravity, Windsurf, and Claude Desktop.

### 4.6 Unified Dual-Surface Zero-CDN Web Application (`M4`)
- **`/` Control Center:** Live silicon strip, 4-column WIP-guarded Kanban, UKS Graph & Proposals drawer, Playbook Memory + LoRA export, Engineering Ops, Atomic Brief Editor, and Meridian SSE Workbench.
- **`/overview/` Executive Overview & Standalone Report Generator:** Plain-English Portfolio Summary, Priority Projects first, full breakdown of every project with suggested next steps & 1-click Copy Prompt, plus 1-click printable standalone HTML export (`Project_Report_and_Status_YYYY-MM-DD.html`).

### 4.7 First-Class Periodic Audit Cycle (`Begin → Complete Milestones → Audit → Repeat Until Complete`)
- **Mandatory Milestone Gate:** Every project lifecycle runs as a closed audit loop backed by the **3-Mode Principal-Engineer Audit Protocol (`docs/AUDIT_PROTOCOL.md`)**:
  - **Mode 1 (Full Agnostic):** Unbiased baseline truth at project start and periodic checkpoints.
  - **Mode 2 (Goal-Factored):** Segregated Goal Overlay producing Dual Verdicts (`Agnostic` vs. `Goal-Factored`), Verdict Delta, and `Goal-Critical Path` vs. `General Hygiene` roadmaps.
  - **Mode 3 (`3A`/`3B` Acute Surgical 1-Hop):** Exhaustive line-by-line review of a changed surface + all direct 1-hop dependencies.
- **Closed-Loop Compounding:** Confirmed audit blockers feed `tasks.json`, verified gate rules & outcomes write deterministically into Zero-VRAM **UKS** (`requires_gate`, `caused_outcome`), approved lessons enter **FTS5 Playbook Memory**, and novel R&D (`NOV-*`) extracts cleanly into an R&D Continuity Register.

---

## 5. Non-Functional Requirements & Acceptance Gates

| Dimension | Measurable Gate |
| :--- | :--- |
| **Dependencies** | `pyproject.toml` `dependencies == []` (verified automatically by `test_public_hygiene.py`) |
| **Performance** | `foliobridge demo` `< 2.0s`; UKS 3-hop query `< 5 ms` on 500-node graph; zero VRAM used when idle |
| **Security & DLP** | `0` external UI CDNs, `0` `innerHTML`, `403` on cross-origin/unauth mutations, `0` secrets or user-home paths |
| **Portability** | CI matrix green on Windows, macOS, and Linux (Python 3.11+) |

---

## 6. Release Roadmap (`v0.1.0` → `v0.2.0`)

- **`v0.1.0-alpha.1` (Milestone 1 — Shipped):** Clean Apache-2.0 repo, core stdlib engine (`config`, `dlp`, `tasks`, `memory`, `hw_probe`, `scanner`, `council`), 5-repo demo portfolio, CLI, full Noir documentation & Wiki foundation.
- **`v0.1.0-alpha.2` (Milestone 2):** Zero-VRAM SQLite UKS Graph Engine + 5-factor priority critical-path scorer.
- **`v0.1.0-beta.1` (Milestone 3):** 4-tier AI Engine Router + 11-tool Native MCP `2025-11-25` Stdio Server.
- **`v0.1.0-rc.1` (Milestone 4):** Unified Zero-CDN Dual-Surface Web UI (`/` + `/overview/`) + Standalone HTML Report Generator + cross-platform launcher menus.
- **`v0.1.0` GA (Milestone 5):** 20-second Noir pitch video, live GitHub Pages interactive demo, public visibility flip, and tagged release with SHA-256 checksums.
- **`v0.2.0`:** Parallel Git worktree agent dispatch, optional semantic vector plugin for 8+ GB GPUs, optional `.mcp` companion adapters (`ids`, `web-search`, `ipa`, official GitHub MCP), and PyPI `pipx install foliobridge`.
