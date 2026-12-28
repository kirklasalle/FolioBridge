# Native MCP `2025-11-25` Server Integration (12 Tools)

![Native MCP Bridge — Film Noir](assets/mcp_bridge_noir.png)

Coding agents like **Claude Code**, **Cursor**, **Windsurf**, **Antigravity**, and **Claude Desktop** are brilliant inside one repo — until you run `/clear`, switch repos, or start a fresh session and lose all your portfolio priorities, safety gates, and lessons.

FolioBridge ships a **zero-dependency, pure-stdlib MCP `2025-11-25` JSON-RPC 2.0 stdio server** (`foliobridge mcp`) that bridges your coding agents straight to your live portfolio truth.

---

## 1. 1-Click Client Setup (Copy-Paste Configs)

Ready-to-use JSON snippets also live in [`configs/mcp-clients/`](https://github.com/kirklasalle/FolioBridge/tree/main/configs/mcp-clients).

> **Note:** If you installed editable (`pip install --no-build-isolation -e .`), use `"command": "foliobridge"` as shown below. If you're running straight from a git clone without installing, set `"command": "python"` with `"args": ["-B", "-m", "foliobridge", "mcp", "--workspace", "/path/to/your/projects"]` and `"env": {"PYTHONPATH": "/path/to/FolioBridge/src"}`.

### Claude Code / Cursor / Windsurf / Antigravity
```json
{
  "mcpServers": {
    "foliobridge": {
      "command": "foliobridge",
      "args": ["mcp", "--workspace", "${workspaceFolder}"]
    }
  }
}
```

### Claude Desktop (Fixed Portfolio Path)
```json
{
  "mcpServers": {
    "foliobridge": {
      "command": "foliobridge",
      "args": ["mcp", "--workspace", "/path/to/your/projects"]
    }
  }
}
```

*(Both flag orders work identically: `foliobridge mcp --workspace <path>` AND `foliobridge --workspace <path> mcp`!)*

---

## 2. Complete 12-Tool Reference

| # | Tool Name | Mode | What It Does | Key Parameters |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `folio_portfolio_summary` | Read | Ranked priority queue, WIP status (`n/3`), test & alert totals | `tier` (`all`/`priority`/`core`/`rd`/`merged`) |
| 2 | `folio_get_next_prompt` | Read | Plain-English summary, 5-factor breakdown, UKS gates & handoff prompt | `project` (required) |
| 3 | `folio_list_tasks` | Read | Filter Kanban tasks by status, project, or Eisenhower quadrant | `status`, `project`, `quadrant` |
| 4 | `folio_propose_task` | Gated | Creates a DLP-checked, WIP-guarded task (blocks `status="done"` without evidence!) | `title` (required), `project`, `status`, `quadrant`, `notes`, `due`, `force_wip` |
| 5 | `folio_log_exit_evidence` | Verifier | Attaches commit SHA / test proof to a task, marks done, and writes verified UKS `caused_outcome` + `part_of` edges | `task_id`, `evidence` (`>= 3` chars), `mark_done` |
| 6 | `folio_run_preflight` | Read | Executes deterministic snapshot, WIP, Sixth-Law DLP & UKS gate checks | `project` (optional) |
| 7 | `folio_hardware_profile` | Read | Redacted host CPU/RAM/GPU probe + safe local LLM tier | *(none)* |
| 8 | `uks_query_graph` | Read | 1–3 hop verified UKS traversal with inherited safety gates (`< 5 ms`) | `node_id` (required), `max_hops` (`1–3`), `relation` |
| 9 | `uks_check_gates` | Read | All direct and inherited non-overridable release gates for a project | `project` (required) |
| 10 | `uks_propose_link` | Quarantine | Queues a candidate UKS edge in `uks_proposals` (never mutates active UKS edges!) | `source_id`, `target_id`, `relation`, `rationale` |
| 11 | `memory_search_lessons` | Read | FTS5 BM25 search across operator-approved Playbook Memory lessons | `query`, `project`, `limit` (`1–20`) |
| 12 | `memory_record_lesson` | Quarantine | Records a DLP-checked lesson strictly into quarantine (`approved=0`) until operator approves | `guidance` (`>= 5` chars), `project`, `category`, `prompt_context`, `outcome` |

---

## 3. Built-In Anti-Poisoning & Safety Guarantees

Connecting external agents to your project manager shouldn't let a hallucinating or prompt-injected agent ruin your state. FolioBridge enforces five hard contracts at the MCP layer:

1. **Strict Stdio Isolation:** `stdout` carries *only* newline-delimited JSON-RPC 2.0 frames (notifications like `notifications/initialized` produce zero output). Diagnostics never corrupt the pipe.
2. **Quarantined Graph & Memory Writes:** `uks_propose_link` and `memory_record_lesson` **always** write to quarantine — external agents cannot self-approve lessons or mutate active UKS edges.
3. **No Fake Completion:** `folio_propose_task` explicitly rejects `status="done"`, forcing agents to complete work via `folio_log_exit_evidence` with real proof.
4. **Sixth-Law DLP & WIP Guard:** Secrets/user paths and WIP overflow return structured MCP tool errors (`"isError": true`) without crashing the server.
5. **Strict Input Typing:** Non-object `arguments` return JSON-RPC `-32602`; invalid JSON returns `-32700`; booleans or out-of-range integers for `max_hops`/`limit` are rejected cleanly.

---

## 4. Example Prompts to Try Inside Claude Code / Cursor / Antigravity

Once connected, try asking your coding agent:
- *"Call `folio_portfolio_summary` and tell me which project we should finish first today."*
- *"Run `uks_check_gates` and `folio_run_preflight` for `AtlasAPI` before we tag a release."*
- *"Search our Playbook Memory (`memory_search_lessons`) for any security or hardware rules before implementing this change."*
- *"We just passed all 27 tests on commit `3a8100e` — call `folio_log_exit_evidence` to close the task and record our verified outcome in UKS."*

---

## 5. Quick Manual Smoke Test

Verify your MCP stdio server directly from any terminal:

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | foliobridge mcp --workspace ./.foliobridge-demo
```
Expected response:
```json
{"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-11-25", "capabilities": {"tools": {"listChanged": false}}, "serverInfo": {"name": "foliobridge", "version": "0.1.0"}}}
```

**Next Step:** Meet the built-in Executive PM Conductor in **[Meridian Prosperity Persona](Meridian-Prosperity-Persona)** →
