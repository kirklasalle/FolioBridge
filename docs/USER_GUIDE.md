# FolioBridge — User Guide

![Meridian Control Center — Film Noir](assets/control_center_noir.png)

Welcome to **FolioBridge** — your local-first, zero-bloat AI Portfolio Command Center and Executive PM Companion (**Meridian**). This guide walks you from zero to full mastery in under 5 minutes.

---

## 1. Requirements & 60-Second Setup

- **Python 3.11+** (Windows, macOS, or Linux)
- **Zero pip installs required** (100% Python standard library core)
- Optional: `git` on `PATH` (for commit/branch telemetry), local `llama.cpp` or `Ollama` (for local GPU LLM streaming)

### Clone & Try the Instant 5-Project Demo

```bash
git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge

# Launch the 5-project synthetic demo portfolio (< 2 seconds)
PYTHONPATH=src python -m foliobridge demo
```

*(On Windows PowerShell: `$env:PYTHONPATH="src"; python -B -m foliobridge demo`)*

Want the short `foliobridge` / `fb` commands globally?

```bash
pip install --no-build-isolation -e .
```

---

## 2. Connecting Your Real Projects (`foliobridge init`)

Point FolioBridge at any folder holding your repositories (e.g., `~/code` or `~/Projects`):

```bash
foliobridge init /path/to/your/projects --name "My Studio" --operator "Alex" --wip-limit 3
```

What `init` automatically does (strictly non-destructive to your source repos):
1. Creates a private, gitignored `.foliobridge/` workspace folder.
2. Discovers every Git repository and project folder (automatically skipping `node_modules`, `.venv`, `dist`, `build`, `target`).
3. Counts code files, lines of code (LOC), test files, test frameworks (`pytest`, `jest`, `vitest`, `cargo-test`, `go-test`), CI workflows, and **`github/spec-kit`** `.specify/` directories.
4. Generates starter Markdown executive briefs in `.foliobridge/briefs/` (never overwriting briefs you've already edited!).
5. Initializes your atomic `tasks.json` and Zero-VRAM SQLite database (`foliobridge.db`).

---

## 3. Daily Commands & Workflows

### Inspect Portfolio Health & Focus Telemetry

```bash
foliobridge status
```

Shows active project counts, total LOC & test counts, live WIP ratio (`in_progress / wip_limit`), overdue tasks, and Playbook Memory LoRA readiness.

### Master the WIP Focus Guard (`WIP <= 3`)

FolioBridge protects solo-founder momentum by limiting active `in_progress` tracks to `3` by default:

```bash
# List all tasks and live WIP metrics
foliobridge tasks

# Filter by status or project
foliobridge tasks --status in_progress
foliobridge tasks --project AtlasAPI

# Add a new task
foliobridge tasks --add "Publish v1.0.0 OpenAPI quickstart" --project AtlasAPI --quadrant do_now
```

If you attempt to move a 4th task into `in_progress`, Meridian's **WIP Focus Guard** blocks it constructively and asks you to finish or park an active track first (or pass explicit override when truly urgent).

### Compound Your Wisdom With Playbook Memory (SQLite + FTS5)

Every architectural rule, hardware constraint, or post-mortem you approve stays searchable in `< 5 ms` with **0 MB VRAM**:

```bash
# Record an approved PM or engineering lesson (Sixth-Law DLP checked!)
foliobridge memory --add "Always clear open security alerts before cutting public tags." --project OrbitSDK --category security

# Search lessons using FTS5 BM25 ranking
foliobridge memory --search "security tags"

# Export DLP-verified ChatML JSONL dataset for off-host QLoRA fine-tuning
foliobridge memory --export
```

### Profile Your Host Silicon & Safe Local LLM Budget

Before loading any local model, run the cross-platform hardware probe:

```bash
foliobridge probe --markdown
# Or structured JSON:
foliobridge probe
```

FolioBridge inspects your CPU, RAM, storage, and GPU (with automatic desktop reserve headroom and full redaction of serials/MACs/user home paths) and recommends the exact safe quantized LLM tier for your machine (`minimal-grounded`, `cpu-only-ram`, `compact-4gb-6gb`, `midrange-8gb`, `enthusiast-12gb-16gb`, or `workstation-24gb+`).

---

## 4. Prioritization Thinking: The 5-Factor Prosperity Lens

FolioBridge prioritizes projects transparently — never as a black box:

$$\text{Priority} = \frac{\text{Impact} \times \text{Force Multiplier} \times \text{Closeness to Ship}}{\text{Remaining Effort} + \text{Open Blockers}}$$

1. **Finish-Line Proximity:** A 90%-complete project creates zero real-world value until it ships; finish near-launch flagships first.
2. **Force Multipliers:** Prioritize shared platforms and developer tools that accelerate all your other repos.
3. **Cost of Delay:** Favor releases with active market/timing windows.
4. **Risk & Gate Clearing:** Eliminate open security alerts and failing preflight gates before expanding scope.
5. **Founder Objective Override:** You own the weights in `.foliobridge/workspace.json` (`priority_weights`) — tune them anytime for fastest revenue, R&D breakthroughs, or creative launches.

---

## 5. Privacy & Safety Guarantees

- **Zero Telemetry:** FolioBridge never phones home.
- **Sixth-Law DLP Guard:** Automatically blocks pasting private keys, API tokens (`ghp_`, `github_pat_`, `sk-`, `AKIA`, JWTs), or raw OS user home paths into tasks, lessons, or exported reports.
- **Keep Private Data Private:** Never commit `.foliobridge/` or `.foliobridge-demo/` to a public repository (already excluded in `.gitignore`).
