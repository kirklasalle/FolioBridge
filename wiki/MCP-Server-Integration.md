# Native MCP `2025-11-25` Server Integration

![Native MCP Bridge — Film Noir](assets/mcp_bridge_noir.png)

FolioBridge ships a **zero-dependency outbound MCP server** (`foliobridge mcp`) so AI coding agents can query priorities, inspect inherited UKS gates, retrieve Playbook Memory, log verified exit evidence, and propose tasks without losing context across `/clear` resets.

## 1-Click Client Setup

Add FolioBridge to **Claude Code**, **Claude Desktop**, **Cursor**, **Windsurf**, or **Antigravity** (templates in `configs/mcp-clients/`):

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

## Live v0.1 Outbound Tool Surface (12 Tools)

| Tool | Mode | Purpose |
| :--- | :---: | :--- |
| `folio_portfolio_summary` | Read | Ranked priority queue, WIP status (`n/3`), health & test totals |
| `folio_get_next_prompt` | Read | Plain-English summary, next steps, UKS gates, and ready-to-execute prompt |
| `folio_list_tasks` | Read | Filter Kanban tasks by status, project, or Eisenhower quadrant |
| `folio_propose_task` | Gated | DLP + `WIP <= 3` checked task proposal (blocks `status="done"` without evidence) |
| `folio_log_exit_evidence` | Verifier | Attaches commit SHA / test counts and records UKS `caused_outcome` + `part_of` |
| `folio_run_preflight` | Read | Executes deterministic workspace preflight & effective UKS gates |
| `folio_hardware_profile` | Read | Runs redacted host silicon probe + recommended local LLM tier |
| `uks_query_graph` | Read | 1–3 hop verified UKS traversal with inherited safety gates |
| `uks_check_gates` | Read | Effective monotonic release gates for any project |
| `uks_propose_link` | Gated | Queues proposed UKS relation in `uks_proposals` (never direct writes) |
| `memory_search_lessons` | Read | FTS5 BM25 retrieval across approved Playbook Memory lessons |
| `memory_record_lesson` | Gated | DLP-checked lesson queued in quarantine (`approved=0`) until operator review |
