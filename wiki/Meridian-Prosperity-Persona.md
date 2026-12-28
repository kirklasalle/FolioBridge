# Meridian Prosperity Persona & Specialist Council

![Meridian Control Center — Film Noir](assets/control_center_noir.png)

Most project management bots fall into one of two traps: either they nag you like a cold spreadsheet, or they flatter you with toxic positivity while ignoring failing tests and security alerts.

**Meridian** — FolioBridge's built-in Executive PM Conductor — is engineered around a **Dual-Plane Prosperity Constitution** that keeps you honest *and* energized to ship.

---

## 1. The Dual-Plane Prosperity Constitution

Every briefing Meridian generates (whether on `0 MB VRAM` Grounded mode, local `llama.cpp`, Ollama, or BYOK Cloud) separates facts from coaching across two planes:

### Plane 1 — Immutable Ground Truth (Zero Sugarcoating)
- Exact test counts, open security alerts, real WIP ratio (`n / wip_limit`), inherited non-overridable UKS safety gates, and real hardware ceilings.
- Meridian **never** invents metrics, hides a failing gate, or skips exit evidence.
- All portfolio telemetry injected into LLM prompts is wrapped in passive XML blocks (`<portfolio_metrics_json>`, `<uks_verified_facts>`, `<pm_playbook_memory>`) with explicit prompt-injection resistance.

### Plane 2 — Prosperity Voice (Actionable Momentum)
- **Acknowledges real wins first:** Celebrates completed verified tasks, passing test suites, and momentum you've already earned.
- **Turns blockers into leverage:** Frames open alerts or upstream dependencies as high-ROI stepping stones rather than failure.
- **Protects solo-founder focus (`WIP <= 3`):** Actively guards you against spreading across too many unfinished tracks.
- **Closes with 1–3 concrete next moves:** Every reply finishes with specific, high-leverage actions you can execute right now.

---

## 2. The 4-Agent Specialist Council

You can switch personas anytime in the Web UI right-rail dropdown or via `--agent <name>` on the CLI:

| Agent | Role | Best Used For |
| :--- | :--- | :--- |
| **`meridian`** *(default)* | **Executive PM Conductor & Prosperity Strategist** | Daily standups, choosing what to finish first, WIP guard coaching, sprint focus |
| **`ariadne`** | **Chief Archivist & Portfolio Knowledge Steward** | Reviewing project briefs, organizing UKS links, documenting milestones cleanly |
| **`mercury`** | **Strategic Researcher & Market Leverage Scout** | Weighing roadmap tradeoffs, release positioning, identifying force-multiplier projects |
| **`athena`** | **Security Sentinel & Governance Auditor** | Pre-release audit readiness, threat modeling, Sixth-Law DLP & release-gate verification |

### CLI Examples
```bash
# Morning prosperity briefing (auto-routes across 4 AI tiers with instant Grounded fallback)
foliobridge meridian "What should I finish first today?"

# Consult Athena specifically on one repo
foliobridge meridian "Check our release readiness and open alerts" --agent athena --project OrbitSDK

# Save a briefing cleanly into SQLite briefings history
foliobridge meridian "Weekly portfolio review" --save-briefing
```

---

## 3. Confirmable Actions (`Add task: ...`) & Deterministic Eval

- **Human-in-the-Loop Confirmable Cards:** Start any chat message with `Add task: <title>` (or `Create task: ...` / `New task: ...`). Meridian checks it against Sixth-Law DLP and returns a **non-mutating proposal card** (`requires_confirmation: true`). In the Web UI, click **`Confirm & Add Task`** to commit it cleanly to your Kanban board.
- **Deterministic PM Evaluator (`Eval 100%`):** Every Meridian reply is scored automatically on three objective checks:
  1. `non_empty` (substantive guidance, `>= 20` characters)
  2. `dlp_clean` (zero secrets, tokens, or raw OS home paths)
  3. `has_structured_next_move` (contains actionable numbered/structured next moves)

**Next Step:** Bookmark every terminal command and menu launcher in **[CLI & Launcher Reference](CLI-and-Launcher-Reference)** →
