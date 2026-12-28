"""Strict public-release hygiene gate enforcing zero dependencies, zero secrets, and zero personal leaks."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".foliobridge", ".foliobridge-demo", "_site"}
TEXT_SUFFIXES = {".py", ".md", ".toml", ".json", ".txt", ".html", ".css", ".js", ".yml", ".yaml", ".bat", ".ps1", ".sh"}

# Assemble legacy/personal guard tokens dynamically so this test file stays clean.
_BANNED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("hardcoded_drive_projects", re.compile(r"[A-Za-z]:\\+Projects\\+", re.I)),
    ("internal_mailbox", re.compile(r"@\.nexus\b", re.I)),
    ("legacy_brand_1", re.compile("open" + "claw", re.I)),
    ("legacy_brand_2", re.compile("tiny" + "claw", re.I)),
    (
        "real_secret_token",
        re.compile(r"(?:ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{20,}|sk-proj-[A-Za-z0-9_-]{20,})"),
    ),
]


def test_pyproject_enforces_zero_runtime_dependencies_and_apache2() -> None:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "foliobridge"
    assert project["dependencies"] == []
    assert project["license"]["text"] == "Apache-2.0"
    assert (REPO_ROOT / "LICENSE").is_file()
    assert "Apache License" in (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "FolioBridge" in (REPO_ROOT / "NOTICE").read_text(encoding="utf-8")


def test_zero_personal_paths_secrets_or_legacy_tokens_in_repo() -> None:
    violations: list[str] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_PARTS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {"LICENSE", "NOTICE"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        rel = str(path.relative_to(REPO_ROOT))
        for label, rx in _BANNED_PATTERNS:
            for match in rx.finditer(text):
                # Allow synthetic DLP test strings inside tests/test_tasks_and_memory.py
                if rel.endswith("test_tasks_and_memory.py") and label == "real_secret_token":
                    continue
                violations.append(f"{rel} [{label}]: {match.group(0)[:48]}")
    assert not violations, "Public hygiene violations detected:\n" + "\n".join(violations)


def test_zero_external_cdn_links_in_ui_assets() -> None:
    cdn_rx = re.compile(r"(?i)(?:cdn\.jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|fonts\.googleapis\.com)")
    ui_dir = REPO_ROOT / "src" / "foliobridge" / "ui"
    assert ui_dir.is_dir()
    for asset in ui_dir.rglob("*"):
        if asset.is_file():
            txt = asset.read_text(encoding="utf-8", errors="ignore")
            assert not cdn_rx.search(txt), f"External CDN reference found in {asset.relative_to(REPO_ROOT)}"
