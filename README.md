<p align="center">
  <img src="docs/assets/banner_noir.png" alt="FolioBridge" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-10b981?style=flat-square"></a>
  <img alt="Zero Dependencies" src="https://img.shields.io/badge/pip%20deps-0-6366f1?style=flat-square">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-334155?style=flat-square">
  <img alt="v0.1.0 GA" src="https://img.shields.io/badge/release-v0.1.0-10b981?style=flat-square">
  <a href="https://kirklasalle.github.io/FolioBridge/"><img alt="Live Demo" src="https://img.shields.io/badge/live%20demo-GitHub%20Pages-f59e0b?style=flat-square"></a>
</p>

# FolioBridge

**A local-first project manager for indie devs juggling way too many repos.**

I'm an indie developer building a lot of projects on my own hardware. Every project manager I tried either wanted a monthly subscription, needed Docker + Postgres + Redis just to hold a todo list, or had no clue whether my code actually built or passed tests.

Meanwhile, coding agents like Claude Code, Cursor, and Antigravity are great *inside* one repo — until you close the window, switch to another project, and spend twenty minutes trying to remember what broke last week and what you were supposed to finish first.

So I built **FolioBridge**. No cloud account. No Docker. **Zero pip dependencies.** Just Python's standard library, local SQLite, plain Markdown briefs, and a clean local dashboard that runs on anything from an old laptop to a 4 GB GPU.

---

<p align="center">
  <img src="docs/assets/anim_foliobridge_noir.gif" alt="FolioBridge Noir Preview" width="92%">
</p>

<p align="center">
  <strong><a href="https://kirklasalle.github.io/FolioBridge/">Try the Interactive Live Demo (GitHub Pages)</a></strong>
  &nbsp;·&nbsp;
  <strong><a href="docs/assets/foliobridge_pitch_20s_noir.mp4">Watch the 20-Second Film Noir Pitch Video (MP4)</a></strong>
</p>

## FolioBridge in Action (Real Screenshots)

Every screenshot below is captured directly from a live local `foliobridge serve` session (`0` pip dependencies, `0` external CDNs, `0` browser console errors):

### 1. Control Center (`/`) — WIP-Guarded Kanban & Live Meridian SSE Streaming
![FolioBridge Control Center Live Screenshot](docs/assets/screenshot_control_center.png)
*Four-column Kanban with `WIP <= 3` Focus Guard, verifiable exit evidence on completed tasks, and Meridian streaming live SSE briefings with one-click confirmable task cards.*

### 2. Executive Overview (`/overview/`) — Plain-English Breakdown & Copyable Handoff Prompts
![FolioBridge Executive Overview Live Screenshot](docs/assets/screenshot_executive_overview.png)
*Priority projects pinned on top, transparent 5-factor scoring bars, inherited UKS safety gates, numbered next steps, and one-click copyable Principal-Engineer handoff prompts for every repo.*

### 3. Zero-VRAM UKS Graph, Inherited Safety Gates & Anti-Poisoning Quarantine
![FolioBridge Zero-VRAM UKS and Quarantine Live Screenshot](docs/assets/screenshot_uks_and_gates.png)
*Monotonic non-overridable release gates inherited across the SQLite UKS graph at `0 MB` VRAM, paired with an operator quarantine queue for external MCP agent link proposals.*

### 4. One-Click Standalone Printable HTML Project Report (`/api/report/html`)
![FolioBridge Standalone HTML Report Live Screenshot](docs/assets/screenshot_html_report.png)
*Export a self-contained, Zero-CDN HTML report with Priority Projects first, full portfolio table, next steps, and copyable prompts (`foliobridge report --out ...`).*

---

## What it actually does

- **Scans a folder full of repos without messing with them.** Point `foliobridge init` at your projects folder and it finds your git repos, counts real lines of code and test files, spots CI and `.specify/` specs, and writes starter briefs into a private `.foliobridge/` folder.
- **Stops you from working on nine things at once.** Indie devs love starting projects and hate closing the last 10%. FolioBridge caps active `in_progress` tasks at **3** by default (you can override it when you really mean it, and it asks for real exit proof — a commit SHA or test count — before calling something done).
- **Makes periodic audits part of the build loop.** Real quality isn't a straight line — it's **Begin → Complete Milestones → Audit → Repeat Until Complete**. FolioBridge pairs a 3-mode read-only Principal-Engineer audit protocol (`Full Agnostic`, `Goal-Factored`, and `Acute 1-Hop Surgical`) with host silicon probing so every milestone gets verified before debt silently piles up.
- **Remembers your lessons without burning VRAM.** Your approved notes go into local SQLite FTS5, and **UKS** (a tiny weighted knowledge graph in the same SQLite file) tracks dependencies and release gates at **0 MB VRAM** — useful for plain CLI scripts *and* LLMs alike. Even better: AI agents can only *propose* graph changes; they never silently overwrite your truth.
- **Respects whatever hardware you actually own.** Run `foliobridge probe` and it checks your real CPU, RAM, and GPU, then tells you what fits safely — whether you're running pure CPU, a 4 GB card, a 24 GB rig, `llama.cpp`, Ollama, or your own API key.
- **Keeps secrets out of dumb places.** Built-in DLP catches private keys, API tokens, JWTs, and raw user home paths before they ever land in a task, brief, memory note, or exported report.

---

## Try it in 30 seconds

No `pip install` needed. Clone it and run the 5-project demo portfolio right out of the box:

```bash
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge

# Spin up the 5-repo demo portfolio (< 2 seconds)
PYTHONPATH=src python -m foliobridge demo

# See what's going on
PYTHONPATH=src python -m foliobridge status
PYTHONPATH=src python -m foliobridge tasks
PYTHONPATH=src python -m foliobridge memory --search "WIP"
PYTHONPATH=src python -m foliobridge meridian "What should I finish first?" --mode grounded
PYTHONPATH=src python -m foliobridge preflight
PYTHONPATH=src python -m foliobridge serve --open
# Or generate a standalone printable HTML Project Report & Status:
PYTHONPATH=src python -m foliobridge report --out FolioBridge_Project_Report.html
```

*(On Windows PowerShell: `$env:PYTHONPATH="src"; python -B -m foliobridge demo`)*

Ready to point it at your own code?

```bash
PYTHONPATH=src python -m foliobridge init /path/to/your/projects --name "My Studio" --operator "Your Name"
```

If you want the `foliobridge` / `fb` command directly on your `PATH`, install it editable with `pip install --no-build-isolation -e .`.

---

## A quick look inside

| Focus Kanban & Meridian | Zero-VRAM UKS Graph Memory |
| :---: | :---: |
| ![Meridian Control Center](docs/assets/control_center_noir.png) | ![Zero-VRAM UKS Graph Memory](docs/assets/arch_uks_noir.png) |
| *Three active slots max, real test numbers, and a sidekick that helps you finish what you started.* | *Weighted links and release gates in plain SQLite. Fast for scripts, safe from LLM hallucinations.* |

| Native MCP Bridge | Honest Hardware Sizing |
| :---: | :---: |
| ![Native MCP Bridge](docs/assets/mcp_bridge_noir.png) | ![Hardware-Aware Local AI](docs/assets/hardware_silicon_noir.png) |
| *Hand tasks, rules, and context straight to Claude Code, Cursor, Windsurf, or Antigravity.* | *No assumptions about your rig — checks your real GPU and RAM before touching a model.* |

| Periodic Audit Cycle | Sixth-Law DLP & Loopback Sovereignty |
| :---: | :---: |
| ![Periodic Audit Cycle](docs/assets/audit_cycle_noir.png) | ![Sixth-Law DLP & Loopback Sovereignty](docs/assets/security_dlp_noir.png) |
| *Begin → Complete Milestones → Audit → Repeat Until Complete. Findings feed straight back into tasks, UKS gates, and memory.* | *Loopback-only local server with fail-closed secret and path protection.* |

---

## Where this is right now (honest roadmap)

This is an active indie build — here's what works today and what's landing next:

- [x] **M1 (`v0.1.0-alpha.1`):** Zero-dep Python core (`config`, `dlp`, `tasks`, `memory`, `hw_probe`, `scanner`), 5-repo demo, `init`/`status`/`tasks`/`memory`/`probe` CLI, Meridian persona files, 3-OS CI, and strict zero-leak tests.
- [x] **M2 (`v0.1.0-alpha.2`):** Zero-VRAM SQLite **UKS** graph (`uks_nodes`, `uks_edges`, `uks_proposals`, monotonic `requires_gate`, anti-poisoning write gate), transparent 5-factor priority + critical-path scorer (`foliobridge uks` & `foliobridge priority`), and Mode 3B Acute Audit pass.
- [x] **M3 (`v0.1.0-alpha.3`):** 4-tier AI router (instant 0-VRAM Grounded mode, `llama.cpp` keyfile bridge, Ollama + dual-VRAM guard, DLP/SSRF-hardened BYOK remote), deterministic `foliobridge preflight` gate, 12-tool native **MCP `2025-11-25`** stdio server (`foliobridge mcp`), and Mode 3B Acute Audit pass.
- [x] **M4 (`v0.1.0-alpha.4`):** Zero-CDN local Dual-Surface Web UI (`/` Control Center with live Meridian SSE streaming, WIP-guarded Kanban, UKS/Memory quarantine review + `/overview/` Executive Summary & 1-click printable HTML Project Report with copyable prompts), cross-platform menu launchers (`scripts/`), and Mode 3B Acute Audit pass.
- [x] **M5 (`v0.1.0` Public Launch — live now):** 20-second Film Noir pitch video (720p30 + Noir underscore), interactive Zero-CDN GitHub Pages live demo (`https://kirklasalle.github.io/FolioBridge/`), final Mode 1 Full Agnostic Pre-Release Audit (`GO`), full illustrated Wiki sync, and public `v0.1.0` GA release!

---

## Docs, Wiki & Security

If you want the deeper details without digging through source code first:

- **[User Guide](docs/USER_GUIDE.md)** — everyday CLI workflows, prioritization notes, audit cadence, and memory tips
- **[Periodic Audit Protocol (`v2.1`)](docs/AUDIT_PROTOCOL.md)** — the 3-mode read-only Principal-Engineer audit playbook (*Begin → Complete Milestones → Audit → Repeat Until Complete*)
- **[Developer Guide](docs/DEVELOPER_GUIDE.md)** — module map, UKS design, MCP stdio rules, and running tests
- **[PRD](docs/PRD.md)** — full design spec and `v0.1` → `v0.2` plan
- **[Illustrated Wiki](wiki/Home.md)** — 9 deep-dive pages covering Quickstart, Periodic Audit Cycle, UKS, MCP, Hardware, Meridian, and Security
- **[MCP Client Snippets](configs/mcp-clients/)** — drop-in JSON configs for Claude Code, Cursor, Windsurf, Antigravity & Claude Desktop
- **[Changelog](CHANGELOG.md)** & **[Security Policy](SECURITY.md)**

---

Built by **Kirk LaSalle** — indie developer, building great stuff one shipped milestone at a time.  
Licensed under **[Apache-2.0](LICENSE)** (see [NOTICE](NOTICE)).
