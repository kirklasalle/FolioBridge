# Welcome to the FolioBridge Wiki

![FolioBridge Film Noir Hero Banner](assets/banner_noir.png)

Welcome! This Wiki is your friendly, step-by-step handbook for installing, running, customizing, and mastering **FolioBridge** — the local-first, zero-dependency AI Project Manager and Portfolio Control Center built for indie developers juggling multiple repositories.

Everything in FolioBridge runs on **Python 3.11+ standard library only** (`0` third-party `pip` packages, `0` Docker containers, `0` external UI CDNs, `0` cloud lock-in). Your data stays in a private local folder on your own machine.

[![Watch the 20-Second FolioBridge Film Noir Pitch Video on YouTube](assets/anim_foliobridge_noir.gif)](https://youtu.be/TSN281VLtus)

> **Watch the 20-Second Film Noir Pitch Video on YouTube:** https://youtu.be/TSN281VLtus

---

## Choose Your Starting Point

Not sure where to click first? Pick whichever matches what you want to do right now:

| If you want to... | Go straight to... | Time |
| :--- | :--- | :---: |
| **Try FolioBridge right now** with zero setup on a 5-repo sample portfolio | **[60-Second Quickstart](60-Second-Quickstart)** | 1 min |
| **Use the Local Web Dashboard** (Kanban board, Meridian streaming chat, tabs) | **[Control Center & Kanban Guide](Control-Center-and-Kanban-Guide)** | 5 min |
| **Rank your repos & export a printable HTML report** with copyable AI prompts | **[Executive Overview & HTML Reports](Executive-Overview-and-HTML-Reports)** | 5 min |
| **Run clean milestone audits** without killing creative flow | **[Periodic Audit Cycle](Periodic-Audit-Cycle)** | 5 min |
| **Connect Claude Code, Cursor, Windsurf, or Antigravity** over MCP | **[MCP Server Integration](MCP-Server-Integration)** | 3 min |
| **Hook up local `llama.cpp`, Ollama, or your own API key** safely on your GPU | **[Hardware-Aware Local AI](Hardware-Aware-Local-AI)** | 5 min |
| **Look up any terminal command or menu launcher** | **[CLI & Launcher Reference](CLI-and-Launcher-Reference)** | 2 min |

---

## A Visual Preview of FolioBridge in Action

| Control Center (`/`) — Focus Kanban & Live Meridian | Executive Overview (`/overview/`) — Priorities & Prompts |
| :---: | :---: |
| ![Control Center Live Screenshot](assets/screenshot_control_center.png) | ![Executive Overview Live Screenshot](assets/screenshot_executive_overview.png) |
| *Manage up to 3 active tasks, log real exit evidence, and stream grounded advice from Meridian.* | *See your #1 priority repo on top with plain-English next steps and 1-click copyable handoff prompts.* |

---

## Complete Wiki Directory (12 Illustrated Guides)

### Getting Started & Daily Workflows
1. **[60-Second Quickstart](60-Second-Quickstart)** — Windows, macOS, and Linux installation, 5-repo instant demo, interactive menu launchers, and connecting your real repos with `foliobridge init`.
2. **[Control Center & Kanban Guide](Control-Center-and-Kanban-Guide)** — Click-by-click walkthrough of `/`: `WIP <= 3` Focus Guard, exit-evidence completion modal, Meridian live SSE streaming, and confirmable task cards.
3. **[Executive Overview & HTML Reports](Executive-Overview-and-HTML-Reports)** — Plain-English Executive Summary (`/overview/`), transparent 5-factor priority scoring, customizing founder weights, and 1-click printable HTML Project Reports.
4. **[Periodic Audit Cycle](Periodic-Audit-Cycle)** — **Begin → Complete Milestones → Audit → Repeat Until Complete**: instant `preflight` vs. 3-Mode Principal-Engineer Audits, plus clear rules on *when to audit and when to skip*.
5. **[CLI & Launcher Reference](CLI-and-Launcher-Reference)** — Every `foliobridge` / `fb` subcommand, flag, environment variable, and Windows/macOS/Linux menu script.

### Zero-VRAM Memory, AI & Agent Interoperability
6. **[UKS & Compounding Memory](UKS-and-Compounding-Memory)** — How Zero-VRAM SQLite UKS Graph Memory + FTS5 Playbook Memory work together at `0 MB` VRAM, monotonic non-overridable safety gates, and anti-poisoning quarantine review.
7. **[Hardware-Aware Local AI](Hardware-Aware-Local-AI)** — Cross-platform host silicon probing (`foliobridge probe`) and step-by-step setup for all 4 AI tiers (`Grounded`, `llama.cpp`, `Ollama`, and DLP-scrubbed `BYOK Remote`).
8. **[MCP Server Integration](MCP-Server-Integration)** — Complete setup and 12-tool reference for FolioBridge's native MCP `2025-11-25` stdio server across Claude Code, Cursor, Windsurf, Antigravity, and Claude Desktop.
9. **[Meridian Prosperity Persona](Meridian-Prosperity-Persona)** — Understanding Meridian's Dual-Plane Prosperity voice, the 4-agent Specialist Council, confirmable actions, and deterministic PM Eval scores.

### Engineering Internals & Security
10. **[Architecture & Design](Architecture-and-Design)** — Hard Engine-vs-Workspace separation, zero-dependency design constraints, atomic file/SQLite persistence, and contributor workflow.
11. **[Security & Sixth-Law DLP](Security-and-Sixth-Law-DLP)** — Loopback Sovereignty, exact-port CSRF & Zero-CDN CSP, Sixth-Law secret/path blocking, SSRF/redirect defense, and keeping private workspaces out of public repos.

---

## 30-Second Copy-Paste Tryout

Want to see it running on your machine right now? Open any terminal and run:

```bash
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge
PYTHONPATH=src python -m foliobridge demo
PYTHONPATH=src python -m foliobridge serve --open
```

*(On Windows PowerShell: `$env:PYTHONPATH="src"; python -B -m foliobridge demo; python -B -m foliobridge serve --open` — or simply double-click `scripts\foliobridge-menu.bat`!)*
