"""Unified FolioBridge command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from . import __version__
from .config import COUNCIL_AGENTS, load_workspace_config
from .engines import VALID_MODES, engine_status, meridian_chat
from .hw_probe.cli import collect_hardware_profile, render_markdown
from .mcp_server import FolioBridgeMCPServer
from .memory import (
    export_training_jsonl,
    list_pending_lessons,
    memory_stats,
    record_lesson,
    resolve_pending_lesson,
    search_lessons,
)
from .preflight import run_workspace_preflight
from .priority import rank_portfolio_projects
from .report import generate_project_status_report_html
from .scanner import init_demo_workspace, init_workspace
from .server import create_server
from .tasks import create_task, list_tasks
from .uks import (
    effective_gates,
    list_proposals,
    propose_link,
    query_graph,
    resolve_proposal,
    uks_stats,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="foliobridge",
        description="FolioBridge — Local-First AI Project Manager & Portfolio Control Center",
    )
    parser.add_argument("--version", action="version", version=f"foliobridge {__version__}")
    parser.add_argument(
        "--workspace",
        default=None,
        help="Path to a FolioBridge workspace data dir (or project root containing .foliobridge)",
    )
    ws_parent = argparse.ArgumentParser(add_help=False)
    ws_parent.add_argument(
        "--workspace",
        dest="sub_workspace",
        default=None,
        help="Path to a FolioBridge workspace data dir (or project root containing .foliobridge)",
    )

    sub = parser.add_subparsers(dest="cmd", required=True)

    p_demo = sub.add_parser("demo", help="Initialize the 5-project synthetic demo portfolio (< 2s)")
    p_demo.add_argument("--dir", default=None, help="Target demo workspace directory (default: ./.foliobridge-demo)")
    p_demo.add_argument("--force", action="store_true", help="Reset existing demo directory cleanly")

    p_init = sub.add_parser(
        "init", parents=[ws_parent], help="Auto-discover repositories in a folder and initialize FolioBridge"
    )
    p_init.add_argument("projects_dir", help="Root directory containing your repositories")
    p_init.add_argument("--name", default=None, help="Display name for this portfolio workspace")
    p_init.add_argument("--operator", default="Operator", help="Operator display name")
    p_init.add_argument("--wip-limit", type=int, default=3, help="Max concurrent in_progress tasks (default: 3)")

    sub.add_parser(
        "status", parents=[ws_parent], help="Show portfolio metrics, WIP focus status, memory stats, and hardware tier"
    )

    p_tasks = sub.add_parser("tasks", parents=[ws_parent], help="List or add WIP-guarded portfolio tasks")
    p_tasks.add_argument("--status", default=None)
    p_tasks.add_argument("--project", default=None)
    p_tasks.add_argument("--add", default=None, help="Create a new task with this title")
    p_tasks.add_argument("--quadrant", default="do_now")

    p_mem = sub.add_parser(
        "memory", parents=[ws_parent], help="Inspect, search, record, review, or export Playbook Memory"
    )
    p_mem.add_argument("--add", default=None, help="Record a DLP-checked PM lesson")
    p_mem.add_argument("--search", default=None, help="Search lessons via SQLite FTS5 BM25")
    p_mem.add_argument("--project", default="")
    p_mem.add_argument("--category", default="prosperity")
    p_mem.add_argument("--pending", action="store_true", help="List quarantined MCP lessons awaiting review")
    p_mem.add_argument("--approve", type=int, default=None, help="Approve a quarantined lesson ID")
    p_mem.add_argument("--reject", type=int, default=None, help="Reject and delete a quarantined lesson ID")
    p_mem.add_argument("--export", action="store_true", help="Export ChatML JSONL for LoRA training")

    p_probe = sub.add_parser("probe", help="Run cross-platform hardware silicon & local LLM tier probe")
    p_probe.add_argument("--markdown", action="store_true", help="Print Markdown hardware report")

    p_pri = sub.add_parser(
        "priority", parents=[ws_parent], help="Rank portfolio projects using 5-factor scoring + UKS critical path"
    )
    p_pri.add_argument("--tier", default="all", choices=["all", "priority", "core", "rd", "merged"])
    p_pri.add_argument("--project", default=None, help="Show full breakdown and prompt for a single project")

    p_uks = sub.add_parser(
        "uks", parents=[ws_parent], help="Query Zero-VRAM UKS knowledge graph, inherited gates, and proposals"
    )
    uks_sub = p_uks.add_subparsers(dest="uks_cmd", required=True)
    uks_sub.add_parser("stats", help="Show UKS node, edge, and pending proposal counts")
    p_uq = uks_sub.add_parser("query", help="Traverse UKS graph up to 3 hops from a node")
    p_uq.add_argument("node_id")
    p_uq.add_argument("--hops", type=int, default=2)
    p_uq.add_argument("--relation", default=None)
    p_ug = uks_sub.add_parser("gates", help="Show effective inherited monotonic release gates for a project")
    p_ug.add_argument("project")
    p_up = uks_sub.add_parser("propose", help="Submit a quarantined UKS edge proposal (anti-poisoning)")
    p_up.add_argument("source_id")
    p_up.add_argument("relation")
    p_up.add_argument("target_id")
    p_up.add_argument("--by", default="meridian")
    p_up.add_argument("--rationale", default="")
    p_ul = uks_sub.add_parser("proposals", help="List UKS proposals")
    p_ul.add_argument("--status", default="pending", choices=["pending", "approved", "rejected", "all"])
    p_ua = uks_sub.add_parser("approve", help="Approve and promote a pending UKS proposal")
    p_ua.add_argument("proposal_id", type=int)
    p_ur = uks_sub.add_parser("reject", help="Reject a pending UKS proposal")
    p_ur.add_argument("proposal_id", type=int)

    p_mer = sub.add_parser(
        "meridian", parents=[ws_parent], help="Consult Meridian or a council agent via the 4-tier AI router"
    )
    p_mer.add_argument("message", nargs="+")
    p_mer.add_argument("--agent", default="meridian", choices=list(COUNCIL_AGENTS))
    p_mer.add_argument("--mode", default="auto", choices=list(VALID_MODES))
    p_mer.add_argument("--model", default=None)
    p_mer.add_argument("--project", default=None)
    p_mer.add_argument("--save-briefing", action="store_true")

    sub.add_parser(
        "engines",
        parents=[ws_parent],
        help="Show live status across Grounded, llama.cpp, Ollama, and BYOK Remote AI tiers",
    )

    p_pre = sub.add_parser(
        "preflight", parents=[ws_parent], help="Run deterministic workspace preflight, DLP, and UKS gate checks"
    )
    p_pre.add_argument("--project", default=None)

    sub.add_parser(
        "mcp", parents=[ws_parent], help="Run native MCP 2025-11-25 JSON-RPC 2.0 stdio server (12 tools)"
    )

    p_srv = sub.add_parser(
        "serve",
        parents=[ws_parent],
        help="Start hardened loopback-only Dual-Surface Web UI (/ Control Center + /overview/)",
    )
    p_srv.add_argument("--host", default="127.0.0.1", help="Loopback bind host (127.0.0.1, localhost, or ::1)")
    p_srv.add_argument("--port", type=int, default=None, help="Bind port (default: workspace web_port or 8765)")
    p_srv.add_argument(
        "--open", dest="open_browser", action="store_true", help="Open Control Center in default browser"
    )
    p_srv.add_argument(
        "--overview", action="store_true", help="When combined with --open, open /overview/ instead of /"
    )

    p_rep = sub.add_parser(
        "report",
        parents=[ws_parent],
        help="Generate standalone printable Zero-CDN HTML Project Report & Status document",
    )
    p_rep.add_argument("--out", default=None, help="Write HTML report to file path (prints to stdout if omitted)")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    ws_arg = getattr(args, "sub_workspace", None) or args.workspace

    try:
        if args.cmd == "demo":
            dest = Path(args.dir) if args.dir else None
            res = init_demo_workspace(dest, force=args.force)
            print(json.dumps(res, indent=2))
            return 0

        if args.cmd == "init":
            root = Path(args.projects_dir)
            explicit_ws = Path(ws_arg) if ws_arg else None
            res = init_workspace(
                root,
                data_dir=explicit_ws,
                workspace_name=args.name,
                operator_name=args.operator,
                wip_limit=args.wip_limit,
            )
            print(json.dumps(res, indent=2))
            return 0

        if args.cmd == "probe":
            profile = collect_hardware_profile(redact=True)
            if args.markdown:
                print(render_markdown(profile))
            else:
                print(json.dumps(profile, indent=2))
            return 0

        cfg = load_workspace_config(ws_arg)

        if args.cmd == "status":
            snap = {}
            if cfg.snapshot_path.is_file():
                snap = json.loads(cfg.snapshot_path.read_text(encoding="utf-8-sig"))
            t_res = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit, default_owner=cfg.operator_name)
            m_res = memory_stats(cfg.db_path)
            u_res = uks_stats(cfg.db_path)
            out = {
                "workspace": cfg.to_dict(),
                "portfolio_stats": (snap.get("metadata") or {}).get("portfolio_stats", {}),
                "tasks": t_res["metrics"],
                "memory": {
                    "approved_lessons": m_res["approved_lessons"],
                    "recorded_briefings": m_res["recorded_briefings"],
                    "lora_ready": m_res["lora_ready"],
                },
                "uks": {
                    "nodes": u_res["nodes"],
                    "edges": u_res["edges"],
                    "pending_proposals": u_res["pending_proposals"],
                },
            }
            print(json.dumps(out, indent=2))
            return 0

        if args.cmd == "priority":
            snap = {}
            if cfg.snapshot_path.is_file():
                snap = json.loads(cfg.snapshot_path.read_text(encoding="utf-8-sig"))
            ranked = rank_portfolio_projects(snap, db_path=cfg.db_path, weights=cfg.priority_weights)
            if args.project:
                target = args.project.strip().lower()
                ranked = [r for r in ranked if r["key"].lower() == target or r["name"].lower() == target]
            elif args.tier != "all":
                ranked = [r for r in ranked if r["tier"] == args.tier]
            print(json.dumps({"count": len(ranked), "projects": ranked}, indent=2))
            return 0

        if args.cmd == "uks":
            if args.uks_cmd == "stats":
                print(json.dumps(uks_stats(cfg.db_path), indent=2))
                return 0
            if args.uks_cmd == "query":
                print(
                    json.dumps(
                        query_graph(cfg.db_path, args.node_id, max_hops=args.hops, relation=args.relation),
                        indent=2,
                    )
                )
                return 0
            if args.uks_cmd == "gates":
                nid = args.project if ":" in args.project else f"project:{args.project}"
                print(json.dumps(effective_gates(cfg.db_path, nid), indent=2))
                return 0
            if args.uks_cmd == "propose":
                res = propose_link(
                    cfg.db_path,
                    proposed_by=args.by,
                    source_id=args.source_id,
                    target_id=args.target_id,
                    relation=args.relation,
                    rationale=args.rationale,
                )
                print(json.dumps(res, indent=2))
                return 0
            if args.uks_cmd == "proposals":
                print(json.dumps({"proposals": list_proposals(cfg.db_path, status=args.status)}, indent=2))
                return 0
            if args.uks_cmd == "approve":
                print(json.dumps(resolve_proposal(cfg.db_path, args.proposal_id, approve=True), indent=2))
                return 0
            if args.uks_cmd == "reject":
                print(json.dumps(resolve_proposal(cfg.db_path, args.proposal_id, approve=False), indent=2))
                return 0

        if args.cmd == "meridian":
            res = meridian_chat(
                cfg,
                " ".join(args.message),
                agent=args.agent,
                mode=args.mode,
                model=args.model,
                project=args.project,
                save_briefing=args.save_briefing,
            )
            print(json.dumps(res, indent=2))
            return 0

        if args.cmd == "engines":
            print(json.dumps(engine_status(cfg), indent=2))
            return 0

        if args.cmd == "preflight":
            res = run_workspace_preflight(cfg, project=args.project)
            print(json.dumps(res, indent=2))
            return 0 if res["ok"] else 1

        if args.cmd == "mcp":
            return FolioBridgeMCPServer(cfg).serve_stdio()

        if args.cmd == "report":
            html_doc = generate_project_status_report_html(cfg)
            if args.out:
                out_path = Path(args.out).expanduser().resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(html_doc, encoding="utf-8")
                print(json.dumps({"ok": True, "path": str(out_path), "bytes": len(html_doc.encode("utf-8"))}, indent=2))
            else:
                print(html_doc)
            return 0

        if args.cmd == "serve":
            srv = create_server(cfg, host=args.host, port=args.port)
            bound_host, bound_port = srv.server_address[:2]
            url_host = f"[{bound_host}]" if ":" in str(bound_host) else str(bound_host)
            base_url = f"http://{url_host}:{bound_port}"
            print(f"FolioBridge Control Center : {base_url}/", flush=True)
            print(f"FolioBridge Overview       : {base_url}/overview/", flush=True)
            print(f"Standalone HTML Report     : {base_url}/api/report/html?download=1", flush=True)
            print(f"Workspace                  : {cfg.workspace_name}", flush=True)
            if args.open_browser:
                webbrowser.open(f"{base_url}/overview/" if args.overview else f"{base_url}/")
            try:
                srv.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                srv.server_close()
            return 0

        if args.cmd == "tasks":
            if args.add:
                res = create_task(
                    cfg.tasks_path,
                    {
                        "title": args.add,
                        "project": args.project or "",
                        "status": args.status or "queued",
                        "quadrant": args.quadrant,
                        "owner": cfg.operator_name,
                    },
                    wip_limit=cfg.wip_limit,
                    default_owner=cfg.operator_name,
                )
                print(json.dumps(res, indent=2))
                return 0
            res = list_tasks(
                cfg.tasks_path,
                status=args.status,
                project=args.project,
                wip_limit=cfg.wip_limit,
                default_owner=cfg.operator_name,
            )
            print(json.dumps(res, indent=2))
            return 0

        if args.cmd == "memory":
            if args.add:
                res = record_lesson(
                    cfg.db_path,
                    guidance=args.add,
                    project=args.project,
                    category=args.category,
                )
                print(json.dumps(res, indent=2))
                return 0
            if args.pending:
                print(json.dumps({"pending_lessons": list_pending_lessons(cfg.db_path)}, indent=2))
                return 0
            if args.approve is not None:
                print(json.dumps(resolve_pending_lesson(cfg.db_path, args.approve, approve=True), indent=2))
                return 0
            if args.reject is not None:
                print(json.dumps(resolve_pending_lesson(cfg.db_path, args.reject, approve=False), indent=2))
                return 0
            if args.search is not None:
                hits = search_lessons(cfg.db_path, args.search, project=args.project or None)
                print(json.dumps({"query": args.search, "matches": hits}, indent=2))
                return 0
            if args.export:
                print(json.dumps(export_training_jsonl(cfg.db_path), indent=2))
                return 0
            print(json.dumps(memory_stats(cfg.db_path), indent=2))
            return 0

    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
