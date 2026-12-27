"""Unified FolioBridge command-line interface (Milestone 1)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import load_workspace_config
from .hw_probe.cli import collect_hardware_profile, render_markdown
from .memory import export_training_jsonl, memory_stats, record_lesson, search_lessons
from .scanner import init_demo_workspace, init_workspace
from .tasks import create_task, list_tasks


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
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_demo = sub.add_parser("demo", help="Initialize the 5-project synthetic demo portfolio (< 2s)")
    p_demo.add_argument("--dir", default=None, help="Target demo workspace directory (default: ./.foliobridge-demo)")
    p_demo.add_argument("--force", action="store_true", help="Reset existing demo directory cleanly")

    p_init = sub.add_parser("init", help="Auto-discover repositories in a folder and initialize FolioBridge")
    p_init.add_argument("projects_dir", help="Root directory containing your repositories")
    p_init.add_argument("--name", default=None, help="Display name for this portfolio workspace")
    p_init.add_argument("--operator", default="Operator", help="Operator display name")
    p_init.add_argument("--wip-limit", type=int, default=3, help="Max concurrent in_progress tasks (default: 3)")

    sub.add_parser("status", help="Show portfolio metrics, WIP focus status, memory stats, and hardware tier")

    p_tasks = sub.add_parser("tasks", help="List or add WIP-guarded portfolio tasks")
    p_tasks.add_argument("--status", default=None)
    p_tasks.add_argument("--project", default=None)
    p_tasks.add_argument("--add", default=None, help="Create a new task with this title")
    p_tasks.add_argument("--quadrant", default="do_now")

    p_mem = sub.add_parser("memory", help="Inspect, search, record, or export Playbook Memory")
    p_mem.add_argument("--add", default=None, help="Record a DLP-checked PM lesson")
    p_mem.add_argument("--search", default=None, help="Search lessons via SQLite FTS5 BM25")
    p_mem.add_argument("--project", default="")
    p_mem.add_argument("--category", default="prosperity")
    p_mem.add_argument("--export", action="store_true", help="Export ChatML JSONL for LoRA training")

    p_probe = sub.add_parser("probe", help="Run cross-platform hardware silicon & local LLM tier probe")
    p_probe.add_argument("--markdown", action="store_true", help="Print Markdown hardware report")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.cmd == "demo":
            dest = Path(args.dir) if args.dir else None
            res = init_demo_workspace(dest, force=args.force)
            print(json.dumps(res, indent=2))
            return 0

        if args.cmd == "init":
            root = Path(args.projects_dir)
            explicit_ws = Path(args.workspace) if args.workspace else None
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

        cfg = load_workspace_config(args.workspace)

        if args.cmd == "status":
            snap = {}
            if cfg.snapshot_path.is_file():
                snap = json.loads(cfg.snapshot_path.read_text(encoding="utf-8-sig"))
            t_res = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit, default_owner=cfg.operator_name)
            m_res = memory_stats(cfg.db_path)
            out = {
                "workspace": cfg.to_dict(),
                "portfolio_stats": (snap.get("metadata") or {}).get("portfolio_stats", {}),
                "tasks": t_res["metrics"],
                "memory": {
                    "approved_lessons": m_res["approved_lessons"],
                    "recorded_briefings": m_res["recorded_briefings"],
                    "lora_ready": m_res["lora_ready"],
                },
            }
            print(json.dumps(out, indent=2))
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
