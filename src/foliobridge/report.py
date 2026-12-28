"""Standalone Zero-CDN printable HTML Project Report & Status generator for FolioBridge."""

from __future__ import annotations

import html
import re
from datetime import UTC, datetime
from typing import Any

from .config import WorkspaceConfig
from .dlp import redact_user_home
from .engines.grounded import load_snapshot
from .memory import memory_stats
from .priority import rank_portfolio_projects
from .tasks import list_tasks
from .uks import uks_stats

_TIER_META: dict[str, tuple[str, str]] = {
    "priority": ("Priority Focus", "tier-priority"),
    "core": ("Core Active", "tier-core"),
    "rd": ("R&D / Incubation", "tier-rd"),
    "merged": ("Consolidated / Archived", "tier-merged"),
}


def _esc(val: Any) -> str:
    return html.escape(redact_user_home(str(val or "")), quote=True)


def _render_project_card(proj: dict[str, Any], raw_meta: dict[str, Any]) -> str:
    tier_label, tier_cls = _TIER_META.get(proj["tier"], ("Active", "tier-core"))
    summary = raw_meta.get("summary") or raw_meta.get("tagline") or f"{proj['name']} ({proj['status']})"
    tagline = raw_meta.get("tagline") or ""
    factors = proj.get("factors") or {}
    uks = proj.get("uks") or {}
    gates = uks.get("effective_gates") or []
    deps = uks.get("downstream_dependents") or []
    reasons = proj.get("why_ranked_here") or []
    steps = proj.get("next_steps") or []
    prompt_text = proj.get("suggested_prompt") or ""
    alerts = int(proj.get("security_alerts") or 0)
    tests = int(proj.get("tests") or 0)
    loc = int(raw_meta.get("loc") or 0)
    lang = raw_meta.get("primary_language") or raw_meta.get("cluster") or "Mixed"

    reasons_html = "".join(f"<span class='chip'>{_esc(r)}</span>" for r in reasons)
    gates_html = (
        "".join(f"<span class='chip chip-gate'>{_esc(g)}</span>" for g in gates)
        if gates
        else "<span class='muted'>No explicit UKS gates attached</span>"
    )
    steps_html = "".join(f"<li>{_esc(s)}</li>" for s in steps)
    alert_cls = "badge-danger" if alerts > 0 else "badge-ok"
    alert_text = f"{alerts} open alert(s)" if alerts > 0 else "0 security alerts"
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "-", str(proj["key"])).strip("-") or "project"
    prompt_id = f"prompt-{safe_slug}"

    factor_rows = "".join(
        (
            f"<div class='factor-item'><span>{_esc(lbl)}</span>"
            "<div class='bar-track'>"
            f"<div class='bar-fill' style='width:{min(100, max(0, int(round(val))))}%'></div>"
            "</div>"
            f"<strong>{val:.0f}</strong></div>"
        )
        for lbl, val in (
            ("Impact", float(factors.get("impact", 0))),
            ("Finish Proximity", float(factors.get("finish_proximity", 0))),
            ("Force Multiplier", float(factors.get("force_multiplier", 0))),
            ("Health", float(factors.get("health", 0))),
            ("Cleanliness", float(factors.get("cleanliness", 0))),
        )
    )

    extra_line = f"<p class='tagline'>{_esc(tagline)}</p>" if tagline and tagline != summary else ""
    dep_note = (
        f" · Unblocks <strong>{len(deps)}</strong> downstream item(s)"
        if deps
        else ""
    )

    return f"""
    <article class="project-card {tier_cls}">
      <header class="card-head">
        <div>
          <span class="rank-pill">#{int(proj['rank'])}</span>
          <span class="tier-pill {tier_cls}">{_esc(tier_label)}</span>
          <h3>{_esc(proj['name'])}</h3>
        </div>
        <div class="score-box">
          <span class="score-val">{proj['priority_score']:.1f}</span>
          <span class="score-lbl">Priority Score</span>
        </div>
      </header>

      <div class="meta-strip">
        <span><strong>Status:</strong> {_esc(proj['status'])}</span>
        <span><strong>Stack:</strong> {_esc(lang)}</span>
        <span><strong>LOC:</strong> {loc:,}</span>
        <span><strong>Tests:</strong> {tests:,}</span>
        <span class="{alert_cls}">{_esc(alert_text)}</span>
        <span>{dep_note}</span>
      </div>

      <p class="summary">{_esc(summary)}</p>
      {extra_line}

      <div class="why-row"><strong>Why ranked here:</strong> {reasons_html}</div>
      <div class="gates-row"><strong>Inherited UKS Safety Gates:</strong> {gates_html}</div>

      <div class="factors-grid">{factor_rows}</div>

      <div class="section-block">
        <h4>Suggested Next Steps</h4>
        <ol class="steps-list">{steps_html}</ol>
      </div>

      <div class="section-block prompt-block">
        <div class="prompt-head">
          <h4>Suggested Handoff Prompt</h4>
          <button type="button" class="copy-btn" data-target="{prompt_id}">Copy Prompt</button>
        </div>
        <pre id="{prompt_id}" class="prompt-pre">{_esc(prompt_text)}</pre>
      </div>
    </article>
    """


def generate_project_status_report_html(cfg: WorkspaceConfig) -> str:
    """Build a self-contained, Zero-CDN, printable HTML Project Report & Status document."""
    snap = load_snapshot(cfg)
    projects_raw = snap.get("projects") or {}
    ranked = rank_portfolio_projects(snap, db_path=cfg.db_path, weights=cfg.priority_weights)
    tasks_res = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit, default_owner=cfg.operator_name)
    t_metrics = tasks_res["metrics"]
    u_stats = uks_stats(cfg.db_path)
    m_stats = memory_stats(cfg.db_path)

    now_utc = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    total_loc = sum(int((projects_raw.get(p["key"]) or {}).get("loc") or 0) for p in ranked)
    total_tests = sum(int(p.get("tests") or 0) for p in ranked)
    total_alerts = sum(int(p.get("security_alerts") or 0) for p in ranked)
    avg_health = (
        round(sum(float(p["factors"]["health"]) for p in ranked) / len(ranked), 1)
        if ranked
        else 0.0
    )

    priority_projects = [p for p in ranked if p["tier"] == "priority"]
    other_projects = [p for p in ranked if p["tier"] != "priority"]

    # Plain-English Executive Summary table rows
    summary_rows = "".join(
        (
            f"<tr>"
            f"<td><strong>#{int(p['rank'])}</strong></td>"
            f"<td><strong>{_esc(p['name'])}</strong></td>"
            f"<td><span class='tier-pill {_TIER_META.get(p['tier'], ('', 'tier-core'))[1]}'>"
            f"{_esc(_TIER_META.get(p['tier'], (p['tier'], ''))[0])}</span></td>"
            f"<td><strong>{p['priority_score']:.1f}</strong></td>"
            f"<td>{_esc(p['status'])}</td>"
            f"<td>{int(p['tests']):,}</td>"
            f"<td>{int(p['security_alerts'])}</td>"
            f"<td>{_esc((p.get('next_steps') or ['Run tests & audit'])[0])}</td>"
            f"</tr>"
        )
        for p in ranked
    )

    priority_cards = (
        "".join(_render_project_card(p, projects_raw.get(p["key"]) or {}) for p in priority_projects)
        if priority_projects
        else (
            "<p class='muted'>No projects currently scored in the Priority tier (&ge; 76.0). "
            "See full breakdown below.</p>"
        )
    )
    other_cards = (
        "".join(_render_project_card(p, projects_raw.get(p["key"]) or {}) for p in other_projects)
        if other_projects
        else "<p class='muted'>All active projects are already in the Priority Focus section above.</p>"
    )

    wip_status = (
        f"OVER LIMIT ({t_metrics['wip_count']}/{t_metrics['wip_limit']})"
        if t_metrics["wip_over_limit"]
        else f"Healthy ({t_metrics['wip_count']}/{t_metrics['wip_limit']} active)"
    )

    top_focus_line = (
        f"Your #1 priority right now is <strong>{_esc(ranked[0]['name'])}</strong> "
        f"(score {ranked[0]['priority_score']:.1f}) — {_esc((ranked[0].get('next_steps') or [''])[0])}"
        if ranked
        else "Run `foliobridge init <projects_dir>` to populate portfolio projects."
    )

    doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_esc(cfg.workspace_name)} — Project Report &amp; Status (FolioBridge)</title>
  <style>
    :root {{
      --bg: #0b0e14;
      --panel: #131822;
      --panel-2: #182030;
      --border: #263145;
      --text: #e6ecf5;
      --muted: #93a3bc;
      --amber: #f59e0b;
      --emerald: #10b981;
      --indigo: #818cf8;
      --danger: #f87171;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 28px 20px 60px;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      line-height: 1.55;
    }}
    .wrap {{ max-width: 1120px; margin: 0 auto; }}
    .hero {{
      background: linear-gradient(135deg, #131822 0%, #1b2232 100%);
      border: 1px solid var(--border);
      border-top: 3px solid var(--amber);
      border-radius: 12px;
      padding: 24px 28px;
      margin-bottom: 24px;
    }}
    .hero-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }}
    .hero h1 {{ margin: 0 0 6px; font-size: 1.75rem; letter-spacing: -0.02em; }}
    .hero-sub {{ margin: 0; color: var(--muted); font-size: 0.95rem; }}
    .hero-actions {{ display: flex; gap: 10px; }}
    .btn {{
      background: var(--amber);
      color: #0b0e14;
      border: none;
      border-radius: 8px;
      padding: 8px 14px;
      font-weight: 700;
      font-size: 0.85rem;
      cursor: pointer;
    }}
    .btn-ghost {{
      background: transparent;
      color: var(--text);
      border: 1px solid var(--border);
    }}
    .focus-banner {{
      margin-top: 16px;
      padding: 12px 16px;
      border-radius: 8px;
      background: rgba(245, 158, 11, 0.10);
      border-left: 3px solid var(--amber);
      font-size: 0.96rem;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
      gap: 12px;
      margin: 18px 0 8px;
    }}
    .kpi {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
    }}
    .kpi-val {{ font-size: 1.35rem; font-weight: 800; display: block; }}
    .kpi-lbl {{ color: var(--muted); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; }}
    h2.section-title {{
      margin: 30px 0 14px;
      font-size: 1.25rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 8px;
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      font-size: 0.9rem;
    }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }}
    th {{ background: var(--panel-2); color: var(--muted); font-size: 0.78rem; text-transform: uppercase; }}
    .project-card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px 22px;
      margin-bottom: 18px;
      page-break-inside: avoid;
    }}
    .project-card.tier-priority {{ border-left: 4px solid var(--amber); }}
    .project-card.tier-core {{ border-left: 4px solid var(--emerald); }}
    .project-card.tier-rd {{ border-left: 4px solid var(--indigo); }}
    .project-card.tier-merged {{ border-left: 4px solid #64748b; opacity: 0.9; }}
    .card-head {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }}
    .card-head h3 {{ margin: 6px 0 0; font-size: 1.2rem; }}
    .rank-pill {{
      display: inline-block;
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 2px 8px;
      font-weight: 700;
      font-size: 0.8rem;
      margin-right: 6px;
    }}
    .tier-pill {{
      display: inline-block;
      border-radius: 999px;
      padding: 2px 10px;
      font-size: 0.75rem;
      font-weight: 700;
    }}
    .tier-pill.tier-priority {{ background: rgba(245, 158, 11, 0.18); color: var(--amber); }}
    .tier-pill.tier-core {{ background: rgba(16, 185, 129, 0.16); color: var(--emerald); }}
    .tier-pill.tier-rd {{ background: rgba(129, 140, 248, 0.16); color: var(--indigo); }}
    .tier-pill.tier-merged {{ background: rgba(148, 163, 184, 0.16); color: #cbd5e1; }}
    .score-box {{ text-align: right; }}
    .score-val {{ display: block; font-size: 1.45rem; font-weight: 800; color: var(--amber); }}
    .score-lbl {{ font-size: 0.72rem; color: var(--muted); text-transform: uppercase; }}
    .meta-strip {{
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      margin: 12px 0;
      font-size: 0.86rem;
      color: var(--muted);
    }}
    .badge-ok {{ color: var(--emerald); font-weight: 600; }}
    .badge-danger {{ color: var(--danger); font-weight: 700; }}
    .summary {{ margin: 8px 0 6px; font-size: 0.98rem; }}
    .tagline {{ margin: 0 0 10px; color: var(--muted); font-size: 0.9rem; }}
    .why-row, .gates-row {{
      margin: 8px 0;
      font-size: 0.86rem;
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}
    .chip {{
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 2px 8px;
      font-size: 0.78rem;
    }}
    .chip-gate {{ border-color: rgba(16, 185, 129, 0.45); color: #a7f3d0; }}
    .factors-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 10px;
      margin: 14px 0;
      padding: 12px;
      background: var(--panel-2);
      border-radius: 8px;
      font-size: 0.8rem;
    }}
    .factor-item {{ display: grid; grid-template-columns: 1fr auto; gap: 6px; align-items: center; }}
    .bar-track {{ grid-column: 1 / -1; height: 6px; background: #0f141e; border-radius: 99px; overflow: hidden; }}
    .bar-fill {{ height: 100%; background: linear-gradient(90deg, var(--amber), var(--emerald)); }}
    .section-block {{ margin-top: 14px; }}
    .section-block h4 {{
      margin: 0 0 8px;
      font-size: 0.92rem;
      color: var(--amber);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    .steps-list {{ margin: 0; padding-left: 20px; }}
    .steps-list li {{ margin-bottom: 5px; }}
    .prompt-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-bottom: 6px;
    }}
    .prompt-pre {{
      margin: 0;
      padding: 12px 14px;
      background: #0a0d12;
      border: 1px solid var(--border);
      border-radius: 8px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.82rem;
      white-space: pre-wrap;
      word-break: break-word;
      color: #dbeafe;
    }}
    .copy-btn {{
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 4px 10px;
      font-size: 0.78rem;
      font-weight: 600;
      cursor: pointer;
    }}
    .copy-btn:hover {{ border-color: var(--amber); color: var(--amber); }}
    .muted {{ color: var(--muted); }}
    footer {{ margin-top: 36px; text-align: center; color: var(--muted); font-size: 0.82rem; }}
    @media print {{
      body {{ background: #ffffff; color: #111827; padding: 12px; }}
      .hero, .kpi, .project-card, table, .factors-grid, .prompt-pre {{
        background: #ffffff !important;
        color: #111827 !important;
        border-color: #d1d5db !important;
      }}
      .muted, .hero-sub, .meta-strip {{ color: #4b5563 !important; }}
      .copy-btn, .hero-actions {{ display: none !important; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <div class="hero-top">
        <div>
          <h1>{_esc(cfg.workspace_name)} — Project Report &amp; Status</h1>
          <p class="hero-sub">
            Operator: <strong>{_esc(cfg.operator_name)}</strong> · Generated {_esc(now_utc)} ·
            Zero-CDN Self-Contained Report (FolioBridge)
          </p>
        </div>
        <div class="hero-actions">
          <button type="button" class="btn" id="printReportBtn">Print / Save PDF</button>
        </div>
      </div>

      <div class="focus-banner">{top_focus_line}</div>

      <div class="kpi-grid">
        <div class="kpi">
          <span class="kpi-val">{len(ranked)}</span>
          <span class="kpi-lbl">Tracked Projects</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{len(priority_projects)}</span>
          <span class="kpi-lbl">Priority Focus</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{total_tests:,}</span>
          <span class="kpi-lbl">Automated Tests</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{total_loc:,}</span>
          <span class="kpi-lbl">Lines of Code</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{avg_health:.1f}</span>
          <span class="kpi-lbl">Avg Health / 100</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{_esc(wip_status)}</span>
          <span class="kpi-lbl">WIP Focus Guard</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{total_alerts}</span>
          <span class="kpi-lbl">Security Alerts</span>
        </div>
        <div class="kpi">
          <span class="kpi-val">{u_stats['nodes']}N / {u_stats['edges']}E</span>
          <span class="kpi-lbl">UKS · {m_stats['approved_lessons']} Lessons</span>
        </div>
      </div>
    </section>

    <h2 class="section-title">Executive Portfolio Breakdown</h2>
    <table>
      <thead>
        <tr>
          <th>Rank</th>
          <th>Project</th>
          <th>Tier</th>
          <th>Score</th>
          <th>Status</th>
          <th>Tests</th>
          <th>Alerts</th>
          <th>Top Next Step</th>
        </tr>
      </thead>
      <tbody>{summary_rows}</tbody>
    </table>

    <h2 class="section-title">Priority Projects (Start Here)</h2>
    {priority_cards}

    <h2 class="section-title">Full Portfolio Breakdown (Core, R&amp;D &amp; Consolidated)</h2>
    {other_cards}

    <footer>
      Generated locally by <strong>FolioBridge</strong> · Zero-VRAM UKS + Playbook Memory ·
      Begin &rarr; Complete Milestones &rarr; Audit &rarr; Repeat Until Complete
    </footer>
  </div>
  <script>
    var printBtn = document.getElementById('printReportBtn');
    if (printBtn) {{
      printBtn.addEventListener('click', function () {{ window.print(); }});
    }}
    document.querySelectorAll('.copy-btn').forEach(function (btn) {{
      btn.addEventListener('click', function () {{
        var target = document.getElementById(btn.getAttribute('data-target'));
        if (!target) return;
        var txt = target.textContent || '';
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(txt).then(function () {{
            btn.textContent = 'Copied!';
            setTimeout(function () {{ btn.textContent = 'Copy Prompt'; }}, 1400);
          }});
        }}
      }});
    }});
  </script>
</body>
</html>
"""
    return redact_user_home(doc)
