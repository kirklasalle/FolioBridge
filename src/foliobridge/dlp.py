"""Sixth-Law outbound DLP sanitization and cross-platform local path redaction."""

from __future__ import annotations

import re
from pathlib import Path

DLP_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"(?i)-----?BEGIN\s+(?:[A-Z0-9 ]+\s+)?PRIVATE\s+KEY(?:\s+BLOCK)?-----?"),
        "private key block",
    ),
    (
        re.compile(
            r"(?:"
            r"AIza[0-9A-Za-z\-_]{35}"
            r"|sk-(?:proj-|admin-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}"
            r"|gh[pousr]_[0-9A-Za-z]{36}"
            r"|github_pat_[0-9A-Za-z_]{20,}"
            r"|AKIA[0-9A-Z]{16}"
            r"|xox[abpr]-[0-9A-Za-z-]{10,}"
            r"|\b\d{8,10}:[A-Za-z0-9_-]{35}\b"
            r")"
        ),
        "API token",
    ),
    (
        re.compile(r"eyJ[A-Za-z0-9\-_=]{10,}\.eyJ[A-Za-z0-9\-_=]{10,}\.[A-Za-z0-9\-_=]*"),
        "JWT",
    ),
    (
        re.compile(r"(?i)(?:[A-Z]:\\{1,2}Users\\{1,2}|[A-Z]:/Users/|/home/|/Users/)"),
        "local user home path",
    ),
]

_WIN_USER_HOME_RE = re.compile(r"(?i)[A-Z]:(\\{1,2}|/)Users\1[^\\/\s\"'`]+")
_POSIX_USER_HOME_RE = re.compile(r"/(?:home|Users)/[^/\s\"'`]+")


def check_dlp(text: str) -> str | None:
    """Return a violation label if text contains secrets or raw OS user home paths."""
    for pat, label in DLP_PATTERNS:
        if pat.search(text):
            return label
    return None


def assert_dlp_clean(*values: str | None) -> None:
    """Raise ValueError if any supplied string triggers a Sixth-Law DLP violation."""
    for val in values:
        if not val:
            continue
        hit = check_dlp(str(val))
        if hit:
            raise ValueError(f"Blocked by Sixth-Law DLP guard: detected {hit}")


def redact_user_home(path_str: str) -> str:
    """Replace OS user home directories in paths or log strings with a neutral placeholder."""
    home = str(Path.home())
    out = path_str.replace(home, "<USER_HOME>").replace(home.replace("\\", "/"), "<USER_HOME>")
    out = _WIN_USER_HOME_RE.sub("<USER_HOME>", out)
    out = _POSIX_USER_HOME_RE.sub("<USER_HOME>", out)
    return out
