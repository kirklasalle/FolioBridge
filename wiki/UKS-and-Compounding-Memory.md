# UKS & Compounding Memory (0 MB VRAM)

![Zero-VRAM UKS Graph Memory — Film Noir](assets/arch_uks_noir.png)

Most AI memory tools either dump giant text blobs into your context window (causing context rot and slow tokens) or spin up heavy vector databases + embedding models that eat your GPU VRAM.

FolioBridge takes a radically lighter, faster, safer approach: **two complementary memory systems living together in ONE plain local SQLite WAL file (`.foliobridge/foliobridge.db`) at `0 MB` VRAM and `< 5 ms` query time.**

---

## 1. Two Layers, One SQLite File

| Layer | SQLite Tables | Best For | Used By |
| :--- | :--- | :--- | :--- |
| **Universal Knowledge Store (UKS)** | `uks_nodes`, `uks_edges`, `uks_proposals` | Structured facts: dependencies (`depends_on`), blockers (`blocks`), monotonic release gates (`requires_gate`), verified outcomes (`caused_outcome`), and hardware links | Plain CLI scripts, Priority Scorer, Preflight Gate, MCP tools, **AND** LLMs (compact 40–100 token blocks) |
| **Playbook Memory (FTS5 BM25)** | `lessons`, `lessons_fts`, `briefings` | Human/engineering wisdom: architectural rules, post-mortems, hardware gotchas, and ChatML LoRA training export | Meridian briefings, `foliobridge memory --search`, MCP `memory_search_lessons`, off-host LoRA training |

---

## 2. Zero-VRAM UKS in Action (Web UI & CLI)

![Zero-VRAM UKS and Quarantine Live Screenshot](assets/screenshot_uks_and_gates.png)

### The 6 Node Types & 8 Weighted Edge Types
- **Node Types:** `project`, `task`, `gate`, `lesson`, `resource`, `milestone`
- **Edge Relations:** `is_a`, `part_of`, `depends_on`, `blocks`, `requires_gate`, `caused_outcome`, `uses_runtime`, `overrides`

### Monotonic Non-Overridable Safety Gates
When a project inherits from `class:SoftwareProject` or `class:PublicReleaseProject` via `is_a` / `part_of`, every safety gate attached to those ancestors (`Sixth-Law DLP Zero Secrets & User Paths`, `Periodic Audit Verdict GO`, `Zero Open Security Alerts Before Tag`, `Automated Test Coverage Verified`) is **monotonic (`monotonic_safe = 1`)**.

Even if an agent proposes an `overrides` edge trying to disable a safety gate, FolioBridge's `effective_gates()` engine **ignores the override and raises a compliance warning**.

### Anti-Poisoning Quarantine (Why AI Agents Can Never Corrupt Your Truth)
- **Only deterministic verifiers** (`scanner`, `preflight`, `verifier:mcp_evidence`, `verifier:ui_evidence`) and **explicit human operator approvals** can write directly to active `uks_edges`.
- When an LLM or external MCP agent calls `uks_propose_link`, the link lands in **`uks_proposals` (Quarantine)** — active graph edges stay 100% untouched until you click **`Approve & Promote`** (or **`Reject`**) in the Web UI or CLI!

### Step-by-Step: Using UKS From the Web UI
1. Open the Control Center (`http://127.0.0.1:8765/`) and click **`Zero-VRAM UKS & Gates`**.
2. Pick any project (e.g., `project:AtlasAPI`) and click **`Query 2-Hop Subgraph`** to see its inherited monotonic safety gates and live 2-hop graph edges (`< 5 ms`, `0 MB VRAM`).
3. On the right panel (**Anti-Poisoning Quarantine**), review any pending link proposals submitted by coding agents and click **`Approve & Promote`** or **`Reject`**.
4. Want to queue a new dependency link (e.g., `project:PulseCLI --depends_on--> project:AtlasAPI`)? Fill out **Propose New UKS Link** and click **`Submit to Quarantine`** (then approve it to immediately watch `AtlasAPI`'s Force Multiplier score update on `/overview/`!).

### Step-by-Step: Using UKS From the CLI
```bash
# View node, edge, and pending proposal totals
foliobridge uks stats

# Traverse 2 hops around a project
foliobridge uks query project:AtlasAPI --hops 2

# Check effective inherited safety gates for a project
foliobridge uks gates AtlasAPI

# Propose a link into quarantine (never mutates active edges directly)
foliobridge uks propose project:PulseCLI depends_on project:AtlasAPI --rationale "CLI calls AtlasAPI endpoints"

# Review pending proposals and approve/reject
foliobridge uks proposals --status pending
foliobridge uks approve 1
# or: foliobridge uks reject 1
```

---

## 3. Playbook Memory (SQLite FTS5) & MCP Lesson Quarantine

![Playbook Memory Live Screenshot](assets/screenshot_playbook_memory.png)

Every hard-won engineering lesson you approve becomes searchable in milliseconds via SQLite FTS5 BM25 — and automatically shows up in future Meridian briefings and MCP `memory_search_lessons` calls!

### Step-by-Step: Managing Playbook Memory in the Web UI
1. Click the **`Playbook Memory`** tab in the Control Center (`/`).
2. **Search lessons:** Type keywords like `WIP`, `DLP`, `audit`, or `VRAM` and click **`Search`**.
3. **Add an approved lesson:** Write clear guidance, pick a project (or `Portfolio-wide`) and category (`prosperity`, `priority`, `architecture`, `security`, `hardware`, `delivery`, `governance`, `retrospective`), and click **`Save Lesson`**.
4. **Review Quarantined MCP Lessons:** Whenever an external coding agent calls `memory_record_lesson`, FolioBridge **forces `approved = 0`** (quarantine) so a prompt-injected agent can never poison Meridian's memory. Click **`Approve`** to promote useful lessons into active FTS5 search, or **`Reject`** to delete them permanently.
5. **Export for Off-Host LoRA Fine-Tuning:** Watch the **`LoRA: n/50`** readiness pill; click **`Export ChatML JSONL`** anytime to download a clean, DLP-verified `.jsonl` dataset ready for off-host QLoRA fine-tuning.

### Step-by-Step: Managing Playbook Memory From the CLI
```bash
# Inspect approved/pending counts and LoRA readiness
foliobridge memory

# Record an operator-approved lesson (Sixth-Law DLP guarded)
foliobridge memory --add "Always verify exit evidence before marking a milestone task done." --category delivery

# Search approved lessons via FTS5 BM25
foliobridge memory --search "exit evidence"

# Review quarantined lessons submitted by MCP agents
foliobridge memory --pending
foliobridge memory --approve 5
# or: foliobridge memory --reject 5

# Export DLP-verified ChatML JSONL
foliobridge memory --export
```

**Next Step:** Size and connect your local GPU or cloud AI safely in **[Hardware-Aware Local AI](Hardware-Aware-Local-AI)** →
