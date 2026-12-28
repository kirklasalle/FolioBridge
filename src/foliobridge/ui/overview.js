/* FolioBridge Executive Overview — Zero-CDN XSS-Safe Portfolio Breakdown & Prompt Copier */
(() => {
  'use strict';

  const TIER_LABELS = {
    priority: { label: 'Priority Focus', chip: 'warn' },
    core: { label: 'Core Active', chip: 'ok' },
    rd: { label: 'R&D / Incubation', chip: 'indigo' },
    merged: { label: 'Consolidated', chip: '' },
  };

  let allProjects = [];
  let activeTier = 'all';

  const $ = (id) => document.getElementById(id);

  function showToast(message, isError = false) {
    const el = $('toast');
    if (!el) return;
    el.textContent = message;
    el.classList.toggle('err', Boolean(isError));
    el.classList.add('show');
    window.clearTimeout(showToast._timer);
    showToast._timer = window.setTimeout(() => el.classList.remove('show'), 2600);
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

  function buildProjectCard(p) {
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
    left.appendChild(mk('h3', { style: 'margin:0; font-size:1.22rem;' }, p.name));
    head.appendChild(left);

    const scoreBox = mk('div', { style: 'text-align:right;' });
    scoreBox.appendChild(mk('div', { class: 'kpi-val', style: 'color:var(--amber);' }, Number(p.priority_score).toFixed(1)));
    scoreBox.appendChild(mk('div', { class: 'kpi-lbl' }, `Priority Score · ${(p.tests || 0).toLocaleString()} tests`));
    head.appendChild(scoreBox);
    card.appendChild(head);

    card.appendChild(mk('p', { style: 'margin:0 0 8px; font-size:0.95rem;' }, p.summary || p.tagline || p.name));
    if (p.tagline && p.tagline !== p.summary) {
      card.appendChild(mk('p', { class: 'small muted', style: 'margin:0 0 10px;' }, p.tagline));
    }

    // Why ranked here
    const whyRow = mk('div', { class: 'form-row', style: 'margin:0 0 8px; gap:6px;' });
    whyRow.appendChild(mk('strong', { class: 'small' }, 'Why ranked here:'));
    for (const r of p.why_ranked_here || []) {
      whyRow.appendChild(mk('span', { class: 'chip' }, r));
    }
    card.appendChild(whyRow);

    // Inherited UKS gates
    const gates = (p.uks && p.uks.effective_gates) || [];
    const gateRow = mk('div', { class: 'form-row', style: 'margin:0 0 10px; gap:6px;' });
    gateRow.appendChild(mk('strong', { class: 'small' }, 'Inherited UKS Safety Gates:'));
    if (gates.length) {
      for (const g of gates) gateRow.appendChild(mk('span', { class: 'chip ok' }, g));
    } else {
      gateRow.appendChild(mk('span', { class: 'small muted' }, 'None attached'));
    }
    card.appendChild(gateRow);

    // Transparent 5-Factor bars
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
      const fill = mk('div', {
        class: `bar-fill tier-${p.tier}`,
        style: `width:${Math.max(0, Math.min(100, Math.round(Number(val))))}%`,
      });
      track.appendChild(fill);
      fBox.appendChild(top);
      fBox.appendChild(track);
      fGrid.appendChild(fBox);
    }
    card.appendChild(fGrid);

    // Suggested Next Steps
    card.appendChild(mk('h4', { style: 'margin:12px 0 6px; font-size:0.88rem; color:var(--amber); text-transform:uppercase;' }, 'Suggested Next Steps'));
    const ol = mk('ol', { class: 'steps-list' });
    for (const step of p.next_steps || []) {
      ol.appendChild(mk('li', {}, step));
    }
    card.appendChild(ol);

    // Suggested Handoff Prompt with Copy Button
    const pHead = mk('div', { class: 'panel-head', style: 'margin:14px 0 6px;' });
    pHead.appendChild(mk('h4', { style: 'margin:0; font-size:0.88rem; color:var(--amber); text-transform:uppercase;' }, 'Suggested Handoff Prompt'));
    const copyBtn = mk('button', { type: 'button', class: 'btn btn-xs btn-amber' }, 'Copy Prompt');
    copyBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(p.suggested_prompt || '');
        copyBtn.textContent = 'Copied!';
        showToast(`Copied prompt for ${p.name}`);
        window.setTimeout(() => { copyBtn.textContent = 'Copy Prompt'; }, 1400);
      } catch {
        showToast('Clipboard blocked by browser — select text inside the box to copy', true);
      }
    });
    pHead.appendChild(copyBtn);
    card.appendChild(pHead);
    card.appendChild(mk('pre', { class: 'code-box' }, p.suggested_prompt || ''));

    return card;
  }

  function renderFilteredProjects() {
    const query = (($('ovSearch') && $('ovSearch').value) || '').trim().toLowerCase();
    const visible = allProjects.filter((p) => {
      if (activeTier !== 'all' && p.tier !== activeTier) return false;
      if (!query) return true;
      const hay = [
        p.name,
        p.summary,
        p.tagline,
        p.status,
        ...(p.next_steps || []),
        ...((p.uks && p.uks.effective_gates) || []),
      ].join(' ').toLowerCase();
      return hay.includes(query);
    });

    const pri = visible.filter((p) => p.tier === 'priority');
    const rest = visible.filter((p) => p.tier !== 'priority');

    $('priorityCountChip').textContent = `${pri.length} Priority`;
    $('otherCountChip').textContent = `${rest.length} Other`;

    const priWrap = $('priorityCards');
    const restWrap = $('otherCards');
    clearEl(priWrap);
    clearEl(restWrap);

    if (pri.length) {
      for (const p of pri) priWrap.appendChild(buildProjectCard(p));
    } else {
      priWrap.appendChild(mk('p', { class: 'small muted' }, 'No priority-tier projects match the current filter.'));
    }

    if (rest.length) {
      for (const p of rest) restWrap.appendChild(buildProjectCard(p));
    } else {
      restWrap.appendChild(mk('p', { class: 'small muted' }, 'No additional projects in this filter.'));
    }
  }

  function renderChart(projects) {
    const chart = $('priorityChart');
    clearEl(chart);
    for (const p of projects) {
      const row = mk('div', { class: 'chart-row' });
      row.appendChild(mk('strong', {}, `#${p.rank} ${p.name}`));
      const track = mk('div', { class: 'bar-track' });
      const fill = mk('div', {
        class: `bar-fill tier-${p.tier}`,
        style: `width:${Math.max(4, Math.min(100, Math.round(Number(p.priority_score))))}%`,
      });
      track.appendChild(fill);
      row.appendChild(track);
      row.appendChild(mk('span', { class: 'chip mono' }, Number(p.priority_score).toFixed(1)));
      chart.appendChild(row);
    }
  }

  async function init() {
    const res = await fetch('/api/overview');
    const ov = await res.json();
    const ws = ov.workspace || {};
    allProjects = ov.projects || [];
    const tm = ov.task_metrics || {};
    const uks = ov.uks || {};
    const mem = ov.memory || {};

    $('ovSubtitle').textContent = `${ws.name || 'Portfolio'} · Operator: ${ws.operator || 'Operator'}`;
    $('ovHeadline').textContent = `${ws.name || 'Portfolio'} — Executive Summary & Breakdown`;
    $('ovMetaLine').textContent =
      `Tracking ${allProjects.length} projects · WIP ${tm.wip_count ?? 0}/${tm.wip_limit ?? 3} · ` +
      `UKS ${uks.nodes ?? 0} nodes / ${uks.edges ?? 0} edges · ${mem.approved_lessons ?? 0} Playbook lessons`;

    if (allProjects.length) {
      const top = allProjects[0];
      const step0 = (top.next_steps && top.next_steps[0]) || 'Run tests and periodic audit gate.';
      $('focusCallout').textContent =
        `Start here: #1 Priority is ${top.name} (Score ${Number(top.priority_score).toFixed(1)}) — ${step0}`;
    } else {
      $('focusCallout').textContent = 'No projects scanned yet. Run `foliobridge init <dir>` or `foliobridge demo`.';
    }

    const totalLoc = allProjects.reduce((a, p) => a + (p.loc || 0), 0);
    const totalTests = allProjects.reduce((a, p) => a + (p.tests || 0), 0);
    const totalAlerts = allProjects.reduce((a, p) => a + (p.security_alerts || 0), 0);
    const priCount = allProjects.filter((p) => p.tier === 'priority').length;

    const kpiGrid = $('ovKpiGrid');
    clearEl(kpiGrid);
    for (const [val, lbl] of [
      [String(allProjects.length), 'Total Projects'],
      [String(priCount), 'Priority Focus'],
      [totalTests.toLocaleString(), 'Automated Tests'],
      [totalLoc.toLocaleString(), 'Lines of Code'],
      [`${tm.wip_count ?? 0} / ${tm.wip_limit ?? 3}`, 'WIP Guard'],
      [String(totalAlerts), 'Security Alerts'],
    ]) {
      const c = mk('div', { class: 'kpi-card' });
      c.appendChild(mk('span', { class: 'kpi-val' }, val));
      c.appendChild(mk('span', { class: 'kpi-lbl' }, lbl));
      kpiGrid.appendChild(c);
    }

    renderChart(allProjects);
    renderFilteredProjects();
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.tier-filter').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeTier = btn.getAttribute('data-tier') || 'all';
        document.querySelectorAll('.tier-filter').forEach((b) => b.classList.toggle('active', b === btn));
        renderFilteredProjects();
      });
    });
    const s = $('ovSearch');
    if (s) s.addEventListener('input', renderFilteredProjects);
    init().catch((err) => showToast(`Failed to load overview: ${err.message}`, true));
  });
})();
