/* FolioBridge Control Center — Zero-CDN XSS-Safe Interactive Client */
(() => {
  'use strict';

  const state = {
    overview: null,
    projects: [],
    tasks: [],
    taskMetrics: null,
    uksData: null,
    memoryData: null,
    streaming: false,
  };

  const $ = (id) => document.getElementById(id);

  function showToast(message, isError = false) {
    const el = $('toast');
    if (!el) return;
    el.textContent = message;
    el.classList.toggle('err', Boolean(isError));
    el.classList.add('show');
    window.clearTimeout(showToast._timer);
    showToast._timer = window.setTimeout(() => el.classList.remove('show'), 3200);
  }

  function clearEl(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function mk(tag, attrs = {}, text = null) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'class') el.className = v;
      else if (k === 'dataset') Object.assign(el.dataset, v);
      else if (v !== null && v !== undefined) el.setAttribute(k, String(v));
    }
    if (text !== null) el.textContent = String(text);
    return el;
  }

  async function apiJson(url, opts = {}) {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
      ...opts,
    });
    const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
    if (!res.ok) {
      const err = new Error(data.error || `Request failed (${res.status})`);
      err.status = res.status;
      err.payload = data;
      throw err;
    }
    return data;
  }

  function populateProjectSelects(projects) {
    const selects = [
      { el: $('filterProject'), first: 'All Projects' },
      { el: $('newTaskProject'), first: 'Portfolio-wide' },
      { el: $('memProject'), first: 'Portfolio-wide' },
      { el: $('preflightProject'), first: 'Whole Workspace' },
      { el: $('meridianProject'), first: 'Whole Portfolio' },
    ];
    for (const { el, first } of selects) {
      if (!el) continue;
      const prev = el.value;
      clearEl(el);
      el.appendChild(mk('option', { value: '' }, first));
      for (const p of projects) {
        el.appendChild(mk('option', { value: p.key }, `${p.name} (#${p.rank})`));
      }
      if ([...el.options].some((o) => o.value === prev)) el.value = prev;
    }

    const uksSel = $('uksNodeSelect');
    if (uksSel) {
      const prev = uksSel.value;
      clearEl(uksSel);
      for (const p of projects) {
        uksSel.appendChild(mk('option', { value: `project:${p.key}` }, `project:${p.key} (${p.name})`));
      }
      if (prev && [...uksSel.options].some((o) => o.value === prev)) uksSel.value = prev;
    }
  }

  function renderTopBarAndKpis(ov) {
    const ws = ov.workspace || {};
    $('workspaceSubtitle').textContent =
      `${ws.name || 'Workspace'} · Operator: ${ws.operator || 'Operator'}${ws.demo_mode ? ' · Demo Mode' : ''}`;

    const tm = ov.task_metrics || {};
    const wipChip = $('wipChip');
    wipChip.textContent = `WIP ${tm.wip_count ?? 0}/${tm.wip_limit ?? 3}`;
    wipChip.className = `chip ${tm.wip_over_limit ? 'danger' : 'ok'}`;

    const tier = (ov.engines && ov.engines.active_tier) || 'grounded';
    const engineChip = $('engineChip');
    engineChip.textContent = `Engine: ${tier}`;
    engineChip.className = `chip ${tier === 'grounded' ? 'indigo' : 'ok'}`;

    const uks = ov.uks || {};
    $('uksChip').textContent = `UKS ${uks.nodes ?? 0}N / ${uks.edges ?? 0}E`;

    const qCount = (uks.pending_proposals || 0) + ((ov.memory && ov.memory.pending_lessons) || 0);
    const qChip = $('quarantineChip');
    qChip.textContent = `Quarantine: ${qCount}`;
    qChip.className = `chip ${qCount > 0 ? 'warn' : 'ok'}`;

    const kpiGrid = $('kpiGrid');
    clearEl(kpiGrid);
    const projects = ov.projects || [];
    const totalTests = projects.reduce((acc, p) => acc + (p.tests || 0), 0);
    const totalAlerts = projects.reduce((acc, p) => acc + (p.security_alerts || 0), 0);
    const topProj = projects[0];
    const items = [
      { val: String(projects.length), lbl: 'Tracked Projects' },
      { val: topProj ? `${topProj.name} (${topProj.priority_score})` : '—', lbl: '#1 Priority Focus' },
      { val: `${tm.wip_count ?? 0} / ${tm.wip_limit ?? 3}`, lbl: 'Active WIP Guard' },
      { val: totalTests.toLocaleString(), lbl: 'Automated Tests' },
      { val: String(totalAlerts), lbl: 'Security Alerts' },
      { val: `${ov.memory ? ov.memory.approved_lessons : 0} Lessons`, lbl: 'Playbook Memory' },
    ];
    for (const item of items) {
      const card = mk('div', { class: 'kpi-card' });
      card.appendChild(mk('span', { class: 'kpi-val' }, item.val));
      card.appendChild(mk('span', { class: 'kpi-lbl' }, item.lbl));
      kpiGrid.appendChild(card);
    }
  }

  function renderKanban() {
    const fProj = ($('filterProject') && $('filterProject').value) || '';
    const fQuad = ($('filterQuadrant') && $('filterQuadrant').value) || '';
    const cols = { queued: [], in_progress: [], blocked: [], done: [] };

    for (const t of state.tasks) {
      if (fProj && (t.project || '') !== fProj) continue;
      if (fQuad && (t.quadrant || '') !== fQuad) continue;
      const st = cols[t.status] ? t.status : 'queued';
      cols[st].push(t);
    }

    for (const [status, list] of Object.entries(cols)) {
      const colEl = $(`col-${status}`);
      const cntEl = $(`cnt-${status}`);
      if (cntEl) cntEl.textContent = String(list.length);
      if (!colEl) continue;
      clearEl(colEl);

      if (!list.length) {
        colEl.appendChild(mk('p', { class: 'small muted' }, 'No tasks in this column.'));
        continue;
      }

      for (const t of list) {
        const card = mk('article', { class: 'task-card' });
        card.appendChild(mk('h4', { class: 'task-title' }, t.title));

        const meta = mk('div', { class: 'task-meta' });
        if (t.project) meta.appendChild(mk('span', { class: 'chip indigo' }, t.project));
        if (t.quadrant) meta.appendChild(mk('span', { class: 'chip' }, t.quadrant.replace('_', ' ')));
        if (t.due) meta.appendChild(mk('span', { class: 'chip mono' }, `Due ${t.due}`));
        card.appendChild(meta);

        if (t.notes) card.appendChild(mk('p', { class: 'task-notes' }, t.notes));
        if (t.evidence) card.appendChild(mk('div', { class: 'task-evidence' }, `Evidence: ${t.evidence}`));

        const actions = mk('div', { class: 'task-actions' });
        if (status !== 'in_progress') {
          const btnStart = mk('button', { type: 'button', class: 'btn btn-xs btn-amber' }, 'Start');
          btnStart.addEventListener('click', () => moveTaskStatus(t.id, 'in_progress'));
          actions.appendChild(btnStart);
        }
        if (status !== 'done') {
          const btnDone = mk('button', { type: 'button', class: 'btn btn-xs btn-emerald' }, 'Done + Evidence');
          btnDone.addEventListener('click', () => openEvidenceModal(t.id, t.title));
          actions.appendChild(btnDone);
        }
        if (status !== 'queued') {
          const btnQueue = mk('button', { type: 'button', class: 'btn btn-xs' }, 'Queue');
          btnQueue.addEventListener('click', () => moveTaskStatus(t.id, 'queued'));
          actions.appendChild(btnQueue);
        }
        if (status !== 'blocked') {
          const btnBlk = mk('button', { type: 'button', class: 'btn btn-xs' }, 'Block');
          btnBlk.addEventListener('click', () => moveTaskStatus(t.id, 'blocked'));
          actions.appendChild(btnBlk);
        }
        const btnDel = mk('button', { type: 'button', class: 'btn btn-xs btn-danger' }, 'Delete');
        btnDel.addEventListener('click', () => removeTask(t.id));
        actions.appendChild(btnDel);

        card.appendChild(actions);
        colEl.appendChild(card);
      }
    }
  }

  async function moveTaskStatus(taskId, newStatus, forceWip = false) {
    try {
      await apiJson(`/api/tasks/${encodeURIComponent(taskId)}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: newStatus, force_wip: forceWip }),
      });
      showToast(`Task moved to ${newStatus.replace('_', ' ')}`);
      await loadOverview();
    } catch (err) {
      if (err.status === 409 && !forceWip) {
        if (window.confirm(`${err.message}\n\nOverride WIP Focus Guard for this task?`)) {
          return moveTaskStatus(taskId, newStatus, true);
        }
      }
      showToast(err.message, true);
    }
  }

  async function removeTask(taskId) {
    try {
      await apiJson(`/api/tasks/${encodeURIComponent(taskId)}`, { method: 'DELETE' });
      showToast('Task removed');
      await loadOverview();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function openEvidenceModal(taskId, title) {
    $('evidenceTaskId').value = taskId;
    $('evidenceModalTitle').textContent = `Exit Evidence: ${title}`;
    $('evidenceInput').value = '';
    $('evidenceModal').classList.add('open');
    $('evidenceInput').focus();
  }

  function closeEvidenceModal() {
    $('evidenceModal').classList.remove('open');
  }

  async function loadOverview() {
    const ov = await apiJson('/api/overview');
    state.overview = ov;
    state.projects = ov.projects || [];
    state.tasks = ov.tasks || [];
    state.taskMetrics = ov.task_metrics || null;
    populateProjectSelects(state.projects);
    renderTopBarAndKpis(ov);
    renderKanban();
    renderEnginesStatus(ov.engines || {});
  }

  async function loadUks() {
    const data = await apiJson('/api/uks');
    state.uksData = data;
    const pList = $('uksProposalsList');
    clearEl(pList);
    const props = data.pending_proposals || [];
    if (!props.length) {
      pList.appendChild(mk('p', { class: 'small muted' }, 'Quarantine clean — 0 pending UKS proposals.'));
    } else {
      for (const p of props) {
        const pl = p.payload || {};
        const summaryLabel = pl.source_id
          ? `#${p.proposal_id}: ${pl.source_id} --${pl.relation || p.action_type}--> ${pl.target_id || ''}`
          : `#${p.proposal_id}: ${p.action_type || 'proposal'} (${pl.node_id || pl.label || 'update'})`;
        const row = mk('div', { class: 'item-row' });
        const head = mk('div', { class: 'item-row-head' });
        head.appendChild(mk('strong', {}, summaryLabel));
        head.appendChild(mk('span', { class: 'chip warn' }, `by ${p.proposed_by}`));
        row.appendChild(head);
        if (p.rationale) row.appendChild(mk('p', { class: 'small muted', style: 'margin:0;' }, p.rationale));
        const acts = mk('div', { class: 'task-actions' });
        const bApp = mk('button', { type: 'button', class: 'btn btn-xs btn-emerald' }, 'Approve & Promote');
        bApp.addEventListener('click', () => resolveUksProposal(p.proposal_id, true));
        const bRej = mk('button', { type: 'button', class: 'btn btn-xs btn-danger' }, 'Reject');
        bRej.addEventListener('click', () => resolveUksProposal(p.proposal_id, false));
        acts.appendChild(bApp);
        acts.appendChild(bRej);
        row.appendChild(acts);
        pList.appendChild(row);
      }
    }

    const sel = $('uksNodeSelect');
    if (sel && sel.value) await inspectUksNode(sel.value);
  }

  async function inspectUksNode(nodeId) {
    const g = await apiJson(`/api/uks/query?node_id=${encodeURIComponent(nodeId)}&max_hops=2`);
    const gBox = $('uksGatesBox');
    clearEl(gBox);
    const gates = g.effective_gates || [];
    if (!gates.length) {
      gBox.appendChild(mk('p', { class: 'small muted' }, 'No inherited safety gates found on this node.'));
    } else {
      for (const gate of gates) {
        const row = mk('div', { class: 'item-row' });
        const head = mk('div', { class: 'item-row-head' });
        head.appendChild(mk('strong', {}, gate.label));
        head.appendChild(
          mk('span', { class: 'chip ok' }, gate.monotonic_safe ? 'Monotonic Non-Overridable' : 'Gate')
        );
        row.appendChild(head);
        row.appendChild(
          mk(
            'span',
            { class: 'small muted' },
            `Inherited from ${gate.inherited_from} (hop ${gate.hop_distance}) · w=${gate.weight}`
          )
        );
        gBox.appendChild(row);
      }
    }

    const edges = g.edges || [];
    const lines = [
      `Node: ${g.node_id} | Found: ${g.found} | Traversal: ${g.elapsed_ms ?? 0} ms (0 MB VRAM)`,
      `Nodes in 2-hop neighborhood: ${(g.nodes || []).length} | Edges: ${edges.length}`,
      '---',
      ...edges.map((e) => `${e.source_id} --${e.relation}--> ${e.target_id} (w=${e.effective_weight}, src=${e.source})`),
    ];
    $('uksEdgesBox').textContent = lines.join('\n');
  }

  async function resolveUksProposal(pid, approve) {
    try {
      await apiJson(`/api/uks/proposals/${pid}/${approve ? 'approve' : 'reject'}`, { method: 'POST', body: '{}' });
      showToast(approve ? `Approved UKS proposal #${pid}` : `Rejected UKS proposal #${pid}`);
      await Promise.all([loadOverview(), loadUks()]);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function loadMemory(query = '') {
    const data = await apiJson('/api/memory');
    state.memoryData = data;
    const loraChip = $('loraChip');
    loraChip.textContent = `LoRA: ${data.approved_lessons}/${data.lora_min_recommended} ${data.lora_ready ? '(Ready)' : '(Growing)'}`;
    loraChip.className = `chip ${data.lora_ready ? 'ok' : 'indigo'}`;

    let lessons = data.recent_lessons || [];
    if (query.trim()) {
      const sRes = await apiJson(`/api/memory/search?q=${encodeURIComponent(query.trim())}&limit=12`);
      lessons = sRes.matches || [];
    }

    const listEl = $('memLessonsList');
    clearEl(listEl);
    if (!lessons.length) {
      listEl.appendChild(mk('p', { class: 'small muted' }, 'No matching approved lessons found.'));
    } else {
      for (const item of lessons) {
        const row = mk('div', { class: 'item-row' });
        const head = mk('div', { class: 'item-row-head' });
        head.appendChild(mk('span', { class: 'chip indigo' }, item.category || 'general'));
        head.appendChild(mk('span', { class: 'small muted' }, item.project || 'Portfolio'));
        row.appendChild(head);
        row.appendChild(mk('div', { class: 'small' }, item.guidance));
        listEl.appendChild(row);
      }
    }

    const pendEl = $('memPendingList');
    clearEl(pendEl);
    const pending = data.pending_items || [];
    if (!pending.length) {
      pendEl.appendChild(mk('p', { class: 'small muted' }, 'Zero quarantined MCP lessons awaiting review.'));
    } else {
      for (const item of pending) {
        const row = mk('div', { class: 'item-row' });
        const head = mk('div', { class: 'item-row-head' });
        head.appendChild(mk('strong', {}, `Lesson #${item.id} (${item.category})`));
        head.appendChild(mk('span', { class: 'chip warn' }, `agent: ${item.agent}`));
        row.appendChild(head);
        row.appendChild(mk('div', { class: 'small' }, item.guidance));
        const acts = mk('div', { class: 'task-actions' });
        const bApp = mk('button', { type: 'button', class: 'btn btn-xs btn-emerald' }, 'Approve');
        bApp.addEventListener('click', () => resolvePendingLesson(item.id, true));
        const bRej = mk('button', { type: 'button', class: 'btn btn-xs btn-danger' }, 'Reject');
        bRej.addEventListener('click', () => resolvePendingLesson(item.id, false));
        acts.appendChild(bApp);
        acts.appendChild(bRej);
        row.appendChild(acts);
        pendEl.appendChild(row);
      }
    }
  }

  async function resolvePendingLesson(lid, approve) {
    try {
      await apiJson(`/api/memory/pending/${lid}/${approve ? 'approve' : 'reject'}`, { method: 'POST', body: '{}' });
      showToast(approve ? `Approved lesson #${lid}` : `Rejected lesson #${lid}`);
      await Promise.all([loadOverview(), loadMemory()]);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function renderEnginesStatus(eng) {
    const box = $('enginesStatusBox');
    if (!box) return;
    clearEl(box);
    const rows = [
      {
        name: 'Tier 0 · Grounded Deterministic',
        ok: true,
        detail: 'Always ready · 0 MB VRAM · 0 downloads · UKS + FTS5 grounded',
      },
      {
        name: 'Tier 1 · Local llama.cpp',
        ok: Boolean(eng.llamacpp && eng.llamacpp.running && !eng.llamacpp.auth_error),
        detail: eng.llamacpp
          ? eng.llamacpp.running
            ? eng.llamacpp.auth_error
              ? `Port ${eng.llamacpp.port} running (auth key mismatch)`
              : `Port ${eng.llamacpp.port} ready · ${(eng.llamacpp.loaded_models || []).join(', ') || 'local GGUF'}`
            : `Idle on port ${eng.llamacpp.port}`
          : 'Not probed',
      },
      {
        name: 'Tier 2 · Local Ollama',
        ok: Boolean(eng.ollama && eng.ollama.running),
        detail: eng.ollama && eng.ollama.running
          ? `Port ${eng.ollama.port} · ${(eng.ollama.installed_models || []).length} installed`
          : `Idle on port ${(eng.ollama && eng.ollama.port) || 11434}`,
      },
      {
        name: 'Tier 3 · BYOK Remote/Cloud',
        ok: Boolean(eng.remote && eng.remote.connected),
        detail: eng.remote && eng.remote.configured
          ? `${eng.remote.provider || 'Remote'} (${eng.remote.connected ? 'connected' : 'offline'}) · Outbound DLP active`
          : 'Not configured (100% local)',
      },
    ];
    for (const r of rows) {
      const card = mk('div', { class: 'item-row' });
      const head = mk('div', { class: 'item-row-head' });
      head.appendChild(mk('strong', {}, r.name));
      head.appendChild(mk('span', { class: `chip ${r.ok ? 'ok' : ''}` }, r.ok ? 'Online' : 'Idle'));
      card.appendChild(head);
      card.appendChild(mk('span', { class: 'small muted' }, r.detail));
      box.appendChild(card);
    }
    if (eng.dual_vram_guard && eng.dual_vram_guard.warning) {
      const warn = mk('div', { class: 'item-row' });
      warn.appendChild(mk('span', { class: 'chip danger' }, eng.dual_vram_guard.warning));
      box.appendChild(warn);
    }
  }

  async function runPreflight() {
    const proj = ($('preflightProject') && $('preflightProject').value) || '';
    const url = proj ? `/api/preflight?project=${encodeURIComponent(proj)}` : '/api/preflight';
    const data = await apiJson(url);
    const box = $('preflightResults');
    clearEl(box);
    for (const c of data.checks || []) {
      const row = mk('div', { class: 'item-row' });
      const head = mk('div', { class: 'item-row-head' });
      head.appendChild(mk('strong', {}, c.gate));
      head.appendChild(mk('span', { class: `chip ${c.passed ? 'ok' : 'danger'}` }, c.passed ? 'PASS' : 'FAIL'));
      row.appendChild(head);
      row.appendChild(mk('span', { class: 'small muted' }, c.detail));
      box.appendChild(row);
    }
  }

  async function runHardwareProbe() {
    const box = $('hardwareSummaryBox');
    clearEl(box);
    box.appendChild(mk('p', { class: 'small muted' }, 'Probing host CPU, RAM, and GPU safely (redacted)...'));
    try {
      const res = await apiJson('/api/hardware');
      const prof = res.profile || {};
      const adv = prof.compute_advisory || {};
      const rec = adv.local_llm_recommendation || {};
      const gpu = adv.local_gpu_envelope || {};
      const cpu = adv.local_cpu_envelope || {};
      clearEl(box);
      const cards = [
        { k: 'Recommended Local Tier', v: `${rec.tier || 'grounded'} — ${rec.recommended_params || 'Grounded'}` },
        { k: 'Primary GPU', v: gpu.primary_gpu ? `${gpu.primary_gpu} (${gpu.vram_total_mib || 0} MiB total / ${gpu.vram_safe_active_mib || 0} MiB safe)` : 'CPU-only host' },
        { k: 'CPU & Safe RAM', v: `${cpu.physical_cores || '?'} cores / ${cpu.logical_processors || '?'} threads · ${cpu.safe_ram_avail_gib || '?'} GiB safe RAM` },
        { k: 'Suggested Quantized Models', v: (rec.suggested_models || []).join(', ') || 'grounded-deterministic' },
      ];
      for (const c of cards) {
        const row = mk('div', { class: 'item-row' });
        row.appendChild(mk('strong', {}, c.k));
        row.appendChild(mk('span', { class: 'small muted' }, c.v));
        box.appendChild(row);
      }
    } catch (err) {
      clearEl(box);
      box.appendChild(mk('p', { class: 'small' }, `Probe error: ${err.message}`));
    }
  }

  async function sendMeridianStream(messageText) {
    if (state.streaming) return;
    const msg = messageText.trim();
    if (!msg) return;

    state.streaming = true;
    $('meridianSendBtn').disabled = true;
    $('streamStatus').textContent = 'Streaming…';

    const feed = $('chatFeed');
    const userBubble = mk('div', { class: 'msg msg-user' }, msg);
    feed.appendChild(userBubble);

    const astBubble = mk('div', { class: 'msg msg-assistant' });
    const head = mk('div', { class: 'msg-head' });
    const agentLabel = mk('strong', {}, $('meridianAgent').value.toUpperCase());
    const backendLabel = mk('span', {}, 'connecting…');
    head.appendChild(agentLabel);
    head.appendChild(backendLabel);
    const bodyEl = mk('div', {}, '');
    astBubble.appendChild(head);
    astBubble.appendChild(bodyEl);
    feed.appendChild(astBubble);
    feed.scrollTop = feed.scrollHeight;

    try {
      const resp = await fetch('/api/meridian/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: msg,
          agent: $('meridianAgent').value,
          mode: $('meridianMode').value,
          project: $('meridianProject').value || null,
        }),
      });
      if (!resp.ok) {
        const errObj = await resp.json().catch(() => ({ error: `HTTP ${resp.status}` }));
        throw new Error(errObj.error || `HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buf = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
        const parts = buf.split('\n\n');
        buf = parts.pop() || '';

        for (const frame of parts) {
          let evType = 'message';
          const dataLines = [];
          for (const line of frame.split('\n')) {
            if (line.startsWith('event:')) evType = line.slice(6).trim();
            else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
          }
          if (!dataLines.length) continue;
          const payload = JSON.parse(dataLines.join('\n'));

          if (evType === 'meta') {
            backendLabel.textContent = `${payload.backend} · ${payload.model}`;
          } else if (evType === 'token') {
            bodyEl.textContent += payload.delta || '';
            feed.scrollTop = feed.scrollHeight;
          } else if (evType === 'done') {
            if (payload.reply) bodyEl.textContent = payload.reply;
            const score = payload.eval && payload.eval.score !== undefined ? payload.eval.score : 100;
            const evChip = $('meridianEvalChip');
            evChip.textContent = `Eval ${score}%`;
            evChip.className = `chip ${payload.eval && payload.eval.passed ? 'ok' : 'warn'}`;

            if (payload.proposed_action && payload.proposed_action.type === 'create_task') {
              const pCard = mk('div', { class: 'proposal-card' });
              pCard.appendChild(mk('span', { class: 'small' }, payload.proposed_action.label));
              const cBtn = mk('button', { type: 'button', class: 'btn btn-xs btn-amber' }, 'Confirm & Add Task');
              cBtn.addEventListener('click', async () => {
                cBtn.disabled = true;
                try {
                  await apiJson('/api/tasks', {
                    method: 'POST',
                    body: JSON.stringify(payload.proposed_action.payload),
                  });
                  cBtn.textContent = 'Added!';
                  showToast('Confirmed task added to Kanban');
                  await loadOverview();
                } catch (e) {
                  cBtn.disabled = false;
                  showToast(e.message, true);
                }
              });
              pCard.appendChild(cBtn);
              astBubble.appendChild(pCard);
            }
            feed.scrollTop = feed.scrollHeight;
          }
        }
      }
      $('streamStatus').textContent = 'Done';
    } catch (err) {
      bodyEl.textContent = `Error: ${err.message}`;
      $('streamStatus').textContent = 'Blocked / Error';
      showToast(err.message, true);
    } finally {
      state.streaming = false;
      $('meridianSendBtn').disabled = false;
    }
  }

  function wireEvents() {
    document.querySelectorAll('.tab-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const target = btn.dataset.tab;
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
        document.querySelectorAll('.tab-pane').forEach((p) => p.classList.toggle('active', p.id === `tab-${target}`));
        if (target === 'uks') await loadUks();
        else if (target === 'memory') await loadMemory();
        else if (target === 'preflight') await runPreflight();
      });
    });

    $('filterProject').addEventListener('change', renderKanban);
    $('filterQuadrant').addEventListener('change', renderKanban);

    $('addTaskForm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const payload = {
        title: $('newTaskTitle').value.trim(),
        project: $('newTaskProject').value,
        status: $('newTaskStatus').value,
        quadrant: $('newTaskQuadrant').value,
      };
      if (!payload.title) return;
      try {
        await apiJson('/api/tasks', { method: 'POST', body: JSON.stringify(payload) });
        $('newTaskTitle').value = '';
        showToast('Task created');
        await loadOverview();
      } catch (err) {
        if (err.status === 409 && window.confirm(`${err.message}\n\nOverride WIP Focus Guard?`)) {
          try {
            await apiJson('/api/tasks', { method: 'POST', body: JSON.stringify({ ...payload, force_wip: true }) });
            $('newTaskTitle').value = '';
            showToast('Task created (WIP override)');
            await loadOverview();
            return;
          } catch (e2) {
            showToast(e2.message, true);
            return;
          }
        }
        showToast(err.message, true);
      }
    });

    $('evidenceCancelBtn').addEventListener('click', closeEvidenceModal);
    $('evidenceModal').addEventListener('click', (ev) => {
      if (ev.target === $('evidenceModal')) closeEvidenceModal();
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && $('evidenceModal').classList.contains('open')) closeEvidenceModal();
    });
    $('evidenceForm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const tid = $('evidenceTaskId').value;
      const evidence = $('evidenceInput').value.trim();
      if (!tid || evidence.length < 3) return;
      try {
        await apiJson(`/api/tasks/${encodeURIComponent(tid)}`, {
          method: 'PATCH',
          body: JSON.stringify({ status: 'done', evidence }),
        });
        closeEvidenceModal();
        showToast('Task marked done with verified exit evidence');
        await loadOverview();
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $('refreshUksBtn').addEventListener('click', loadUks);
    $('uksInspectBtn').addEventListener('click', () => {
      const nid = $('uksNodeSelect').value;
      if (nid) inspectUksNode(nid);
    });
    $('uksProposeForm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      try {
        await apiJson('/api/uks/propose', {
          method: 'POST',
          body: JSON.stringify({
            source_id: $('uksSrc').value.trim(),
            relation: $('uksRel').value,
            target_id: $('uksTgt').value.trim(),
            rationale: $('uksRationale').value.trim(),
          }),
        });
        $('uksSrc').value = '';
        $('uksTgt').value = '';
        $('uksRationale').value = '';
        showToast('UKS edge proposal queued in quarantine');
        await Promise.all([loadOverview(), loadUks()]);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $('memSearchForm').addEventListener('submit', (ev) => {
      ev.preventDefault();
      loadMemory($('memSearchInput').value);
    });
    $('memAddForm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      try {
        await apiJson('/api/memory/lessons', {
          method: 'POST',
          body: JSON.stringify({
            guidance: $('memGuidance').value.trim(),
            project: $('memProject').value,
            category: $('memCategory').value,
          }),
        });
        $('memGuidance').value = '';
        showToast('Lesson recorded in Playbook Memory');
        await Promise.all([loadOverview(), loadMemory()]);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $('runPreflightBtn').addEventListener('click', runPreflight);
    $('probeHardwareBtn').addEventListener('click', runHardwareProbe);

    $('meridianForm').addEventListener('submit', (ev) => {
      ev.preventDefault();
      const input = $('meridianInput');
      const txt = input.value;
      input.value = '';
      sendMeridianStream(txt);
    });
    document.querySelectorAll('.quick-prompt').forEach((btn) => {
      btn.addEventListener('click', () => sendMeridianStream(btn.dataset.prompt || ''));
    });
  }

  document.addEventListener('DOMContentLoaded', async () => {
    wireEvents();
    try {
      await loadOverview();
    } catch (err) {
      showToast(`Failed to load workspace: ${err.message}`, true);
    }
  });
})();
