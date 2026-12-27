"""Workspace-agnostic multi-repo auto-discovery scanner and demo portfolio initializer."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import WorkspaceConfig, get_demo_fixture_dir
from .dlp import check_dlp
from .memory import init_memory_db, record_lesson
from .tasks import list_tasks
from .uks import sync_workspace_to_uks, uks_stats, upsert_edge

SKIP_DIR_NAMES: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        "dist",
        "build",
        "target",
        "out",
        "coverage",
        ".next",
        ".nuxt",
        "runtime",
        "logs",
        ".foliobridge",
        ".foliobridge-demo",
    }
)

CODE_EXTENSIONS: dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".rs": "Rust",
    ".go": "Go",
    ".cpp": "C++",
    ".cc": "C++",
    ".c": "C",
    ".h": "C/C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".java": "Java",
    ".ps1": "PowerShell",
    ".sh": "Shell",
    ".html": "HTML",
    ".css": "CSS",
    ".sql": "SQL",
}

_GITHUB_REMOTE_RE = re.compile(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?$", re.I)
_TEST_FILE_RE = re.compile(r"(?:^test_.*|_test\.[^.]+|\.test\.[^.]+|\.spec\.[^.]+)$", re.I)


def _run_git(repo_dir: Path, *args: str) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return None
    return None


def _parse_github_slug(remote_url: str | None) -> str | None:
    if not remote_url:
        return None
    m = _GITHUB_REMOTE_RE.search(remote_url.strip())
    return m.group(1) if m else None


def _read_readme_tagline(repo_dir: Path, fallback_name: str) -> str:
    for name in ("README.md", "readme.md", "README.txt"):
        p = repo_dir / name
        if p.is_file():
            try:
                lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for line in lines:
                s = line.strip()
                if not s or s.startswith(("#", "![", "[![", "<", ">", "---", "===")):
                    continue
                if check_dlp(s):
                    continue
                cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s).replace("**", "").strip()
                if len(cleaned) >= 12:
                    return cleaned[:160]
    return f"Software repository for {fallback_name}"


def _detect_test_frameworks(repo_dir: Path) -> list[str]:
    found: list[str] = []
    pyproject = repo_dir / "pyproject.toml"
    if pyproject.is_file():
        txt = pyproject.read_text(encoding="utf-8", errors="ignore")
        if "pytest" in txt.lower():
            found.append("pytest")
    if (repo_dir / "pytest.ini").is_file() or (repo_dir / "conftest.py").is_file():
        if "pytest" not in found:
            found.append("pytest")
    pkg_json = repo_dir / "package.json"
    if pkg_json.is_file():
        txt = pkg_json.read_text(encoding="utf-8", errors="ignore").lower()
        for fw in ("vitest", "jest", "mocha", "playwright"):
            if fw in txt:
                found.append(fw)
    if (repo_dir / "Cargo.toml").is_file():
        found.append("cargo-test")
    if (repo_dir / "go.mod").is_file():
        found.append("go-test")
    return found


def scan_repository(repo_dir: Path) -> dict[str, Any]:
    """Inspect a single repository directory and produce sanitized telemetry."""
    name = repo_dir.name
    code_files = 0
    test_files = 0
    loc = 0
    lang_counts: dict[str, int] = {}
    max_files = 2500

    stack = [repo_dir]
    visited = 0
    while stack and visited < max_files:
        cur = stack.pop()
        try:
            entries = list(cur.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name in SKIP_DIR_NAMES or entry.name.startswith("."):
                    continue
                stack.append(entry)
                continue
            ext = entry.suffix.lower()
            if ext not in CODE_EXTENSIONS:
                continue
            visited += 1
            code_files += 1
            lang = CODE_EXTENSIONS[ext]
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
            if _TEST_FILE_RE.search(entry.name) or "tests" in entry.parts or "__tests__" in entry.parts:
                test_files += 1
            try:
                if entry.stat().st_size <= 512_000:
                    lines = entry.read_text(encoding="utf-8", errors="ignore").splitlines()
                    loc += sum(1 for ln in lines if ln.strip())
            except OSError:
                pass

    is_git = (repo_dir / ".git").exists()
    branch = _run_git(repo_dir, "rev-parse", "--abbrev-ref", "HEAD") if is_git else None
    commits_raw = _run_git(repo_dir, "rev-list", "--count", "HEAD") if is_git else None
    git_commits = int(commits_raw) if (commits_raw and commits_raw.isdigit()) else 0
    last_commit = _run_git(repo_dir, "log", "-1", "--format=%cs %h %s") if is_git else None
    if last_commit and check_dlp(last_commit):
        last_commit = "Recent commit (redacted by DLP)"
    remote_url = _run_git(repo_dir, "remote", "get-url", "origin") if is_git else None
    github_repo = _parse_github_slug(remote_url)

    has_readme = any((repo_dir / r).is_file() for r in ("README.md", "readme.md"))
    has_ci = (repo_dir / ".github" / "workflows").is_dir()
    has_speckit = (repo_dir / ".specify").is_dir()
    test_frameworks = _detect_test_frameworks(repo_dir)
    primary_lang = max(lang_counts, key=lambda k: lang_counts[k]) if lang_counts else "Mixed"

    # Transparent, explainable baseline health score (0-100)
    health = 55
    if has_readme:
        health += 12
    if is_git and git_commits > 0:
        health += 10
    if test_files > 0:
        health += min(15, 5 + test_files * 2)
    if has_ci:
        health += 5
    if has_speckit:
        health += 3
    health = min(100, health)

    next_steps: list[str] = []
    if test_files == 0:
        next_steps.append(f"Add automated tests ({', '.join(test_frameworks) or 'unit tests'}) to lock in stability.")
    if not has_readme:
        next_steps.append(f"Add a concise README.md explaining what {name} does and how to run it.")
    if not has_ci:
        next_steps.append("Configure automated CI checks (lint + tests) on pull requests.")
    if not is_git:
        next_steps.append("Initialize Git version control and create an initial baseline commit.")
    if not next_steps:
        next_steps.append(f"Review open tasks for {name}, run tests, and prepare the next milestone release.")

    tagline = _read_readme_tagline(repo_dir, name)
    status = "Active Git Repo" if is_git else "Local Project Folder"
    if test_files >= 5 and has_readme and has_ci:
        status = "Release-Ready Candidate"

    return {
        "name": name,
        "tagline": tagline,
        "cluster": primary_lang,
        "status": status,
        "primary_language": primary_lang,
        "loc": loc,
        "code_files": code_files,
        "tests": test_files,
        "test_frameworks": test_frameworks,
        "security_alerts": 0,
        "git_tracked": is_git,
        "git_branch": branch,
        "git_commits": git_commits,
        "last_commit": last_commit or "",
        "github_repo": github_repo,
        "has_readme": has_readme,
        "has_ci": has_ci,
        "has_speckit": has_speckit,
        "scores": {
            "pm_health": health,
            "market_readiness": min(100, health - 4 + (8 if has_readme and test_files > 0 else 0)),
        },
        "summary": f"{name} ({primary_lang}) — {code_files} code files, {loc:,} LOC, {test_files} test files.",
        "pm_recommendations": next_steps,
    }


def discover_project_dirs(projects_root: Path, *, max_depth: int = 1) -> list[Path]:
    """Find candidate project directories inside projects_root without scanning build/hidden folders."""
    root = projects_root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Projects directory not found: {root}")

    discovered: list[Path] = []

    def _walk(cur: Path, depth: int) -> None:
        try:
            children = sorted(cur.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            return
        for child in children:
            if not child.is_dir() or child.is_symlink():
                continue
            if child.name in SKIP_DIR_NAMES or child.name.startswith("."):
                continue
            is_repo = (child / ".git").exists() or any(
                (child / marker).is_file()
                for marker in ("pyproject.toml", "package.json", "Cargo.toml", "go.mod", "README.md")
            )
            if is_repo:
                discovered.append(child)
            elif depth < max_depth:
                _walk(child, depth + 1)

    _walk(root, 1)
    return discovered


def _write_starter_brief(briefs_dir: Path, project_key: str, meta: dict[str, Any]) -> None:
    brief_path = briefs_dir / f"{project_key}.md"
    if brief_path.exists():
        return
    steps_md = "\n".join(f"- {s}" for s in meta.get("pm_recommendations", []))
    content = (
        f"# Executive Project Brief: {meta['name']}\n\n"
        f"- **Primary Language:** {meta.get('primary_language', 'Mixed')}\n"
        f"- **Status:** {meta.get('status', 'Active')}\n"
        f"- **Code Files / LOC:** {meta.get('code_files', 0)} files · {meta.get('loc', 0):,} LOC\n"
        f"- **Test Files:** {meta.get('tests', 0)}\n"
        f"- **Spec-Kit Detected (`.specify/`):** {'Yes' if meta.get('has_speckit') else 'No'}\n\n"
        f"## Summary\n{meta.get('tagline', '')}\n\n"
        f"## Suggested Next Steps\n{steps_md}\n"
    )
    brief_path.write_text(content, encoding="utf-8")


def init_workspace(
    projects_root: Path,
    *,
    data_dir: Path | None = None,
    workspace_name: str | None = None,
    operator_name: str = "Operator",
    wip_limit: int = 3,
) -> dict[str, Any]:
    """Scan projects_root and initialize a fresh, private FolioBridge workspace."""
    root = projects_root.expanduser().resolve()
    target_data_dir = (data_dir or (root / ".foliobridge")).expanduser().resolve()
    cfg = WorkspaceConfig(
        data_dir=target_data_dir,
        projects_root=root,
        workspace_name=workspace_name or root.name,
        operator_name=operator_name,
        wip_limit=wip_limit,
        demo_mode=False,
    )
    cfg.ensure_dirs()

    repo_dirs = discover_project_dirs(root)
    projects_map: dict[str, dict[str, Any]] = {}
    for repo in repo_dirs:
        key = repo.name
        meta = scan_repository(repo)
        projects_map[key] = meta
        _write_starter_brief(cfg.briefs_dir, key, meta)

    total_loc = sum(int(p.get("loc", 0)) for p in projects_map.values())
    total_tests = sum(int(p.get("tests", 0)) for p in projects_map.values())
    health_vals = [float(p["scores"]["pm_health"]) for p in projects_map.values() if p.get("scores")]
    avg_health = round(sum(health_vals) / len(health_vals), 1) if health_vals else 0.0

    snapshot = {
        "metadata": {
            "workspace_name": cfg.workspace_name,
            "generated_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "schema_version": "1.0",
            "portfolio_stats": {
                "active_projects": len(projects_map),
                "total_projects": len(projects_map),
                "total_loc": total_loc,
                "total_tests": total_tests,
                "average_health": avg_health,
            },
        },
        "projects": projects_map,
    }
    cfg.snapshot_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not cfg.tasks_path.exists():
        cfg.tasks_path.write_text("[]\n", encoding="utf-8")
    init_memory_db(cfg.db_path)
    t_now = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit)["tasks"]
    uks_summary = sync_workspace_to_uks(cfg.db_path, snapshot=snapshot, tasks=t_now)
    cfg.save()

    return {
        "ok": True,
        "workspace_dir": str(cfg.data_dir),
        "projects_discovered": len(projects_map),
        "total_loc": total_loc,
        "total_tests": total_tests,
        "average_health": avg_health,
        "speckit_projects": [k for k, v in projects_map.items() if v.get("has_speckit")],
        "uks": {"nodes": uks_summary["nodes"], "edges": uks_summary["edges"]},
    }


def init_demo_workspace(dest_dir: Path | None = None, *, force: bool = False) -> dict[str, Any]:
    """Initialize the bundled 5-project synthetic demo portfolio in < 1 second."""
    fixture_dir = get_demo_fixture_dir()
    if not fixture_dir.is_dir():
        raise FileNotFoundError(f"Demo fixture directory not found: {fixture_dir}")

    target_dir = (dest_dir or (Path.cwd() / ".foliobridge-demo")).expanduser().resolve()
    if force and target_dir.exists():
        shutil.rmtree(target_dir)

    cfg = WorkspaceConfig(
        data_dir=target_dir,
        projects_root=None,
        workspace_name="FolioBridge Demo Portfolio",
        operator_name="Builder",
        wip_limit=3,
        demo_mode=True,
    )
    cfg.ensure_dirs()

    shutil.copy2(fixture_dir / "portfolio_snapshot.json", cfg.snapshot_path)
    shutil.copy2(fixture_dir / "tasks.json", cfg.tasks_path)
    briefs_src = fixture_dir / "briefs"
    if briefs_src.is_dir():
        for brief in briefs_src.glob("*.md"):
            shutil.copy2(brief, cfg.briefs_dir / brief.name)

    init_memory_db(cfg.db_path)
    seed_file = fixture_dir / "seed_lessons.json"
    seeded = 0
    if seed_file.is_file():
        lessons = json.loads(seed_file.read_text(encoding="utf-8"))
        from .memory import memory_stats

        existing = {r["guidance"] for r in memory_stats(cfg.db_path).get("recent_lessons", [])}
        for item in lessons:
            if item["guidance"] not in existing:
                record_lesson(
                    cfg.db_path,
                    guidance=item["guidance"],
                    prompt_context=item.get("prompt_context", ""),
                    project=item.get("project", ""),
                    category=item.get("category", "prosperity"),
                    outcome=item.get("outcome", ""),
                )
                seeded += 1

    cfg.save()
    snap = json.loads(cfg.snapshot_path.read_text(encoding="utf-8"))
    t_summary = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit)
    sync_workspace_to_uks(cfg.db_path, snapshot=snap, tasks=t_summary["tasks"])
    # Seed realistic cross-project dependency links so Force Multiplier scoring works out of the box
    for src, tgt, ev in (
        ("project:OrbitSDK", "project:AtlasAPI", "OrbitSDK consumes AtlasAPI local REST contracts"),
        ("project:BeaconDocs", "project:AtlasAPI", "BeaconDocs reads AtlasAPI snapshot metadata"),
        ("project:PulseCLI", "project:OrbitSDK", "PulseCLI reports telemetry via OrbitSDK plugin hooks"),
    ):
        upsert_edge(
            cfg.db_path,
            source_id=src,
            target_id=tgt,
            relation="depends_on",
            evidence=ev,
            source="verifier:demo",
        )
    final_uks = uks_stats(cfg.db_path)
    return {
        "ok": True,
        "demo_mode": True,
        "workspace_dir": str(cfg.data_dir),
        "projects": len(snap.get("projects", {})),
        "tasks": t_summary["metrics"]["total"],
        "wip": f"{t_summary['metrics']['wip_count']}/{t_summary['metrics']['wip_limit']}",
        "lessons_seeded": seeded,
        "uks": {"nodes": final_uks["nodes"], "edges": final_uks["edges"]},
    }
