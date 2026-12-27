"""Deterministic workspace preflight gate verifying snapshot parity, tasks, DLP, and UKS gates."""

from __future__ import annotations

import json
from typing import Any

from .config import WorkspaceConfig
from .dlp import check_dlp
from .memory import memory_stats
from .tasks import list_tasks
from .uks import effective_gates, uks_stats


def run_workspace_preflight(cfg: WorkspaceConfig, *, project: str | None = None) -> dict[str, Any]:
    """Run read-only deterministic preflight checks across workspace artifacts and UKS gates."""
    checks: list[dict[str, Any]] = []

    # 1. Config & snapshot validity
    snap_ok = False
    snap: dict[str, Any] = {}
    if cfg.snapshot_path.is_file():
        try:
            snap = json.loads(cfg.snapshot_path.read_text(encoding="utf-8-sig"))
            snap_ok = isinstance(snap, dict) and isinstance(snap.get("projects"), dict)
        except (OSError, json.JSONDecodeError):
            snap_ok = False
    checks.append(
        {
            "gate": "workspace_snapshot_valid",
            "passed": snap_ok,
            "detail": f"{len(snap.get('projects', {}))} project(s) loaded"
            if snap_ok
            else "Missing or invalid portfolio_snapshot.json (run `foliobridge init` or `foliobridge demo`).",
        }
    )

    # 2. Tasks JSON & WIP Focus Guard check
    t_ok = False
    t_detail = ""
    try:
        t_res = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit, default_owner=cfg.operator_name)
        m = t_res["metrics"]
        t_ok = not m["wip_over_limit"]
        t_detail = f"{m['total']} task(s) | WIP {m['wip_count']}/{m['wip_limit']} | overdue={m['overdue_count']}"
    except Exception as exc:
        t_detail = f"Task load error: {exc}"
    checks.append({"gate": "tasks_and_wip_guard", "passed": t_ok, "detail": t_detail})

    # 3. Sixth-Law DLP scan on snapshot, tasks & briefs
    dlp_hits: list[str] = []
    if cfg.snapshot_path.is_file():
        hit = check_dlp(cfg.snapshot_path.read_text(encoding="utf-8-sig", errors="ignore"))
        if hit:
            dlp_hits.append(f"portfolio_snapshot.json ({hit})")
    if cfg.tasks_path.is_file():
        hit = check_dlp(cfg.tasks_path.read_text(encoding="utf-8-sig", errors="ignore"))
        if hit:
            dlp_hits.append(f"tasks.json ({hit})")
    if cfg.briefs_dir.is_dir():
        for brief in sorted(cfg.briefs_dir.glob("*.md")):
            hit = check_dlp(brief.read_text(encoding="utf-8", errors="ignore"))
            if hit:
                dlp_hits.append(f"briefs/{brief.name} ({hit})")
    checks.append(
        {
            "gate": "sixth_law_dlp_clean",
            "passed": len(dlp_hits) == 0,
            "detail": "Zero secrets or raw user-home paths detected" if not dlp_hits else ", ".join(dlp_hits),
        }
    )

    # 4. Zero-VRAM UKS & Playbook Memory health
    u_stats = uks_stats(cfg.db_path)
    m_stats = memory_stats(cfg.db_path)
    uks_ok = u_stats["nodes"] > 0
    checks.append(
        {
            "gate": "uks_and_memory_ready",
            "passed": uks_ok,
            "detail": (
                f"UKS {u_stats['nodes']} nodes / {u_stats['edges']} edges "
                f"(pending proposals={u_stats['pending_proposals']}) | "
                f"Playbook lessons={m_stats['approved_lessons']}"
            ),
        }
    )

    # 5. Optional project-specific UKS effective gates + security alert check
    project_gates: list[dict[str, Any]] = []
    if project:
        projects_map = snap.get("projects") or {}
        matched_key = next((k for k in projects_map if k.lower() == project.strip().lower()), None)
        if matched_key:
            p_obj = projects_map[matched_key]
            g_res = effective_gates(cfg.db_path, f"project:{matched_key}")
            project_gates = g_res["gates"]
            alerts = int(p_obj.get("security_alerts") or 0)
            checks.append(
                {
                    "gate": f"project_gates:{matched_key}",
                    "passed": alerts == 0 and len(g_res["blocked_override_warnings"]) == 0,
                    "detail": (
                        f"{len(project_gates)} effective UKS gate(s) | "
                        f"security_alerts={alerts} | override_blocks={len(g_res['blocked_override_warnings'])}"
                    ),
                }
            )
        else:
            checks.append(
                {
                    "gate": f"project_gates:{project}",
                    "passed": False,
                    "detail": f"Project {project!r} not found in portfolio_snapshot.json",
                }
            )

    passed_all = all(c["passed"] for c in checks)
    return {
        "ok": passed_all,
        "workspace": cfg.workspace_name,
        "checks": checks,
        "project_gates": project_gates,
    }
