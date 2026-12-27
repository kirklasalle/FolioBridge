"""Atomic, WIP-guarded, DLP-checked portfolio task store for FolioBridge."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .config import DEFAULT_WIP_LIMIT
from .dlp import assert_dlp_clean

VALID_STATUSES: tuple[str, ...] = ("queued", "in_progress", "blocked", "done")
VALID_QUADRANTS: tuple[str, ...] = ("do_now", "schedule", "delegate", "park")

_TASKS_LOCK = threading.Lock()
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _atomic_write_json(dest: Path, payload: Any) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(dest.parent), prefix=f".{dest.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _normalize_task(raw: dict[str, Any], default_owner: str = "Operator") -> dict[str, Any]:
    status = str(raw.get("status") or "queued").strip().lower()
    if status not in VALID_STATUSES:
        status = "queued"
    quadrant = str(raw.get("quadrant") or "").strip().lower()
    if quadrant and quadrant not in VALID_QUADRANTS:
        quadrant = ""
    out: dict[str, Any] = {
        "id": str(raw.get("id") or "").strip(),
        "title": str(raw.get("title") or "").strip(),
        "owner": str(raw.get("owner") or default_owner).strip(),
        "due": str(raw.get("due") or "").strip(),
        "status": status,
        "notes": str(raw.get("notes") or "").strip(),
    }
    for opt_key in ("project", "cluster", "evidence", "updated_utc"):
        val = raw.get(opt_key)
        if val is not None and str(val).strip():
            out[opt_key] = str(val).strip()
    if quadrant:
        out["quadrant"] = quadrant
    return out


def _read_raw_tasks(tasks_path: Path, default_owner: str = "Operator") -> list[dict[str, Any]]:
    if not tasks_path.exists():
        return []
    data = json.loads(tasks_path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array in {tasks_path}")
    return [_normalize_task(item, default_owner=default_owner) for item in data if isinstance(item, dict)]


def _compute_metrics(tasks: list[dict[str, Any]], wip_limit: int = DEFAULT_WIP_LIMIT) -> dict[str, Any]:
    counts = {st: 0 for st in VALID_STATUSES}
    quadrants = {q: 0 for q in VALID_QUADRANTS}
    today_iso = date.today().isoformat()
    overdue = 0
    for t in tasks:
        st = t.get("status", "queued")
        if st in counts:
            counts[st] += 1
        q = t.get("quadrant")
        if q in quadrants:
            quadrants[q] += 1
        due = t.get("due") or ""
        if st != "done" and re.match(r"^\d{4}-\d{2}-\d{2}$", due) and due < today_iso:
            overdue += 1
    wip_count = counts["in_progress"]
    return {
        "total": len(tasks),
        "counts_by_status": counts,
        "counts_by_quadrant": quadrants,
        "wip_count": wip_count,
        "wip_limit": wip_limit,
        "wip_over_limit": wip_count > wip_limit,
        "wip_remaining": max(0, wip_limit - wip_count),
        "overdue_count": overdue,
    }


def list_tasks(
    tasks_path: Path,
    *,
    status: str | None = None,
    project: str | None = None,
    quadrant: str | None = None,
    wip_limit: int = DEFAULT_WIP_LIMIT,
    default_owner: str = "Operator",
) -> dict[str, Any]:
    """Return normalized tasks plus live WIP and prosperity focus metrics."""
    with _TASKS_LOCK:
        all_tasks = _read_raw_tasks(tasks_path, default_owner=default_owner)
    metrics = _compute_metrics(all_tasks, wip_limit=wip_limit)
    filtered = all_tasks
    if status:
        s_low = status.strip().lower()
        filtered = [t for t in filtered if t.get("status") == s_low]
    if project:
        p_low = project.strip().lower()
        filtered = [t for t in filtered if (t.get("project") or "").lower() == p_low]
    if quadrant:
        q_low = quadrant.strip().lower()
        filtered = [t for t in filtered if (t.get("quadrant") or "").lower() == q_low]
    return {"tasks": filtered, "metrics": metrics}


def _make_task_id(title: str, existing_ids: set[str], project: str | None = None) -> str:
    prefix = _SLUG_RE.sub("-", (project or "fb").lower()).strip("-")[:18] or "fb"
    slug = _SLUG_RE.sub("-", title.lower()).strip("-")[:28] or "task"
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    base = f"{prefix}-{slug}-{stamp}"
    candidate = base
    n = 2
    while candidate in existing_ids:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def create_task(
    tasks_path: Path,
    payload: dict[str, Any],
    *,
    wip_limit: int = DEFAULT_WIP_LIMIT,
    default_owner: str = "Operator",
) -> dict[str, Any]:
    """Create and persist a new task with Sixth-Law DLP validation and WIP Focus Guard."""
    if not isinstance(payload, dict):
        raise ValueError("Task payload must be a JSON object")
    title = str(payload.get("title") or "").strip()
    if not title:
        raise ValueError("Task 'title' is required")
    status = str(payload.get("status") or "queued").strip().lower()
    if status not in VALID_STATUSES:
        raise ValueError(f"Invalid status {status!r}; allowed: {VALID_STATUSES}")
    quadrant = str(payload.get("quadrant") or "do_now").strip().lower()
    if quadrant and quadrant not in VALID_QUADRANTS:
        raise ValueError(f"Invalid quadrant {quadrant!r}; allowed: {VALID_QUADRANTS}")

    owner = str(payload.get("owner") or default_owner).strip()
    due = str(payload.get("due") or "").strip()
    notes = str(payload.get("notes") or "").strip()
    project = str(payload.get("project") or "").strip()
    cluster = str(payload.get("cluster") or "").strip()
    evidence = str(payload.get("evidence") or "").strip()
    force_wip = bool(payload.get("force_wip", False))

    assert_dlp_clean(title, owner, notes, project, cluster, evidence)

    with _TASKS_LOCK:
        tasks = _read_raw_tasks(tasks_path, default_owner=default_owner)
        active_now = sum(1 for t in tasks if t.get("status") == "in_progress")
        if status == "in_progress" and active_now >= wip_limit and not force_wip:
            raise PermissionError(
                f"Meridian WIP Focus Guard: {active_now}/{wip_limit} tasks are already in_progress. "
                "Finish or park an active item first, or re-submit with force_wip=true."
            )
        existing_ids = {t["id"] for t in tasks}
        raw_id = str(payload.get("id") or "").strip()
        if raw_id:
            if not re.match(r"^[A-Za-z0-9._-]{2,80}$", raw_id):
                raise ValueError(f"Invalid task id {raw_id!r}")
            if raw_id in existing_ids:
                raise ValueError(f"Task id {raw_id!r} already exists")
            task_id = raw_id
        else:
            task_id = _make_task_id(title, existing_ids, project or None)

        new_task: dict[str, Any] = {
            "id": task_id,
            "title": title,
            "owner": owner,
            "due": due,
            "status": status,
            "notes": notes,
            "updated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        if project:
            new_task["project"] = project
        if cluster:
            new_task["cluster"] = cluster
        if quadrant:
            new_task["quadrant"] = quadrant
        if evidence:
            new_task["evidence"] = evidence

        tasks.append(new_task)
        _atomic_write_json(tasks_path, tasks)
        metrics = _compute_metrics(tasks, wip_limit=wip_limit)

    return {"task": new_task, "metrics": metrics}


def update_task(
    tasks_path: Path,
    task_id: str,
    patch: dict[str, Any],
    *,
    wip_limit: int = DEFAULT_WIP_LIMIT,
    default_owner: str = "Operator",
) -> dict[str, Any]:
    """Update an existing task atomically with DLP validation and WIP Focus Guard."""
    if not isinstance(patch, dict):
        raise ValueError("Task patch must be a JSON object")
    clean_id = str(task_id).strip()
    if not clean_id:
        raise ValueError("Missing task id")

    force_wip = bool(patch.get("force_wip", False))
    for field in ("title", "owner", "notes", "project", "cluster", "evidence"):
        if field in patch and patch[field] is not None:
            assert_dlp_clean(str(patch[field]))

    with _TASKS_LOCK:
        tasks = _read_raw_tasks(tasks_path, default_owner=default_owner)
        idx = next((i for i, t in enumerate(tasks) if t.get("id") == clean_id), None)
        if idx is None:
            raise KeyError(f"Task not found: {clean_id!r}")

        current = dict(tasks[idx])
        if "status" in patch and patch["status"] is not None:
            new_status = str(patch["status"]).strip().lower()
            if new_status not in VALID_STATUSES:
                raise ValueError(f"Invalid status {new_status!r}; allowed: {VALID_STATUSES}")
            if new_status == "in_progress" and current.get("status") != "in_progress":
                active_now = sum(1 for t in tasks if t.get("status") == "in_progress")
                if active_now >= wip_limit and not force_wip:
                    raise PermissionError(
                        f"Meridian WIP Focus Guard: {active_now}/{wip_limit} tasks are already in_progress. "
                        "Finish or park an active item first, or confirm with force_wip=true."
                    )
            current["status"] = new_status

        if "quadrant" in patch:
            q = str(patch["quadrant"] or "").strip().lower()
            if q and q not in VALID_QUADRANTS:
                raise ValueError(f"Invalid quadrant {q!r}; allowed: {VALID_QUADRANTS}")
            if q:
                current["quadrant"] = q
            else:
                current.pop("quadrant", None)

        for field in ("title", "owner", "due", "notes"):
            if field in patch and patch[field] is not None:
                val = str(patch[field]).strip()
                if field == "title" and not val:
                    raise ValueError("Task 'title' cannot be empty")
                current[field] = val

        for opt in ("project", "cluster", "evidence"):
            if opt in patch:
                val = str(patch[opt] or "").strip()
                if val:
                    current[opt] = val
                else:
                    current.pop(opt, None)

        current["updated_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
        tasks[idx] = current
        _atomic_write_json(tasks_path, tasks)
        metrics = _compute_metrics(tasks, wip_limit=wip_limit)

    return {"task": current, "metrics": metrics}


def delete_task(
    tasks_path: Path,
    task_id: str,
    *,
    wip_limit: int = DEFAULT_WIP_LIMIT,
    default_owner: str = "Operator",
) -> dict[str, Any]:
    """Delete a task by ID atomically."""
    clean_id = str(task_id).strip()
    with _TASKS_LOCK:
        tasks = _read_raw_tasks(tasks_path, default_owner=default_owner)
        remaining = [t for t in tasks if t.get("id") != clean_id]
        if len(remaining) == len(tasks):
            raise KeyError(f"Task not found: {clean_id!r}")
        _atomic_write_json(tasks_path, remaining)
        metrics = _compute_metrics(remaining, wip_limit=wip_limit)
    return {"deleted_id": clean_id, "metrics": metrics}
