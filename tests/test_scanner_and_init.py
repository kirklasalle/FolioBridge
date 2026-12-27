"""Tests for workspace-agnostic repo scanning, Spec-Kit detection, demo init, and CLI."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from foliobridge.cli import main as cli_main
from foliobridge.scanner import init_demo_workspace, init_workspace


def test_demo_workspace_initializes_fast_and_complete(tmp_path: Path) -> None:
    demo_dir = tmp_path / ".foliobridge-demo"
    t0 = time.perf_counter()
    res = init_demo_workspace(demo_dir, force=True)
    elapsed = time.perf_counter() - t0

    assert res["ok"] is True
    assert res["demo_mode"] is True
    assert res["projects"] == 5
    assert res["tasks"] == 5
    assert res["wip"] == "2/3"
    assert res["lessons_seeded"] == 4
    assert elapsed < 2.5

    assert (demo_dir / "workspace.json").is_file()
    assert (demo_dir / "portfolio_snapshot.json").is_file()
    assert (demo_dir / "tasks.json").is_file()
    assert (demo_dir / "foliobridge.db").is_file()
    assert (demo_dir / "briefs" / "AtlasAPI.md").is_file()


def test_init_workspace_discovers_repos_tests_and_speckit(tmp_path: Path) -> None:
    root = tmp_path / "code_root"
    root.mkdir()

    # Synthetic Repo 1: Python + pytest + Spec-Kit .specify/ + Git
    repo1 = root / "AlphaService"
    (repo1 / "src").mkdir(parents=True)
    (repo1 / "tests").mkdir()
    (repo1 / ".specify").mkdir()
    (repo1 / ".github" / "workflows").mkdir(parents=True)
    (repo1 / "README.md").write_text(
        "# AlphaService\nFast local event broker for multi-repo builds.\n",
        encoding="utf-8",
    )
    (repo1 / "pyproject.toml").write_text('[project]\nname = "alpha"\n[tool.pytest.ini_options]\n', encoding="utf-8")
    (repo1 / "src" / "app.py").write_text("def run():\n    return 42\n", encoding="utf-8")
    (repo1 / "tests" / "test_app.py").write_text("def test_run():\n    assert True\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo1), "init", "-b", "main"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo1), "config", "user.email", "dev@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo1), "config", "user.name", "Dev"], check=True)
    subprocess.run(["git", "-C", str(repo1), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo1), "commit", "-m", "init"], check=True, capture_output=True)

    # Synthetic Repo 2: Rust + Cargo.toml (no git, no tests yet)
    repo2 = root / "BetaTool"
    (repo2 / "src").mkdir(parents=True)
    (repo2 / "Cargo.toml").write_text('[package]\nname = "beta"\n', encoding="utf-8")
    (repo2 / "src" / "main.rs").write_text('fn main() { println!("hi"); }\n', encoding="utf-8")

    # Ignored directory (should not be discovered)
    (root / "node_modules" / "ignored_pkg").mkdir(parents=True)
    (root / "node_modules" / "ignored_pkg" / "package.json").write_text("{}", encoding="utf-8")

    res = init_workspace(root, workspace_name="Synthetic Portfolio", operator_name="Builder", wip_limit=3)
    assert res["ok"] is True
    assert res["projects_discovered"] == 2
    assert res["speckit_projects"] == ["AlphaService"]

    snap = json.loads((root / ".foliobridge" / "portfolio_snapshot.json").read_text(encoding="utf-8"))
    alpha = snap["projects"]["AlphaService"]
    beta = snap["projects"]["BetaTool"]
    assert alpha["has_speckit"] is True
    assert alpha["has_ci"] is True
    assert alpha["git_tracked"] is True
    assert alpha["git_commits"] == 1
    assert alpha["tests"] == 1
    assert "pytest" in alpha["test_frameworks"]
    assert beta["primary_language"] == "Rust"
    assert beta["tests"] == 0

    # Non-destructive brief check: editing brief and re-running init preserves operator edits
    brief_path = root / ".foliobridge" / "briefs" / "AlphaService.md"
    brief_path.write_text("# Custom Operator Brief\nKeep this!\n", encoding="utf-8")
    init_workspace(root)
    assert "Keep this!" in brief_path.read_text(encoding="utf-8")


def test_cli_end_to_end_demo_status_tasks_memory(tmp_path: Path, capsys) -> None:
    demo_dir = tmp_path / "demo_ws"
    assert cli_main(["demo", "--dir", str(demo_dir)]) == 0
    out_demo = json.loads(capsys.readouterr().out)
    assert out_demo["projects"] == 5

    assert cli_main(["--workspace", str(demo_dir), "status"]) == 0
    out_status = json.loads(capsys.readouterr().out)
    assert out_status["portfolio_stats"]["active_projects"] == 5
    assert out_status["tasks"]["wip_count"] == 2
    assert out_status["memory"]["approved_lessons"] == 4

    assert cli_main(
        ["--workspace", str(demo_dir), "tasks", "--add", "Verify cross-platform CLI", "--project", "AtlasAPI"]
    ) == 0
    out_task = json.loads(capsys.readouterr().out)
    assert out_task["metrics"]["total"] == 6

    assert cli_main(["--workspace", str(demo_dir), "memory", "--search", "WIP"]) == 0
    out_mem = json.loads(capsys.readouterr().out)
    assert len(out_mem["matches"]) >= 1

    # Verify `python -m foliobridge --version` executes cleanly
    env_py = subprocess.run(
        [sys.executable, "-B", "-m", "foliobridge", "--version"],
        cwd=str(Path(__file__).resolve().parents[1]),
        env={"PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
        capture_output=True,
        text=True,
        check=True,
    )
    assert "foliobridge 0.1.0" in env_py.stdout
