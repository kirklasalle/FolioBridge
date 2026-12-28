# Control Center & Kanban Guide (`/`)

![Control Center Live Screenshot](assets/screenshot_control_center.png)

The **Control Center** (`http://127.0.0.1:8765/`) is your daily cockpit. Everything updates atomically on disk, runs with **0 external CDNs**, and never sends your workspace data off your machine.

---

## 1. Reading the Top Bar & KPI Strip

At the very top of `/`, four live status pills tell you the exact health of your studio at a glance:

- **`WIP n/3` (Emerald or Red):** Shows how many tasks are actively `in_progress` versus your configured `wip_limit`. Turns red if you override past your limit.
- **`Engine: <tier>`:** Shows which of the 4 AI tiers is currently active (`grounded`, `llamacpp`, `ollama`, or `remote`).
- **`UKS <N>N / <E>E`:** Live node and edge count in your Zero-VRAM SQLite Knowledge Store.
- **`Quarantine: <count>` (Amber when > 0):** Total pending proposals from external AI agents (UKS link proposals + quarantined MCP memory lessons) waiting for your human approval.

Right underneath, the **6 KPI Cards** summarize:
1. **Tracked Projects**
2. **#1 Priority Focus** (highest-scoring repo + exact priority score)
3. **Active WIP Guard**
4. **Automated Tests** (summed across all tracked repos)
5. **Security Alerts**
6. **Playbook Memory** (approved lessons ready for FTS5 retrieval)

---

## 2. Mastering the WIP-Guarded Kanban Board

Indie developers are great at starting 8 exciting tracks and finishing 0 of them. FolioBridge's Kanban board solves this with **4 columns** and two simple guardrails:

| Column | Purpose | Guardrail |
| :--- | :--- | :--- |
| **Queued** | Ready work waiting for an open focus slot | Unlimited |
| **In Progress (WIP Guard)** | What you are actively building right now | Capped at **`WIP <= 3`** by default |
| **Blocked** | Waiting on an external dependency, bug, or decision | Surfaces immediately in Meridian briefings |
| **Done (Verified)** | Shipped work backed by real proof | Prompts for **verifiable exit evidence** |

### How to Add a Task
1. Type a concrete, finishable title in the **`Add a concrete task...`** box (e.g., `Harden JWT expiry test`).
2. Pick the **Project** (or `Portfolio-wide`), initial **Status** (`Queued` recommended), and **Eisenhower Quadrant**:
   - `Do Now` — high leverage & urgent
   - `Schedule` — important, plan next
   - `Delegate` — good candidate for an AI coding agent via MCP
   - `Park` — cool idea, deliberately shelved for later
3. Click **`+ Add Task`**.

> **Sixth-Law DLP Protection:** If you accidentally paste an API token (`ghp_...`, `sk-...`), private key, or raw OS user home path (`C:\Users\...`), FolioBridge blocks the save immediately with a clear error toast so secrets never land in `tasks.json`.

### How the `WIP <= 3` Focus Guard Works
- When `3/3` slots are already `in_progress` and you click **`Start`** on a 4th task, FolioBridge pauses with a constructive prompt explaining that your WIP limit is full.
- **Best practice:** Finish or park one active track first.
- **Urgent override:** If it is a genuine emergency (e.g., production outage), click **OK** to explicitly override with `force_wip=true`. You stay in control — FolioBridge nudges, never traps you.

### Completing a Task With Verifiable Exit Evidence (`Done + Evidence`)
1. Click **`Done + Evidence`** on any card.
2. In the modal, type real exit proof (at least 3 characters) — such as a commit SHA (`commit 3a8100e`), passing test run (`pytest 27/27 pass`), or shipped tag (`v0.1.0 tagged`).
3. Click **`Confirm & Mark Done`** (or press `Esc` to cancel).
4. **Behind the scenes:** FolioBridge saves the evidence to `tasks.json` **AND** automatically records a verified `task:<id> --caused_outcome--> milestone:verified-<id>` + `part_of` project edge into your Zero-VRAM UKS graph!

---

## 3. Working With the Meridian Conductor Rail (Live SSE)

Pinned on the right side of every tab is **Meridian**, your Dual-Plane Prosperity Advisor:

1. **Choose Who You're Talking To:**
   - **Meridian (PM Conductor)** — Prioritization, WIP focus, daily momentum, prosperity coaching.
   - **Ariadne (Archivist)** — Documentation, knowledge structure, briefs, UKS hygiene.
   - **Mercury (Research)** — Architecture tradeoffs, roadmap leverage, market positioning.
   - **Athena (Security)** — Threat modeling, DLP, audit readiness, release gates.
2. **Choose Your AI Tier:**
   - **`Auto (4-Tier)`** (recommended): Automatically uses local `llama.cpp` if running → `Ollama` if running → `BYOK Remote` if configured → instant `0 MB VRAM` **Grounded Deterministic** fallback.
   - Or pin a specific tier (`Grounded`, `llama.cpp`, `Ollama`, `BYOK Remote`) anytime.
3. **Scope to a Project (Optional):** Select one project in the dropdown to pull its exact 2-hop UKS subgraph and project-specific Playbook lessons into context.
4. **Use Quick-Prompt Chips or Type Directly:**
   - Click **`Top Priority`**, **`WIP & Risk Check`**, or **`Propose Audit Task`** for one-click briefings.
   - Watch the reply stream in real time via Server-Sent Events (SSE) and check the **`Eval 100%`** badge at the top right of the rail.
5. **Confirmable `Add task:` Action Cards:**
   - Type `Add task: <your task title>` (or click **`Propose Audit Task`**).
   - Meridian **never** silently mutates your task list — instead, it renders an amber **`Confirm & Add Task`** box right under its message.
   - Click **`Confirm & Add Task`** once you're happy with it, and the task lands cleanly in **Queued**!

---

## 4. Exploring the Other 3 Control Center Tabs

- **Tab 2 — Zero-VRAM UKS & Gates:** Inspect inherited non-overridable release gates and approve/reject pending agent link proposals. See **[UKS & Compounding Memory](UKS-and-Compounding-Memory)**.
- **Tab 3 — Playbook Memory:** Search approved lessons with SQLite FTS5, record new lessons, review quarantined MCP lessons, and export ChatML JSONL for LoRA training. See **[UKS & Compounding Memory](UKS-and-Compounding-Memory)**.
- **Tab 4 — Preflight & Hardware:** Run deterministic snapshot/WIP/DLP/UKS preflight checks, inspect all 4 AI engines, and probe your real host GPU/CPU/RAM envelope. See **[Periodic Audit Cycle](Periodic-Audit-Cycle)** and **[Hardware-Aware Local AI](Hardware-Aware-Local-AI)**.

**Next Step:** Learn how FolioBridge ranks projects and generates printable stakeholder reports in **[Executive Overview & HTML Reports](Executive-Overview-and-HTML-Reports)** →
