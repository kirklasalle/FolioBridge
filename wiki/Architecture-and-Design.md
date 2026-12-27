# Architecture & Design

![Meridian Control Center — Film Noir](assets/control_center_noir.png)

## 1. Hard Boundary: Public Engine vs. Private Workspace

FolioBridge separates its open-source engine completely from your private portfolio data:

```mermaid
flowchart LR
    Engine["FolioBridge Public Engine (Apache-2.0 · Pure Python Stdlib · 0 pip deps)"]
    WS["Private User Workspace (.foliobridge/ · Gitignored)"]
    UI["Unified Zero-CDN UI (/ Control Center + /overview/ Report)"]
    MCP["External Coding Agents (Claude Code · Cursor · Antigravity · Windsurf)"]
    AI["4-Tier AI Router (Grounded · llama.cpp · Ollama · BYOK Cloud)"]

    Engine <-->|"Atomic JSON + SQLite WAL + DLP"| WS
    Engine --> UI
    MCP <-->|"MCP 2025-11-25 Stdio"| Engine
    Engine <--> AI
```

## 2. Dual-Surface Experience

1. **Control Center (`/`):** Daily builder execution cockpit — WIP-guarded Kanban (`<= 3`), Meridian SSE workbench, UKS Graph & Proposal approval drawer, Playbook Memory + LoRA export, Engineering Ops, and Atomic Brief editor.
2. **Executive Overview & Report Generator (`/overview/`):** Plain-English portfolio summary with Priority Projects on top, full breakdown of every project with suggested next steps and copyable next-session AI prompts, plus 1-click standalone printable HTML export.

## 3. Zero-Dependency Standard

- `pyproject.toml` maintains `dependencies = []` (enforced by CI in `tests/test_public_hygiene.py`).
- No Docker, no PostgreSQL, no Redis, no external frontend CDNs.
