# The Periodic Audit Cycle: Begin → Complete Milestones → Audit → Repeat Until Complete

![Periodic Audit Cycle — Film Noir](assets/audit_cycle_noir.png)

Most project management tools treat software like a straight line: *Plan → Build → Ship*. In real indie development, straight lines quietly accumulate broken assumptions, drifting docs, hidden security holes, and hardware bottlenecks — until a project stalls at 85% forever.

**FolioBridge treats the Periodic Audit as a first-class engine of the project management loop:**

> **Begin → Complete Milestones → Audit → Repeat Until Complete.**

---

## The Closed-Loop Engineering Rhythm

```mermaid
flowchart LR
    B["1. BEGIN\nBaseline Audit (Mode 1) +\nfoliobridge probe + init"] --> M["2. COMPLETE MILESTONES\nFocused Execution (WIP <= 3) +\nVerifiable Exit Evidence"]
    M --> A["3. PERIODIC AUDIT\nMode 1 Full · Mode 2 Goal-Factored ·\nMode 3 Acute 1-Hop Surgical"]
    A --> F["4. COMPOUND FEEDBACK\nTasks (Blockers) · UKS (Gates) ·\nFTS5 Memory (Lessons) · NOV-* R&D"]
    F -->|"Not Yet GO -> Next Cycle"| M
    F -->|"Verdict: GO · All Gates Pass"| R["SHIP RELEASE\nVerified Tag + Report + Checksums"]
```

---

## What Happens at Each Beat of the Cycle

### 1. Begin — Baseline Reality Before Coding
Before committing weeks to a new repo or major milestone:
- Run `foliobridge init` to map repositories, LOC, tests, and `.specify/` specs.
- Run `foliobridge probe` so hardware limits (GPU VRAM, RAM, CPU ISA, disk free) are measured facts, not guesses.
- Run a **Mode 1 (Full Agnostic)** baseline audit ([AUDIT_PROTOCOL.md](../docs/AUDIT_PROTOCOL.md)) to expose hidden blockers and establish an honest starting verdict.

### 2. Complete Milestones — Focused Delivery (`WIP <= 3`)
- Pull at most **3 active tracks** (`in_progress`) onto the runway.
- Close each task with verifiable exit proof (commit SHA, passing test count, or reproducible build output).
- Keep novel experimental work tracked cleanly so cleanup never erases good R&D.

### 3. Periodic Audit — Objective Verification Gate
At the end of every milestone (or on a regular weekly/biweekly cadence), pause implementation and run a read-only **Principal-Engineer Audit**:
- **Mode 1 (Full Agnostic):** Zero-bias check of correctness, security, architecture, performance, hardware fit, and doc fidelity.
- **Mode 2 (Goal-Factored):** Layers your concrete milestone objective (e.g., public launch, `<= 4 GB` VRAM, zero leaks) over the immutable Agnostic Baseline to separate the **Goal-Critical Path** from **General Hygiene**.
- **Mode 3 (`3A`/`3B` Acute Surgical 1-Hop):** Exhaustive line-by-line deep dive on a specific module, PR diff, or security boundary + every 1-hop caller/callee touching it.

### 4. Compound Feedback — Repeat Until Complete
Every verified finding feeds straight back into FolioBridge so every loop makes the codebase — and your PM brain — sharper:
- **`CRITICAL`/`HIGH` Goal-Blockers** become focused Kanban tasks.
- **Verified Gate Rules & Failure Outcomes** become deterministic **Zero-VRAM UKS** edges (`requires_gate`, `caused_outcome`).
- **Approved Lessons** go into **SQLite FTS5 Playbook Memory** so Meridian and your coding agents apply them automatically next sprint.
- **Novel Ideas (`NOV-*`)** extract into an **R&D Continuity Register** so innovation compounds alongside hardening.

Repeat the cycle until the audit returns **`GO`** with zero open blockers — then ship with confidence!

---

## Read the Full Protocol

See **[docs/AUDIT_PROTOCOL.md](../docs/AUDIT_PROTOCOL.md)** for the complete 3-Mode, Multi-Stage Interactive Principal-Engineer Audit Protocol (`v2.1`).
