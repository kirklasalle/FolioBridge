# Periodic Audit Cycle — Begin → Complete Milestones → Audit → Repeat Until Complete

![Periodic Audit Cycle — Film Noir](assets/audit_cycle_noir.png)

Great indie software doesn't happen in a blind straight line — it happens in a clean, repeatable verification loop:

> **Begin → Complete Milestones → Audit → Repeat Until Complete**

FolioBridge makes periodic auditing easy, practical, and balanced so you ship rock-solid releases **without** bogging down everyday coding flow.

---

## 1. Two Layers That Work Together

### Layer A — Fast Automated Preflight (`< 2 seconds`, Run Anytime)

![Preflight and Hardware Live Screenshot](assets/screenshot_preflight_hardware.png)

Run deterministic automated checks in one click or one command:
- **Web UI:** Open **Control Center → Preflight & Hardware → `Run Preflight`** (optionally filter to a single project).
- **CLI:**
  ```bash
  # Check entire workspace
  foliobridge preflight

  # Check one specific project + its inherited UKS gates & security alerts
  foliobridge preflight --project AtlasAPI
  ```
- **MCP:** Any connected agent calls `folio_run_preflight`.

What `foliobridge preflight` verifies deterministically (`0 MB VRAM`, `0 LLM calls`):
1. `workspace_snapshot_valid` — `portfolio_snapshot.json` parses cleanly and lists tracked repos.
2. `tasks_and_wip_guard` — `tasks.json` is valid and active work stays within `WIP <= wip_limit`.
3. `sixth_law_dlp_clean` — Zero private keys, API tokens, JWTs, or raw user home paths inside `portfolio_snapshot.json`, `tasks.json`, or `briefs/*.md`.
4. `uks_and_memory_ready` — Zero-VRAM UKS graph & SQLite FTS5 Playbook Memory are initialized and readable.
5. `project_gates:<Project>` *(when `--project` is passed)* — Zero open security alerts and zero blocked monotonic safety-gate override attempts.

---

### Layer B — Read-Only Principal-Engineer Code & Architecture Audit

Whenever you finish a meaningful milestone or prepare a public release, run a structured **read-only Principal-Engineer audit** using FolioBridge's bundled protocol ([`docs/AUDIT_PROTOCOL.md`](https://github.com/kirklasalle/FolioBridge/blob/main/docs/AUDIT_PROTOCOL.md)).

#### Step-by-Step: How to Conduct an Audit

1. **Gather Ground-Truth Hardware Telemetry First:**
   ```bash
   foliobridge probe --markdown
   ```
   This guarantees compute and performance findings are grounded in your *real* CPU, RAM, and GPU ceiling — never guesswork.

2. **Start a Read-Only Audit Session With Your AI Agent (Claude Code, Cursor, Antigravity, Codex, etc.):**
   - Point your agent at `docs/AUDIT_PROTOCOL.md` (or paste a project's **Suggested Handoff Prompt** from `/overview/`).
   - Pick the right mode for the moment:

   | Audit Mode | Scope | Best Time to Run |
   | :--- | :--- | :--- |
   | **Mode 1 — Full Agnostic** | Entire repo, zero bias | Starting a repo baseline, major architecture shifts, or right before a public release (`v0.1.0`, `v1.0.0`) |
   | **Mode 2 — Full + Goal-Factored** | Whole repo, then sorted against one launch goal | Preparing a specific release — cleanly splits **Goal-Critical Path** (must fix now) from **General Hygiene** (park for later) |
   | **Mode 3A / 3B — Acute Surgical (1-Hop)** | One changed module/PR + its immediate callers & dependencies (`3A` raw, `3B` goal-factored) | Closing every milestone or auditing risky code (auth, DB, HTTP server, MCP, DLP, external APIs) |

3. **Review the Read-Only Verdict (`GO / CONDITIONAL GO / NO-GO`):**
   - During the audit phase, **zero files are modified**.
   - Every finding is tagged with an exact ID and file/line evidence:
     - `SEC-*` — Security, auth, CSRF, SSRF, DLP, or secret-handling issues
     - `CORR-*` — Correctness bugs, edge cases, race conditions, or contract drift
     - `PERF-*` — Latency, memory, SQLite locking, or VRAM ceiling issues
     - `NOV-*` — Novel R&D ideas worth preserving in an R&D Continuity Register instead of losing during refactoring

4. **Approve, Fix, Test, and Close the Loop:**
   - Once you sign off on the findings, switch to implementation mode, fix each confirmed issue, and add a regression test for every ID.
   - Mark the completed Kanban tasks **Done + Evidence** (attaching commit SHA & passing test count).
   - Save durable lessons into Playbook Memory (`foliobridge memory --add "..."`) so the same bug class never returns.
   - Lock permanent release rules as monotonic UKS gates (`requires_gate`).

---

## 2. When to Run an Audit — and When to Skip One

Audits are meant to protect quality **when appropriate**, not slow you down during everyday creativity:

| Situation | Recommended Cadence | Why |
| :--- | :--- | :--- |
| **Small daily edits / UI tweaks / copy updates** | Unit tests + `foliobridge preflight` (`< 2s`) | Instant sanity check with zero drag |
| **Early brainstorming / throwaway prototypes** | **Skip full audit** | Stay in creative flow while exploring ideas |
| **Finishing a milestone or touching auth/DB/server/MCP/DLP** | **Mode 3B Acute Surgical** | Fast, laser-focused — catches real bugs before they compound |
| **Starting a repo, big refactor, or tagging a public release** | **Mode 1 Full Agnostic** or **Mode 2 Goal-Factored** | Catches cross-file drift, git-history leaks, and packaging issues before users see it |

> **Real Proof:** FolioBridge itself was built using this exact loop — Mode 3B audits at the end of Milestones 2, 3, and 4 caught and fixed **21 real security & correctness bugs** (including Windows SQLite handle locks, cloud IMDS SSRF edge cases, MCP quarantine bypasses, cross-port localhost CSRF, and eager SSL startup crashes), followed by a clean Mode 1 Pre-Release Audit (`GO`) before launching `v0.1.0`!

**Next Step:** See how audit rules and lessons compound at `0 MB VRAM` in **[UKS & Compounding Memory](UKS-and-Compounding-Memory)** →
