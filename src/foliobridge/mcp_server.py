"""Native Outbound MCP 2025-11-25 JSON-RPC 2.0 Stdio Server for FolioBridge (0 pip deps).

Exposes 12 deterministic & proposal-gated portfolio tools directly to Claude Code, Cursor,
Antigravity, Windsurf, and Claude Desktop over strict line-delimited JSON-RPC 2.0 stdio.
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from . import __version__
from .config import WorkspaceConfig
from .dlp import assert_dlp_clean, redact_user_home
from .engines.grounded import load_snapshot
from .hw_probe.cli import collect_hardware_profile
from .memory import record_lesson, search_lessons
from .preflight import run_workspace_preflight
from .priority import rank_portfolio_projects
from .tasks import create_task, list_tasks, update_task
from .uks import (
    effective_gates,
    propose_link,
    query_graph,
    upsert_edge,
    upsert_node,
)

MCP_PROTOCOL_VERSION = "2025-11-25"
_VALID_TIERS = frozenset({"all", "priority", "core", "rd", "merged"})
_PROPOSE_TASK_STATUSES = frozenset({"queued", "in_progress", "blocked"})


def _require_bounded_int(args: dict[str, Any], key: str, default: int, *, minimum: int, maximum: int) -> int:
    if key not in args or args[key] is None:
        return default
    raw = args[key]
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"Parameter {key!r} must be an integer between {minimum} and {maximum}")
    if raw < minimum or raw > maximum:
        raise ValueError(f"Parameter {key!r} must be between {minimum} and {maximum} (got {raw})")
    return raw

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "folio_portfolio_summary",
        "description": "Return ranked portfolio priorities, live WIP focus metrics, test totals, and alert counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tier": {
                    "type": "string",
                    "enum": ["all", "priority", "core", "rd", "merged"],
                    "default": "all",
                }
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "folio_get_next_prompt",
        "description": (
            "Generate a plain-English summary, next steps, inherited UKS gates, "
            "and handoff prompt for a project."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string", "minLength": 1}},
            "required": ["project"],
            "additionalProperties": False,
        },
    },
    {
        "name": "folio_list_tasks",
        "description": "List portfolio Kanban tasks filtered by status, project, or quadrant plus live WIP metrics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["queued", "in_progress", "blocked", "done"]},
                "project": {"type": "string"},
                "quadrant": {"type": "string", "enum": ["do_now", "schedule", "delegate", "park"]},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "folio_propose_task",
        "description": (
            "Create a DLP-checked, WIP-guarded task (defaults to 'queued'; "
            "rejects WIP overflow unless force_wip=true)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "minLength": 1},
                "project": {"type": "string"},
                "status": {"type": "string", "enum": ["queued", "in_progress", "blocked"], "default": "queued"},
                "quadrant": {"type": "string", "enum": ["do_now", "schedule", "delegate", "park"], "default": "do_now"},
                "notes": {"type": "string"},
                "due": {"type": "string"},
                "force_wip": {"type": "boolean", "default": False},
            },
            "required": ["title"],
            "additionalProperties": False,
        },
    },
    {
        "name": "folio_log_exit_evidence",
        "description": (
            "Attach verifiable exit evidence (commit SHA / test summary) to a task "
            "and record a verified UKS outcome."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string", "minLength": 1},
                "evidence": {"type": "string", "minLength": 3},
                "mark_done": {"type": "boolean", "default": True},
            },
            "required": ["task_id", "evidence"],
            "additionalProperties": False,
        },
    },
    {
        "name": "folio_run_preflight",
        "description": (
            "Execute deterministic workspace preflight checks "
            "(snapshot parity, WIP guard, Sixth-Law DLP, UKS gates)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string"}},
            "additionalProperties": False,
        },
    },
    {
        "name": "folio_hardware_profile",
        "description": "Run redacted cross-platform host silicon probe and return safe VRAM ceiling & local LLM tier.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "uks_query_graph",
        "description": (
            "Traverse the Zero-VRAM UKS knowledge graph up to 3 hops from a node_id "
            "with inherited safety gates."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string", "minLength": 1},
                "max_hops": {"type": "integer", "minimum": 1, "maximum": 3, "default": 2},
                "relation": {"type": "string"},
            },
            "required": ["node_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "uks_check_gates",
        "description": (
            "Return all direct and inherited monotonic release gates for a project "
            "(non-overridable safety rules)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string", "minLength": 1}},
            "required": ["project"],
            "additionalProperties": False,
        },
    },
    {
        "name": "uks_propose_link",
        "description": (
            "Submit a quarantined UKS edge proposal into uks_proposals "
            "(anti-poisoning: never mutates active UKS edges directly)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_id": {"type": "string", "minLength": 1},
                "target_id": {"type": "string", "minLength": 1},
                "relation": {
                    "type": "string",
                    "enum": [
                        "is_a",
                        "part_of",
                        "depends_on",
                        "blocks",
                        "requires_gate",
                        "caused_outcome",
                        "uses_runtime",
                        "overrides",
                    ],
                },
                "rationale": {"type": "string"},
                "proposed_by": {"type": "string", "default": "mcp:agent"},
            },
            "required": ["source_id", "target_id", "relation"],
            "additionalProperties": False,
        },
    },
    {
        "name": "memory_search_lessons",
        "description": "Search approved Playbook Memory lessons via Zero-VRAM SQLite FTS5 BM25.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "project": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 6},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "memory_record_lesson",
        "description": (
            "Record a DLP-checked PM/engineering lesson into Playbook Memory quarantine "
            "(approved=false until operator reviews)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "guidance": {"type": "string", "minLength": 5},
                "project": {"type": "string"},
                "category": {"type": "string", "default": "general"},
                "prompt_context": {"type": "string"},
                "outcome": {"type": "string"},
            },
            "required": ["guidance"],
            "additionalProperties": False,
        },
    },
]


class FolioBridgeMCPServer:
    """Pure-stdlib JSON-RPC 2.0 MCP 2025-11-25 server bound to a WorkspaceConfig."""

    def __init__(self, cfg: WorkspaceConfig) -> None:
        self.cfg = cfg

    def dispatch_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(arguments, dict):
            raise ValueError("Tool 'arguments' must be a JSON object")
        args = arguments

        if name == "folio_portfolio_summary":
            tier = str(args.get("tier") or "all").strip().lower()
            if tier not in _VALID_TIERS:
                raise ValueError(f"Invalid tier {tier!r}; allowed: {sorted(_VALID_TIERS)}")
            snap = load_snapshot(self.cfg)
            ranked = rank_portfolio_projects(snap, db_path=self.cfg.db_path, weights=self.cfg.priority_weights)
            if tier != "all":
                ranked = [r for r in ranked if r["tier"] == tier]
            t_res = list_tasks(self.cfg.tasks_path, wip_limit=self.cfg.wip_limit, default_owner=self.cfg.operator_name)
            return {
                "workspace": self.cfg.workspace_name,
                "wip": t_res["metrics"],
                "projects": [
                    {
                        "rank": r["rank"],
                        "key": r["key"],
                        "name": r["name"],
                        "tier": r["tier"],
                        "priority_score": r["priority_score"],
                        "tests": r["tests"],
                        "security_alerts": r["security_alerts"],
                        "why_ranked_here": r["why_ranked_here"],
                    }
                    for r in ranked
                ],
            }

        if name == "folio_get_next_prompt":
            target = str(args.get("project") or "").strip().lower()
            if not target:
                raise ValueError("'project' is required")
            snap = load_snapshot(self.cfg)
            ranked = rank_portfolio_projects(snap, db_path=self.cfg.db_path, weights=self.cfg.priority_weights)
            match = next((r for r in ranked if r["key"].lower() == target or r["name"].lower() == target), None)
            if not match:
                raise KeyError(f"Project not found: {args.get('project')!r}")
            return match

        if name == "folio_list_tasks":
            return list_tasks(
                self.cfg.tasks_path,
                status=args.get("status"),
                project=args.get("project"),
                quadrant=args.get("quadrant"),
                wip_limit=self.cfg.wip_limit,
                default_owner=self.cfg.operator_name,
            )

        if name == "folio_propose_task":
            raw_title = args.get("title")
            if not isinstance(raw_title, str) or not raw_title.strip():
                raise ValueError("'title' must be a non-empty string")
            raw_status = str(args.get("status") or "queued").strip().lower()
            if raw_status not in _PROPOSE_TASK_STATUSES:
                raise ValueError(
                    f"Invalid status {raw_status!r} for folio_propose_task; allowed: {sorted(_PROPOSE_TASK_STATUSES)}. "
                    "Use folio_log_exit_evidence to mark tasks done with verifiable evidence."
                )
            payload = {
                "title": raw_title,
                "project": args.get("project") or "",
                "status": raw_status,
                "quadrant": args.get("quadrant") or "do_now",
                "notes": args.get("notes") or "",
                "due": args.get("due") or "",
                "force_wip": bool(args.get("force_wip", False)),
                "owner": self.cfg.operator_name,
            }
            return create_task(
                self.cfg.tasks_path,
                payload,
                wip_limit=self.cfg.wip_limit,
                default_owner=self.cfg.operator_name,
            )

        if name == "folio_log_exit_evidence":
            raw_tid = args.get("task_id")
            raw_ev = args.get("evidence")
            if not isinstance(raw_tid, str) or not raw_tid.strip():
                raise ValueError("'task_id' must be a non-empty string")
            if not isinstance(raw_ev, str) or len(raw_ev.strip()) < 3:
                raise ValueError("'evidence' must be a string with at least 3 characters")
            task_id = raw_tid.strip()
            evidence = raw_ev.strip()
            assert_dlp_clean(task_id, evidence)
            mark_done = bool(args.get("mark_done", True))
            patch: dict[str, Any] = {"evidence": evidence}
            if mark_done:
                patch["status"] = "done"
            updated = update_task(
                self.cfg.tasks_path,
                task_id,
                patch,
                wip_limit=self.cfg.wip_limit,
                default_owner=self.cfg.operator_name,
            )
            # Deterministic verifier records verified outcome into Zero-VRAM UKS
            t_node = f"task:{task_id}"
            m_node = f"milestone:verified-{task_id}"
            upsert_node(
                self.cfg.db_path,
                node_id=t_node,
                node_type="task",
                label=updated["task"]["title"],
                attributes={"status": updated["task"]["status"], "has_evidence": True},
                source="verifier:mcp_evidence",
            )
            upsert_node(
                self.cfg.db_path,
                node_id=m_node,
                node_type="milestone",
                label=f"Verified exit evidence for {task_id}",
                attributes={"evidence": evidence},
                source="verifier:mcp_evidence",
            )
            upsert_edge(
                self.cfg.db_path,
                source_id=t_node,
                target_id=m_node,
                relation="caused_outcome",
                evidence=evidence,
                source="verifier:mcp_evidence",
            )
            task_proj = str(updated["task"].get("project") or "").strip()
            if task_proj:
                proj_nid = task_proj if ":" in task_proj else f"project:{task_proj}"
                if query_graph(self.cfg.db_path, proj_nid, max_hops=1).get("found"):
                    upsert_edge(
                        self.cfg.db_path,
                        source_id=t_node,
                        target_id=proj_nid,
                        relation="part_of",
                        evidence=f"Verified task belongs to {task_proj}",
                        source="verifier:mcp_evidence",
                    )
            updated["uks_outcome_recorded"] = m_node
            return updated

        if name == "folio_run_preflight":
            return run_workspace_preflight(self.cfg, project=args.get("project"))

        if name == "folio_hardware_profile":
            return collect_hardware_profile(redact=True)

        if name == "uks_query_graph":
            max_hops = _require_bounded_int(args, "max_hops", 2, minimum=1, maximum=3)
            return query_graph(
                self.cfg.db_path,
                str(args.get("node_id") or ""),
                max_hops=max_hops,
                relation=args.get("relation"),
            )

        if name == "uks_check_gates":
            raw_proj = str(args.get("project") or "").strip()
            if not raw_proj:
                raise ValueError("'project' is required")
            nid = raw_proj if ":" in raw_proj else f"project:{raw_proj}"
            return effective_gates(self.cfg.db_path, nid)

        if name == "uks_propose_link":
            return propose_link(
                self.cfg.db_path,
                proposed_by=str(args.get("proposed_by") or "mcp:agent"),
                source_id=str(args.get("source_id") or ""),
                target_id=str(args.get("target_id") or ""),
                relation=str(args.get("relation") or ""),
                rationale=str(args.get("rationale") or ""),
            )

        if name == "memory_search_lessons":
            limit = _require_bounded_int(args, "limit", 6, minimum=1, maximum=20)
            hits = search_lessons(
                self.cfg.db_path,
                query=str(args.get("query") or ""),
                project=args.get("project"),
                limit=limit,
            )
            return {"matches": hits, "count": len(hits)}

        if name == "memory_record_lesson":
            raw_guidance = args.get("guidance")
            if not isinstance(raw_guidance, str) or len(raw_guidance.strip()) < 5:
                raise ValueError("'guidance' must be a string with at least 5 characters")
            # Anti-poisoning invariant: external MCP callers ALWAYS write into quarantine (approved=False).
            rec = record_lesson(
                self.cfg.db_path,
                guidance=raw_guidance,
                project=str(args.get("project") or ""),
                category=str(args.get("category") or "general"),
                prompt_context=str(args.get("prompt_context") or ""),
                outcome=str(args.get("outcome") or ""),
                agent="mcp",
                approved=False,
            )
            return {"lesson": rec, "quarantined": True}

        raise KeyError(f"Unknown MCP tool: {name!r}")

    def handle_request(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Process one JSON-RPC 2.0 request object; return None for notifications."""
        if not isinstance(message, dict) or not isinstance(message.get("method"), str) or not message["method"].strip():
            return {
                "jsonrpc": "2.0",
                "id": message.get("id") if isinstance(message, dict) else None,
                "error": {"code": -32600, "message": "Invalid JSON-RPC request"},
            }
        req_id = message.get("id")
        method = message["method"].strip()
        params = message.get("params") if "params" in message else {}

        # Notifications have no 'id' and MUST NOT receive a response
        if req_id is None and method.startswith("notifications/"):
            return None

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "foliobridge", "version": __version__},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOL_SCHEMAS}}

        if method == "tools/call":
            if not isinstance(params, dict) or not isinstance(params.get("name"), str) or not params["name"].strip():
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "tools/call requires string 'name'"},
                }
            raw_args = params.get("arguments")
            if raw_args is not None and not isinstance(raw_args, dict):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "tools/call 'arguments' must be an object"},
                }
            tool_name = params["name"].strip()
            tool_args = raw_args if isinstance(raw_args, dict) else {}
            try:
                result_obj = self.dispatch_tool(tool_name, tool_args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(result_obj, indent=2, ensure_ascii=False)}],
                        "isError": False,
                    },
                }
            except Exception as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    {"ok": False, "error": redact_user_home(str(exc))},
                                    ensure_ascii=False,
                                ),
                            }
                        ],
                        "isError": True,
                    },
                }

        if req_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
        """Run newline-delimited JSON-RPC 2.0 MCP loop until EOF."""
        in_stream = stdin or sys.stdin
        out_stream = stdout or sys.stdout
        for raw_line in in_stream:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                err_resp = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {exc}"},
                }
                out_stream.write(json.dumps(err_resp, ensure_ascii=False) + "\n")
                out_stream.flush()
                continue
            resp = self.handle_request(msg)
            if resp is not None:
                out_stream.write(json.dumps(resp, ensure_ascii=False) + "\n")
                out_stream.flush()
        return 0
