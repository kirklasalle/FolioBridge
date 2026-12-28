"""Build the Zero-CDN interactive GitHub Pages live demo site from FolioBridge's real demo engine."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from foliobridge import __version__  # noqa: E402
from foliobridge.config import load_workspace_config  # noqa: E402
from foliobridge.engines.grounded import load_snapshot  # noqa: E402
from foliobridge.memory import memory_stats  # noqa: E402
from foliobridge.priority import rank_portfolio_projects  # noqa: E402
from foliobridge.report import generate_project_status_report_html  # noqa: E402
from foliobridge.scanner import init_demo_workspace  # noqa: E402
from foliobridge.tasks import list_tasks  # noqa: E402
from foliobridge.uks import uks_stats  # noqa: E402

_STATIC_DEMO_JS = r"""/* FolioBridge GitHub Pages Interactive Demo — Zero-CDN XSS-Safe Client */
(() => {
  'use strict';

  const TIER_LABELS = {
    priority: { label: 'Priority Focus', chip: 'warn' },
    core: { label: 'Core Active', chip: 'ok' },
    rd: { label: 'R&D / Incubation', chip: 'indigo' },
    merged: { label: 'Consolidated', chip: '' },
  };

  const dataEl = document.getElementById('demoData');
  const demo = dataEl ? JSON.parse(dataEl.textContent || '{}') : {};
  const allProjects = demo.projects || [];
  let activeTier = 'all';

  const $ = (id) => document.getElementById(id);

  function showToast(msg) {
    const el = $('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    window.clearTimeout(showToast._t);
    showToast._t = window.setTimeout(() => el.classList.remove('show'), 2400);
  }

  function clearEl(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function mk(tag, attrs = {}, text = null) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') el.className = v;
      else if (v !== null && v !== undefined) el.setAttribute(k, String(v));
    }
    if (text !== null) el.textContent = String(text);
    return el;
  }

  function buildCard(p) {
    const tierInfo = TIER_LABELS[p.tier] || { label: p.tier, chip: '' };
    const card = mk('article', { class: `project-card tier-${p.tier}` });

    const head = mk('div', { class: 'panel-head', style: 'margin-bottom:10px;' });
    const left = mk('div');
    const pills = mk('div', { class: 'form-row', style: 'margin:0 0 6px; gap:6px;' });
    pills.appendChild(mk('span', { class: 'chip mono' }, `#${p.rank}`));
    pills.appendChild(mk('span', { class: `chip ${tierInfo.chip}` }, tierInfo.label));
    pills.appendChild(mk('span', { class: 'chip' }, p.status));
    if (p.primary_language) pills.appendChild(mk('span', { class: 'chip' }, p.primary_language));
    pills.appendChild(
      mk('span', { class: `chip ${p.security_alerts > 0 ? 'danger' : 'ok'}` },
        p.security_alerts > 0 ? `${p.security_alerts} Alert(s)` : '0 Alerts')
    );
    left.appendChild(pills);
    left.appendChild(mk('h3', { style: 'margin:0; font-size:1.2rem;' }, p.name));
    head.appendChild(left);

    const scoreBox = mk('div', { style: 'text-align:right;' });
    scoreBox.appendChild(
      mk('div', { class: 'kpi-val', style: 'color:var(--amber);' }, Number(p.priority_score).toFixed(1))
    );
    scoreBox.appendChild(mk('div', { class: 'kpi-lbl' }, `Priority Score · ${(p.tests || 0).toLocaleString()} tests`));
    head.appendChild(scoreBox);
    card.appendChild(head);

    card.appendChild(mk('p', { style: 'margin:0 0 8px; font-size:0.95rem;' }, p.summary || p.tagline || p.name));

    const whyRow = mk('div', { class: 'form-row', style: 'margin:0 0 8px; gap:6px;' });
    whyRow.appendChild(mk('strong', { class: 'small' }, 'Why ranked here:'));
    for (const r of p.why_ranked_here || []) whyRow.appendChild(mk('span', { class: 'chip' }, r));
    card.appendChild(whyRow);

    const gates = (p.uks && p.uks.effective_gates) || [];
    const gateRow = mk('div', { class: 'form-row', style: 'margin:0 0 10px; gap:6px;' });
    gateRow.appendChild(mk('strong', { class: 'small' }, 'Inherited UKS Safety Gates:'));
    if (gates.length) {
      for (const g of gates) gateRow.appendChild(mk('span', { class: 'chip ok' }, g));
    } else {
      gateRow.appendChild(mk('span', { class: 'small muted' }, 'None attached'));
    }
    card.appendChild(gateRow);

    const f = p.factors || {};
    const fGrid = mk('div', { class: 'factors-grid' });
    for (const [label, val] of [
      ['Impact', f.impact ?? 0],
      ['Finish Proximity', f.finish_proximity ?? 0],
      ['UKS Force Multiplier', f.force_multiplier ?? 0],
      ['Health', f.health ?? 0],
      ['Cleanliness', f.cleanliness ?? 0],
    ]) {
      const fBox = mk('div', { class: 'factor-box' });
      const top = mk('div', { class: 'factor-top' });
      top.appendChild(mk('span', { class: 'muted' }, label));
      top.appendChild(mk('strong', {}, String(Math.round(Number(val)))));
      const track = mk('div', { class: 'bar-track' });
      track.appendChild(mk('div', {
        class: `bar-fill tier-${p.tier}`,
        style: `width:${Math.max(0, Math.min(100, Math.round(Number(val))))}%`,
      }));
      fBox.appendChild(top);
      fBox.appendChild(track);
      fGrid.appendChild(fBox);
    }
    card.appendChild(fGrid);

    card.appendChild(
      mk(
        'h4',
        { style: 'margin:12px 0 6px; font-size:0.86rem; color:var(--amber); text-transform:uppercase;' },
        'Suggested Next Steps'
      )
    );
    const ol = mk('ol', { class: 'steps-list' });
    for (const step of p.next_steps || []) ol.appendChild(mk('li', {}, step));
    card.appendChild(ol);

    const pHead = mk('div', { class: 'panel-head', style: 'margin:14px 0 6px;' });
    pHead.appendChild(
      mk(
        'h4',
        { style: 'margin:0; font-size:0.86rem; color:var(--amber); text-transform:uppercase;' },
        'Suggested Handoff Prompt'
      )
    );
    const copyBtn = mk('button', { type: 'button', class: 'btn btn-xs btn-amber' }, 'Copy Prompt');
    copyBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(p.suggested_prompt || '');
        copyBtn.textContent = 'Copied!';
        showToast(`Copied prompt for ${p.name}`);
        window.setTimeout(() => { copyBtn.textContent = 'Copy Prompt'; }, 1400);
      } catch {
        showToast('Select text inside the box to copy');
      }
    });
    pHead.appendChild(copyBtn);
    card.appendChild(pHead);
    card.appendChild(mk('pre', { class: 'code-box' }, p.suggested_prompt || ''));

    return card;
  }

  function renderProjects() {
    const q = (($('demoSearch') && $('demoSearch').value) || '').trim().toLowerCase();
    const visible = allProjects.filter((p) => {
      if (activeTier !== 'all' && p.tier !== activeTier) return false;
      if (!q) return true;
      const hay = [
        p.name,
        p.summary,
        p.status,
        ...(p.next_steps || []),
        ...((p.uks && p.uks.effective_gates) || []),
      ].join(' ').toLowerCase();
      return hay.includes(q);
    });
    const pri = visible.filter((p) => p.tier === 'priority');
    const rest = visible.filter((p) => p.tier !== 'priority');

    $('priorityCountChip').textContent = `${pri.length} Priority`;
    $('otherCountChip').textContent = `${rest.length} Other`;
    const priWrap = $('priorityCards');
    const restWrap = $('otherCards');
    clearEl(priWrap);
    clearEl(restWrap);
    if (pri.length) pri.forEach((p) => priWrap.appendChild(buildCard(p)));
    else priWrap.appendChild(mk('p', { class: 'small muted' }, 'No priority-tier projects match this filter.'));
    if (rest.length) rest.forEach((p) => restWrap.appendChild(buildCard(p)));
    else restWrap.appendChild(mk('p', { class: 'small muted' }, 'No additional projects in this filter.'));
  }

  document.addEventListener('DOMContentLoaded', () => {
    const kpiGrid = $('demoKpiGrid');
    if (kpiGrid && demo.kpis) {
      clearEl(kpiGrid);
      for (const [val, lbl] of demo.kpis) {
        const c = mk('div', { class: 'kpi-card' });
        c.appendChild(mk('span', { class: 'kpi-val' }, val));
        c.appendChild(mk('span', { class: 'kpi-lbl' }, lbl));
        kpiGrid.appendChild(c);
      }
    }
    const chart = $('demoChart');
    if (chart) {
      clearEl(chart);
      for (const p of allProjects) {
        const row = mk('div', { class: 'chart-row' });
        row.appendChild(mk('strong', {}, `#${p.rank} ${p.name}`));
        const track = mk('div', { class: 'bar-track' });
        track.appendChild(mk('div', {
          class: `bar-fill tier-${p.tier}`,
          style: `width:${Math.max(4, Math.min(100, Math.round(Number(p.priority_score))))}%`,
        }));
        row.appendChild(track);
        row.appendChild(mk('span', { class: 'chip mono' }, Number(p.priority_score).toFixed(1)));
        chart.appendChild(row);
      }
    }
    document.querySelectorAll('.tier-filter').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeTier = btn.getAttribute('data-tier') || 'all';
        document.querySelectorAll('.tier-filter').forEach((b) => b.classList.toggle('active', b === btn));
        renderProjects();
      });
    });
    const s = $('demoSearch');
    if (s) s.addEventListener('input', renderProjects);

    const copyQuick = $('copyQuickstartBtn');
    if (copyQuick) {
      copyQuick.addEventListener('click', async () => {
        const txt = ($('quickstartCode') && $('quickstartCode').textContent) || '';
        try {
          await navigator.clipboard.writeText(txt.trim());
          showToast('Quickstart commands copied!');
        } catch {
          showToast('Select the commands to copy');
        }
      });
    }
    renderProjects();
  });
})();
"""


def build_pages_site(out_dir: Path) -> dict[str, Any]:
    """Generate the complete static GitHub Pages interactive demo into out_dir."""
    out = out_dir.resolve()
    if out.exists():
        shutil.rmtree(out)
    assets_out = out / "assets"
    assets_out.mkdir(parents=True, exist_ok=True)

    # Copy Film Noir CSS + artwork + 20s pitch video
    shutil.copy2(SRC_DIR / "foliobridge" / "ui" / "styles.css", assets_out / "styles.css")
    docs_assets = REPO_ROOT / "docs" / "assets"
    for fname in (
        "banner_noir.png",
        "control_center_noir.png",
        "arch_uks_noir.png",
        "mcp_bridge_noir.png",
        "audit_cycle_noir.png",
        "security_dlp_noir.png",
        "hardware_silicon_noir.png",
        "foliobridge_pitch_20s_noir.mp4",
    ):
        src_f = docs_assets / fname
        if src_f.is_file():
            shutil.copy2(src_f, assets_out / fname)

    (assets_out / "demo.js").write_text(_STATIC_DEMO_JS, encoding="utf-8")

    # Run real FolioBridge demo engine in an isolated temp dir to populate live JSON + standalone report
    with tempfile.TemporaryDirectory(prefix="fb_pages_") as tmp:
        ws = Path(tmp) / "demo"
        init_demo_workspace(ws)
        cfg = load_workspace_config(ws)
        snap = load_snapshot(cfg)
        projects_raw = snap.get("projects") or {}
        ranked = rank_portfolio_projects(snap, db_path=cfg.db_path, weights=cfg.priority_weights)
        for item in ranked:
            meta = projects_raw.get(item["key"]) or {}
            item["tagline"] = meta.get("tagline") or ""
            item["summary"] = meta.get("summary") or meta.get("tagline") or ""
            item["loc"] = int(meta.get("loc") or 0)
            item["primary_language"] = meta.get("primary_language") or meta.get("cluster") or "Mixed"

        t_res = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit, default_owner=cfg.operator_name)
        tm = t_res["metrics"]
        u_st = uks_stats(cfg.db_path)
        m_st = memory_stats(cfg.db_path)
        report_html = generate_project_status_report_html(cfg)

    (out / "report.html").write_text(report_html, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    total_loc = sum(p["loc"] for p in ranked)
    total_tests = sum(p["tests"] for p in ranked)
    total_alerts = sum(p["security_alerts"] for p in ranked)
    pri_count = sum(1 for p in ranked if p["tier"] == "priority")

    demo_payload = {
        "version": __version__,
        "projects": ranked,
        "kpis": [
            [str(len(ranked)), "Tracked Projects"],
            [str(pri_count), "Priority Focus"],
            [f"{total_tests:,}", "Automated Tests"],
            [f"{total_loc:,}", "Lines of Code"],
            [f"{tm['wip_count']} / {tm['wip_limit']}", "WIP Guard"],
            [f"{u_st['nodes']}N / {u_st['edges']}E", f"UKS · {m_st['approved_lessons']} Lessons"],
            [str(total_alerts), "Security Alerts"],
        ],
    }
    safe_json = json.dumps(demo_payload, ensure_ascii=False).replace("</", "<\\/")

    index_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>FolioBridge v{__version__} — Interactive Live Demo</title>
  <meta
    name="description"
    content="Zero-dependency local-first AI Project Manager: UKS graph, WIP Guard, MCP server, and HTML reports."
  >
  <link rel="stylesheet" href="assets/styles.css">
</head>
<body>
  <header class="topbar">
    <div class="brand-group">
      <div class="brand-mark" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 64 64" fill="none">
          <path
            d="M10 46 L24 18 L34 36 L44 20 L54 46"
            stroke="#10b981"
            stroke-width="6"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <circle cx="24" cy="18" r="5" fill="#f59e0b"/>
          <circle cx="44" cy="20" r="5" fill="#f59e0b"/>
        </svg>
      </div>
      <div>
        <h1 class="brand-title">FolioBridge v{__version__}</h1>
        <span class="brand-sub">Interactive Static Demo · 0 Pip Deps · 0 CDNs · Apache-2.0</span>
      </div>
    </div>
    <nav class="nav-links" aria-label="Primary links">
      <a class="nav-pill" href="https://github.com/kirklasalle/FolioBridge"
        target="_blank" rel="noopener">GitHub Repo</a>
      <a class="nav-pill" href="https://github.com/kirklasalle/FolioBridge/wiki"
        target="_blank" rel="noopener">Illustrated Wiki</a>
      <a class="nav-pill" href="report.html" target="_blank" rel="noopener">Open Printable Report</a>
      <a class="nav-pill primary" href="report.html" download="FolioBridge_Demo_Report.html">Download HTML Report</a>
    </nav>
  </header>

  <main class="overview-shell">
    <section class="hero-banner">
      <div class="split-2" style="align-items:center;">
        <div>
          <span class="chip warn" style="margin-bottom:10px;">v{__version__} PUBLIC LAUNCH · APACHE-2.0</span>
          <h1>A local-first project manager for indie devs juggling way too many repos.</h1>
          <p class="muted" style="margin:10px 0 14px;">
            Zero cloud accounts. Zero Docker. Zero pip dependencies. Just Python 3.11+ stdlib,
            Zero-VRAM SQLite UKS graph memory, a WIP &le; 3 Focus Guard, a 12-tool native MCP
            server, and printable HTML status reports with copyable handoff prompts.
          </p>
          <div class="form-row" style="margin:0 0 12px;">
            <a class="btn btn-amber" href="https://github.com/kirklasalle/FolioBridge"
              target="_blank" rel="noopener">Clone on GitHub</a>
            <a class="btn btn-emerald" href="report.html"
              target="_blank" rel="noopener">Inspect Generated HTML Report</a>
            <button type="button" class="btn" id="copyQuickstartBtn">Copy 30s Quickstart</button>
          </div>
          <pre class="code-box" id="quickstartCode">git clone https://github.com/kirklasalle/FolioBridge.git
cd FolioBridge
PYTHONPATH=src python -m foliobridge demo
PYTHONPATH=src python -m foliobridge serve --open</pre>
        </div>
        <div>
          <video
            controls
            playsinline
            preload="metadata"
            poster="assets/banner_noir.png"
            style="width:100%; border-radius:10px; border:1px solid var(--border); background:#05070c;"
          >
            <source src="assets/foliobridge_pitch_20s_noir.mp4" type="video/mp4">
            Your browser does not support HTML5 video.
          </video>
          <p class="small muted" style="margin:6px 0 0; text-align:center;">
            20-Second Film Noir Launch Pitch (720p · Local-First · Zero-VRAM UKS · Native MCP)
          </p>
        </div>
      </div>
      <div class="kpi-grid" id="demoKpiGrid" style="margin-top:18px; margin-bottom:0;"></div>
    </section>

    <section class="panel" style="margin-bottom:20px;">
      <div class="panel-head">
        <h2>Live 5-Project Demo — Transparent Priority Score Ranking</h2>
        <span class="small muted">
          Generated from <code>foliobridge demo</code> + <code>rank_portfolio_projects()</code>
        </span>
      </div>
      <div class="chart-list" id="demoChart"></div>
    </section>

    <div class="form-row" style="margin-bottom:16px;">
      <button type="button" class="tab-btn active tier-filter" data-tier="all">All Projects</button>
      <button type="button" class="tab-btn tier-filter" data-tier="priority">Priority Focus</button>
      <button type="button" class="tab-btn tier-filter" data-tier="core">Core Active</button>
      <button type="button" class="tab-btn tier-filter" data-tier="rd">R&amp;D</button>
      <button type="button" class="tab-btn tier-filter" data-tier="merged">Consolidated</button>
      <input class="input grow" id="demoSearch" type="search" placeholder="Filter projects, UKS gates, or next steps…">
    </div>

    <section>
      <div class="panel-head">
        <h2>Priority Projects (Start Here)</h2>
        <span class="chip warn" id="priorityCountChip">0 Priority</span>
      </div>
      <div id="priorityCards"></div>
    </section>

    <section style="margin-top:24px;">
      <div class="panel-head">
        <h2>Full Portfolio Breakdown</h2>
        <span class="chip" id="otherCountChip">0 Other</span>
      </div>
      <div id="otherCards"></div>
    </section>
  </main>

  <script id="demoData" type="application/json">{safe_json}</script>
  <div class="toast" id="toast" role="status" aria-live="polite"></div>
  <script src="assets/demo.js" defer></script>
</body>
</html>
"""
    (out / "index.html").write_text(index_html, encoding="utf-8")
    return {
        "ok": True,
        "out_dir": str(out),
        "files": sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build FolioBridge static GitHub Pages interactive demo.")
    parser.add_argument("--out", default="_site", help="Output directory (default: _site)")
    args = parser.parse_args(argv)
    res = build_pages_site(Path(args.out))
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
