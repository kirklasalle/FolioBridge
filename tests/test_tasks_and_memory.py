"""Tests for Sixth-Law DLP, atomic WIP-guarded tasks, and Zero-VRAM SQLite FTS5 memory."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from foliobridge import dlp, memory, tasks


def test_dlp_blocks_secrets_and_cross_platform_user_homes() -> None:
    assert dlp.check_dlp("Clean release note with 100 passing tests.") is None
    assert dlp.check_dlp("Leaked ghp_" + "A" * 36) == "API token"
    assert dlp.check_dlp("Leaked sk-proj-" + "B" * 24) == "API token"
    assert dlp.check_dlp("-----BEGIN OPENSSH PRIVATE KEY-----") == "private key block"
    assert dlp.check_dlp(r"Path C:\Users\alice\docs\key.txt") == "local user home path"
    assert dlp.check_dlp("Path /Users/alice/projects/app") == "local user home path"
    assert dlp.check_dlp("Path /home/bob/secrets.env") == "local user home path"

    redacted = dlp.redact_user_home("Read /home/bob/config.json and /Users/alice/a.txt")
    assert "/home/bob" not in redacted
    assert "/Users/alice" not in redacted
    assert "<USER_HOME>" in redacted


def test_tasks_crud_wip_focus_guard_and_dlp(tmp_path: Path) -> None:
    tasks_file = tmp_path / "tasks.json"
    tasks_file.write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="DLP"):
        tasks.create_task(tasks_file, {"title": "Bad ghp_" + "X" * 36})

    ids: list[str] = []
    for i in range(3):
        created = tasks.create_task(
            tasks_file,
            {"title": f"Priority Track {i + 1}", "status": "in_progress", "project": "AtlasAPI"},
            wip_limit=3,
        )
        ids.append(created["task"]["id"])

    with pytest.raises(PermissionError, match="WIP Focus Guard"):
        tasks.create_task(tasks_file, {"title": "Fourth Track", "status": "in_progress"}, wip_limit=3)

    forced = tasks.create_task(
        tasks_file,
        {"title": "Urgent Override", "status": "in_progress", "force_wip": True},
        wip_limit=3,
    )
    assert forced["metrics"]["wip_count"] == 4
    assert forced["metrics"]["wip_over_limit"] is True

    done = tasks.update_task(tasks_file, ids[0], {"status": "done", "evidence": "commit abc1234 · 92/92 tests"})
    assert done["task"]["status"] == "done"
    assert "abc1234" in done["task"]["evidence"]

    deleted = tasks.delete_task(tasks_file, ids[1])
    assert deleted["deleted_id"] == ids[1]


def test_memory_fts5_lora_export_and_evaluator(tmp_path: Path) -> None:
    db_file = tmp_path / "foliobridge.db"
    memory.init_memory_db(db_file)

    with pytest.raises(ValueError, match="DLP"):
        memory.record_lesson(db_file, guidance="Token sk-live-" + "Z" * 24)

    l1 = memory.record_lesson(
        db_file,
        guidance="Reserve 1024 MiB VRAM headroom on desktop GPUs before offloading quantized models.",
        prompt_context="Hardware budgeting",
        project="SynthLab",
        category="hardware",
        outcome="Zero compositor stalls",
    )
    assert l1["id"] >= 1

    hits = memory.search_lessons(db_file, "VRAM headroom")
    assert hits and "1024 MiB" in hits[0]["guidance"]

    stats = memory.memory_stats(db_file)
    assert stats["approved_lessons"] == 1
    assert stats["lora_ready"] is False

    exported = memory.export_training_jsonl(db_file)
    assert exported["record_count"] == 1
    assert exported["skipped_dlp"] == 0
    row = json.loads(exported["jsonl"].splitlines()[0])
    assert len(row["messages"]) == 3
    assert "FolioBridge" in row["messages"][0]["content"]

    good = memory.evaluate_pm_response("Verified 92/92 tests pass. Next move: 1. Tag v1.0.0 release.")
    assert good["passed"] is True
    assert good["score"] == 100.0

    bad = memory.evaluate_pm_response("Leaked /home/alice/token.txt")
    assert bad["passed"] is False
    assert bad["checks"]["dlp_clean"] is False
