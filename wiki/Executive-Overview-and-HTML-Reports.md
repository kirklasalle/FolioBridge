# Executive Overview & Printable HTML Reports (`/overview/`)

![Executive Overview Live Screenshot](assets/screenshot_executive_overview.png)

While the Control Center (`/`) is for day-to-day execution, the **Executive Overview** (`http://127.0.0.1:8765/overview/`) is your plain-English big-picture lens: *"Across all my repos, what matters most right now, why is it ranked #1, what are the exact next steps, and what prompt should I hand to my coding agent?"*

---

## 1. What You See on `/overview/`

1. **Top Executive Summary & Breakdown Banner:**
   - Highlights your **#1 highest-leverage project** right at the top (`Start here: #1 Priority is ...`) with its very next concrete action.
   - Shows portfolio-wide KPIs: Total Projects, Priority Focus count, Automated Tests, Total LOC, live WIP Guard, and Open Security Alerts.
2. **Transparent Priority Score Ranking Chart (Zero-CDN):**
   - Pure CSS visual comparison bars ranking every repository side-by-side (`Priority` amber-emerald, `Core` emerald-cyan, `R&D` indigo, `Consolidated` slate) with exact numeric scores.
3. **Instant Filter Pills & Search Bar:**
   - Filter by tier (`All Projects`, `Priority Focus`, `Core Active`, `R&D`, `Consolidated`) or type any keyword to filter across project names, summaries, next steps, and inherited UKS safety gates.
4. **Priority Projects on Top, Full Breakdown Below:**
   - Every project card clearly displays:
     - **Plain-English Summary** and current lifecycle status
     - **`Why ranked here:`** human-readable badges (e.g., *Near finish line*, *Force multiplier unblocking 3 downstream items*, *1 open security alert*)
     - **`Inherited UKS Safety Gates:`** non-overridable release rules inherited through the knowledge graph
     - **Transparent 5-Factor Breakdown Bars** (`Impact`, `Finish Proximity`, `UKS Force Multiplier`, `Health`, `Cleanliness`)
     - **Numbered Suggested Next Steps**
     - **Suggested Handoff Prompt** + 1-click **`Copy Prompt`** button!

---

## 2. How the Transparent 5-Factor Priority Model Works

FolioBridge **never** uses a mystery black-box score. Every project receives an explainable `0–100` score computed deterministically from five real signals:

| Factor | Default Weight | What It Measures | Why It Matters for Indie Devs |
| :--- | :---: | :--- | :--- |
| **Impact** | **30%** | Market/user readiness & strategic value | Focuses energy on high-leverage products |
| **Finish-Line Proximity** | **25%** | Lifecycle stage, tests, CI, and Spec-Kit specs | A 90%-done project creates zero value until it ships — finish near-launch flagships first! |
| **UKS Force Multiplier** | **20%** | Real downstream projects/tasks in UKS that `depends_on` or are `blocked` by this repo | Unblocking a shared core library accelerates 3 other projects automatically |
| **Health** | **15%** | Automated test coverage, README, CI, git history | Rewards sustainable engineering quality |
| **Cleanliness / Risk Posture** | **10%** | Clean security posture (`-22` per open security alert, `-10` per upstream blocker) | Surfaces alerts cleanly so nothing ships broken |

### Tier Thresholds
- **Priority Focus (`>= 76.0`):** Pinned at the very top — start here.
- **Core Active (`60.0 – 75.9`):** Healthy ongoing builds.
- **R&D / Incubation (`< 60.0`):** Early prototypes and experiments.
- **Consolidated / Archived:** Automatically capped below active tiers so merged repos don't clutter your focus queue.

### Customizing Your Founder Weights (`workspace.json`)
You own the prioritization formula! Open `.foliobridge/workspace.json` and tune `priority_weights` anytime (FolioBridge auto-normalizes them to `1.0`):

```json
{
  "priority_weights": {
    "impact": 0.40,
    "finish_proximity": 0.30,
    "force_multiplier": 0.15,
    "health": 0.10,
    "risk_penalty": 0.05
  }
}
```
Reload `/overview/` and your entire portfolio re-ranks instantaneously!

---

## 3. Using Suggested Handoff Prompts With Any Coding Agent

Every project card includes a ready-to-paste **Principal-Engineer Handoff Prompt** grounded in real verified numbers and inherited UKS safety gates:

1. Click **`Copy Prompt`** on the project you want to work on (or run `foliobridge priority --project AtlasAPI` in the terminal).
2. Paste it straight into **Claude Code**, **Cursor**, **Antigravity**, **Windsurf**, or your local LLM session.
3. Your agent immediately knows the exact test count, health score, open alerts, non-overridable UKS gates, and numbered steps — eliminating 20 minutes of context rebuilding after every window switch!

---

## 4. Generating Standalone Printable HTML Project Reports

![Standalone Printable HTML Report Live Screenshot](assets/screenshot_html_report.png)

Need an offline snapshot for a weekly review, co-founder sync, client update, or personal archive? FolioBridge exports a **100% self-contained, Zero-CDN HTML5 Project Report & Status** file with built-in print/PDF styling (`@media print`) and working **Copy Prompt** buttons!

### Method 1 — From the Web UI (1 Click)
- Click **`Generate Project Report & Status (HTML)`** (downloads `FolioBridge_Project_Report_YYYY-MM-DD.html`).
- Or click **`Open Printable Report`** (`/api/report/html`) to view in a new tab and click **`Print / Save PDF`**.

### Method 2 — From the CLI
```bash
# Write a standalone HTML report to disk
foliobridge report --out FolioBridge_Project_Report.html

# Or target a specific workspace
foliobridge report --workspace /path/to/your/projects --out weekly_status.html
```

### Method 3 — From the Launcher Menu
- Windows: run `scripts\foliobridge-menu.bat` → press **`6`** (generates the HTML report and opens it automatically!).
- macOS/Linux: run `bash scripts/foliobridge-menu.sh` → press **`6`**.

> **Privacy Guarantee:** Every dynamic string in the HTML report is strictly HTML-escaped (XSS-safe) and passed through `redact_user_home()` so raw local user paths never leak into shared reports.

**Next Step:** Build ironclad quality into every milestone with the **[Periodic Audit Cycle](Periodic-Audit-Cycle)** →
