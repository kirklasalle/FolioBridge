"""Zero-VRAM SQLite WAL + FTS5 continual-learning Playbook Memory & evaluator for FolioBridge."""

from __future__ import annotations

import json
import re
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .dlp import assert_dlp_clean, check_dlp

_DB_LOCK = threading.Lock()
_FTS_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")

VALID_CATEGORIES: tuple[str, ...] = (
    "priority",
    "architecture",
    "security",
    "hardware",
    "prosperity",
    "delivery",
    "governance",
    "retrospective",
    "general",
)


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
    finally:
        conn.close()


def init_memory_db(db_path: Path) -> None:
    """Ensure SQLite Playbook Memory tables and FTS5 index exist."""
    with _DB_LOCK:
        with _connect(db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS lessons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_utc TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    project TEXT NOT NULL DEFAULT '',
                    category TEXT NOT NULL DEFAULT 'general',
                    prompt_context TEXT NOT NULL DEFAULT '',
                    guidance TEXT NOT NULL,
                    outcome TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '',
                    approved INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS briefings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_utc TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    model TEXT NOT NULL,
                    summary_text TEXT NOT NULL,
                    metrics_json TEXT NOT NULL DEFAULT '{}'
                )
                """
            )
            try:
                conn.execute(
                    """
                    CREATE VIRTUAL TABLE IF NOT EXISTS lessons_fts USING fts5(
                        project,
                        category,
                        prompt_context,
                        guidance,
                        outcome,
                        tags,
                        content='lessons',
                        content_rowid='id'
                    )
                    """
                )
                conn.executescript(
                    """
                    CREATE TRIGGER IF NOT EXISTS lessons_ai AFTER INSERT ON lessons BEGIN
                        INSERT INTO lessons_fts(
                            rowid, project, category, prompt_context, guidance, outcome, tags
                        ) VALUES (
                            new.id, new.project, new.category, new.prompt_context,
                            new.guidance, new.outcome, new.tags
                        );
                    END;
                    CREATE TRIGGER IF NOT EXISTS lessons_ad AFTER DELETE ON lessons BEGIN
                        INSERT INTO lessons_fts(
                            lessons_fts, rowid, project, category, prompt_context, guidance, outcome, tags
                        ) VALUES (
                            'delete', old.id, old.project, old.category, old.prompt_context,
                            old.guidance, old.outcome, old.tags
                        );
                    END;
                    CREATE TRIGGER IF NOT EXISTS lessons_au AFTER UPDATE ON lessons BEGIN
                        INSERT INTO lessons_fts(
                            lessons_fts, rowid, project, category, prompt_context, guidance, outcome, tags
                        ) VALUES (
                            'delete', old.id, old.project, old.category, old.prompt_context,
                            old.guidance, old.outcome, old.tags
                        );
                        INSERT INTO lessons_fts(
                            rowid, project, category, prompt_context, guidance, outcome, tags
                        ) VALUES (
                            new.id, new.project, new.category, new.prompt_context,
                            new.guidance, new.outcome, new.tags
                        );
                    END;
                    """
                )
            except sqlite3.OperationalError:
                pass
            conn.commit()


def record_lesson(
    db_path: Path,
    *,
    guidance: str,
    prompt_context: str = "",
    project: str = "",
    category: str = "general",
    outcome: str = "",
    tags: list[str] | str = "",
    agent: str = "meridian",
    approved: bool = True,
) -> dict[str, Any]:
    """Store an operator-approved PM decision/lesson after Sixth-Law DLP verification."""
    clean_guidance = str(guidance or "").strip()
    if not clean_guidance:
        raise ValueError("Lesson 'guidance' is required")
    clean_cat = str(category or "general").strip().lower()
    if clean_cat not in VALID_CATEGORIES:
        clean_cat = "general"
    clean_project = str(project or "").strip()
    clean_context = str(prompt_context or "").strip()
    clean_outcome = str(outcome or "").strip()
    clean_agent = str(agent or "meridian").strip().lower()
    if isinstance(tags, list):
        clean_tags = ", ".join(str(t).strip() for t in tags if str(t).strip())
    else:
        clean_tags = str(tags or "").strip()

    assert_dlp_clean(clean_guidance, clean_context, clean_project, clean_outcome, clean_tags)
    init_memory_db(db_path)
    now_utc = datetime.now(UTC).isoformat(timespec="seconds")

    with _DB_LOCK:
        with _connect(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO lessons (
                    created_utc, agent, project, category, prompt_context, guidance, outcome, tags, approved
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now_utc,
                    clean_agent,
                    clean_project,
                    clean_cat,
                    clean_context,
                    clean_guidance,
                    clean_outcome,
                    clean_tags,
                    1 if approved else 0,
                ),
            )
            row_id = int(cur.lastrowid or 0)
            conn.commit()
            row = conn.execute("SELECT * FROM lessons WHERE id = ?", (row_id,)).fetchone()
    return dict(row) if row else {"id": row_id, "created_utc": now_utc, "guidance": clean_guidance}


def search_lessons(
    db_path: Path,
    query: str = "",
    *,
    project: str | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Retrieve top relevant approved PM lessons using FTS5 BM25 (with LIKE fallback)."""
    init_memory_db(db_path)
    capped_limit = max(1, min(int(limit), 50))
    tokens = _FTS_TOKEN_RE.findall(str(query or ""))

    with _DB_LOCK:
        with _connect(db_path) as conn:
            if tokens:
                fts_query = " OR ".join(f'"{tok}"' for tok in tokens[:12])
                try:
                    if project:
                        rows = conn.execute(
                            """
                            SELECT l.*
                            FROM lessons_fts f
                            JOIN lessons l ON l.id = f.rowid
                            WHERE lessons_fts MATCH ? AND l.approved = 1
                              AND (lower(l.project) = lower(?) OR l.project = '')
                            ORDER BY bm25(lessons_fts), l.id DESC
                            LIMIT ?
                            """,
                            (fts_query, project.strip(), capped_limit),
                        ).fetchall()
                    else:
                        rows = conn.execute(
                            """
                            SELECT l.*
                            FROM lessons_fts f
                            JOIN lessons l ON l.id = f.rowid
                            WHERE lessons_fts MATCH ? AND l.approved = 1
                            ORDER BY bm25(lessons_fts), l.id DESC
                            LIMIT ?
                            """,
                            (fts_query, capped_limit),
                        ).fetchall()
                    if rows:
                        return [dict(r) for r in rows]
                except sqlite3.OperationalError:
                    pass

                like_pat = f"%{tokens[0]}%"
                rows = conn.execute(
                    """
                    SELECT * FROM lessons
                    WHERE approved = 1 AND (
                        guidance LIKE ? OR prompt_context LIKE ? OR project LIKE ? OR tags LIKE ?
                    )
                    ORDER BY id DESC LIMIT ?
                    """,
                    (like_pat, like_pat, like_pat, like_pat, capped_limit),
                ).fetchall()
                if rows:
                    return [dict(r) for r in rows]

            if project:
                rows = conn.execute(
                    """
                    SELECT * FROM lessons
                    WHERE approved = 1 AND (lower(project) = lower(?) OR project = '')
                    ORDER BY id DESC LIMIT ?
                    """,
                    (project.strip(), capped_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM lessons WHERE approved = 1 ORDER BY id DESC LIMIT ?",
                    (capped_limit,),
                ).fetchall()
            return [dict(r) for r in rows]


def record_briefing(
    db_path: Path,
    *,
    agent: str,
    model: str,
    summary_text: str,
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist a generated prosperity briefing for longitudinal review."""
    clean_text = str(summary_text or "").strip()
    assert_dlp_clean(clean_text)
    init_memory_db(db_path)
    now_utc = datetime.now(UTC).isoformat(timespec="seconds")
    metrics_str = json.dumps(metrics or {}, ensure_ascii=False)
    with _DB_LOCK:
        with _connect(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO briefings (created_utc, agent, model, summary_text, metrics_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (now_utc, agent.lower().strip(), model.strip(), clean_text, metrics_str),
            )
            bid = int(cur.lastrowid or 0)
            conn.commit()
    return {"id": bid, "created_utc": now_utc, "agent": agent, "model": model}


def memory_stats(db_path: Path) -> dict[str, Any]:
    """Return lesson counts, quarantine queue count, recent lessons, and LoRA readiness."""
    init_memory_db(db_path)
    with _DB_LOCK:
        with _connect(db_path) as conn:
            lesson_count = int(conn.execute("SELECT COUNT(*) FROM lessons WHERE approved = 1").fetchone()[0])
            pending_count = int(conn.execute("SELECT COUNT(*) FROM lessons WHERE approved = 0").fetchone()[0])
            briefing_count = int(conn.execute("SELECT COUNT(*) FROM briefings").fetchone()[0])
            recent = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM lessons WHERE approved = 1 ORDER BY id DESC LIMIT 12"
                ).fetchall()
            ]
    return {
        "approved_lessons": lesson_count,
        "pending_lessons": pending_count,
        "recorded_briefings": briefing_count,
        "lora_min_recommended": 50,
        "lora_ready": lesson_count >= 50,
        "recent_lessons": recent,
    }


def list_pending_lessons(db_path: Path, *, limit: int = 50) -> list[dict[str, Any]]:
    """Return quarantined lessons (approved=0) awaiting explicit operator review."""
    init_memory_db(db_path)
    capped = max(1, min(int(limit), 200))
    with _DB_LOCK:
        with _connect(db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM lessons WHERE approved = 0 ORDER BY id DESC LIMIT ?",
                (capped,),
            ).fetchall()
    return [dict(r) for r in rows]


def resolve_pending_lesson(db_path: Path, lesson_id: int, *, approve: bool) -> dict[str, Any]:
    """Operator-only promotion (approve=True) or deletion (approve=False) of a quarantined lesson."""
    init_memory_db(db_path)
    with _DB_LOCK:
        with _connect(db_path) as conn:
            row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
            if not row:
                raise KeyError(f"Lesson #{lesson_id} not found")
            if int(row["approved"]) != 0:
                raise ValueError(f"Lesson #{lesson_id} is already approved")
            if approve:
                assert_dlp_clean(row["guidance"], row["prompt_context"], row["project"], row["outcome"], row["tags"])
                conn.execute("UPDATE lessons SET approved = 1 WHERE id = ? AND approved = 0", (lesson_id,))
                conn.commit()
                updated = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
                return {"action": "approved", "lesson": dict(updated) if updated else dict(row)}
            conn.execute("DELETE FROM lessons WHERE id = ? AND approved = 0", (lesson_id,))
            conn.commit()
            return {"action": "rejected", "lesson_id": lesson_id}


def export_training_jsonl(db_path: Path) -> dict[str, Any]:
    """Export approved PM lessons as DLP-verified ChatML JSONL ready for off-host QLoRA."""
    init_memory_db(db_path)
    system_msg = (
        "You are Meridian, the Executive PM Conductor inside FolioBridge. "
        "Provide grounded, evidence-based project-management guidance in a clear Prosperity Voice "
        "(acknowledge wins, turn blockers into leverage, enforce WIP <= 3, close with 1-3 next moves)."
    )
    lines: list[str] = []
    skipped_dlp = 0
    with _DB_LOCK:
        with _connect(db_path) as conn:
            rows = conn.execute("SELECT * FROM lessons WHERE approved = 1 ORDER BY id ASC").fetchall()
    for r in rows:
        user_prompt = (
            f"Project: {r['project'] or 'Portfolio'} | Category: {r['category']}\n"
            f"Context: {r['prompt_context'] or 'Portfolio PM planning decision'}"
        )
        assistant_reply = r["guidance"]
        if r["outcome"]:
            assistant_reply += f"\n\nVerified Outcome: {r['outcome']}"
        if check_dlp(user_prompt) or check_dlp(assistant_reply):
            skipped_dlp += 1
            continue
        record = {
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": assistant_reply},
            ],
            "meta": {
                "lesson_id": r["id"],
                "project": r["project"],
                "category": r["category"],
                "created_utc": r["created_utc"],
            },
        }
        lines.append(json.dumps(record, ensure_ascii=False))
    return {
        "record_count": len(lines),
        "skipped_dlp": skipped_dlp,
        "jsonl": "\n".join(lines) + ("\n" if lines else ""),
    }


def evaluate_pm_response(
    response_text: str,
    *,
    expect_actionable: bool = True,
) -> dict[str, Any]:
    """Deterministic PM evaluator checking DLP safety, structure, and actionable clarity."""
    text = str(response_text or "").strip()
    dlp_hit = check_dlp(text)
    checks = {
        "non_empty": len(text) >= 20,
        "dlp_clean": dlp_hit is None,
        "has_structured_next_move": bool(
            re.search(r"(?i)(?:next move|next step|priority|action|recommend|1\.)", text)
        )
        if expect_actionable
        else True,
    }
    passed = sum(1 for ok in checks.values() if ok)
    score = round((passed / len(checks)) * 100.0, 1)
    return {
        "score": score,
        "passed": all(checks.values()),
        "dlp_violation": dlp_hit,
        "checks": checks,
    }
