"""Shared schema constants and safe OS/PowerShell subprocess helpers."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "2.0.0"


def as_list(value: Any) -> list[Any]:
    """Normalize PowerShell 5.1 ConvertTo-Json output (None | dict | list) to a list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def safe_int(value: Any) -> int | None:
    """Convert a value to int safely, treating None/empty/[N/A]/non-finite as None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) else None
    text = str(value).strip()
    if not text or text.upper() in {"N/A", "[N/A]", "[NOT SUPPORTED]", "UNKNOWN", "NULL"}:
        return None
    try:
        parsed = float(text)
    except ValueError:
        return None
    if not math.isfinite(parsed):
        return None
    return int(parsed)


def safe_float(value: Any) -> float | None:
    """Convert a value to float safely, treating None/empty/[N/A]/non-finite as None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        fval = float(value)
        return fval if math.isfinite(fval) else None
    text = str(value).strip()
    if not text or text.upper() in {"N/A", "[N/A]", "[NOT SUPPORTED]", "UNKNOWN", "NULL"}:
        return None
    try:
        fval = float(text)
    except ValueError:
        return None
    return fval if math.isfinite(fval) else None


def safe_str(value: Any) -> str | None:
    """Strip string values safely, returning None when empty or placeholder."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.upper() in {"N/A", "[N/A]", "[NOT SUPPORTED]", "NULL"}:
        return None
    return text


def _is_path_in_cwd(candidate: Path, cwd: Path) -> bool:
    """Return True if candidate resides in cwd (or inside cwd when cwd is not a filesystem root)."""
    cand_dir = candidate.parent.resolve()
    cwd_res = cwd.resolve()
    if os.path.normcase(str(cand_dir)) == os.path.normcase(str(cwd_res)):
        return True
    # Only reject nested subdirectories when cwd is not a filesystem root (e.g., C:\ or /).
    if cwd_res.parent != cwd_res:
        try:
            cand_dir.relative_to(cwd_res)
            return True
        except ValueError:
            pass
    return False


def is_module_in_cwd(origin: str | None) -> bool:
    """Return True if a Python module spec origin resolves inside the current working directory."""
    if not origin or origin in {"built-in", "frozen"}:
        return False
    try:
        return _is_path_in_cwd(Path(origin).resolve(), Path.cwd())
    except OSError:
        return True


def safe_which(cmd: str) -> str | None:
    """Resolve an executable from absolute PATH entries only, never searching CWD (SEC-01)."""
    if not cmd or any(sep in cmd for sep in ("/", "\\")):
        return None

    raw_path = os.environ.get("PATH") or ""
    if not raw_path:
        return None

    cwd = Path.cwd().resolve()
    cwd_norm = os.path.normcase(str(cwd))

    if sys.platform == "win32":
        pathext_raw = os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD"
        exts = [e.strip() for e in pathext_raw.split(os.pathsep) if e.strip()]
        lower_cmd = cmd.lower()
        candidates = [cmd] if any(lower_cmd.endswith(e.lower()) for e in exts) else [cmd + e for e in exts]
    else:
        candidates = [cmd]

    seen_dirs: set[str] = set()
    for entry in raw_path.split(os.pathsep):
        entry = entry.strip().strip('"')
        if not entry or entry == "." or not os.path.isabs(entry):
            continue
        try:
            dir_path = Path(entry).resolve()
        except OSError:
            continue
        dir_norm = os.path.normcase(str(dir_path))
        if dir_norm in seen_dirs or dir_norm == cwd_norm:
            continue
        seen_dirs.add(dir_norm)
        if cwd.parent != cwd:
            try:
                dir_path.relative_to(cwd)
                continue
            except ValueError:
                pass
        if not dir_path.is_dir():
            continue
        for name in candidates:
            cand = dir_path / name
            try:
                if cand.is_file() and (sys.platform == "win32" or os.access(cand, os.X_OK)):
                    resolved = cand.resolve()
                    if not _is_path_in_cwd(resolved, cwd):
                        return str(resolved)
            except OSError:
                continue
    return None


def resolve_powershell_exe() -> str | None:
    """Resolve Windows PowerShell via canonical SystemRoot path first, never bare CWD lookup."""
    if sys.platform == "win32":
        sys_root = os.environ.get("SystemRoot") or r"C:\Windows"
        canonical = Path(sys_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if canonical.is_file():
            return str(canonical)
        return safe_which("powershell.exe") or safe_which("pwsh.exe")
    return safe_which("pwsh")


def run_command_safe(argv: list[str], timeout: int = 10) -> tuple[int | None, str, str]:
    """Run an external command without a shell and with CWD exe lookup disabled on Windows."""
    if not argv:
        return None, "", "Empty command"
    env = os.environ.copy()
    if sys.platform == "win32":
        env["NoDefaultCurrentDirectoryInExePath"] = "1"
    try:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env=env,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "", str(exc)


def run_powershell_json(script: str, timeout: int = 15) -> tuple[dict[str, Any] | list[Any] | None, str | None]:
    """Execute a read-only PowerShell snippet emitting JSON and parse it safely."""
    ps_exe = resolve_powershell_exe()
    if not ps_exe:
        return None, "PowerShell executable not found in trusted system directories"
    wrapped = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "$ErrorActionPreference = 'SilentlyContinue'; "
        f"{script}"
    )
    rc, stdout, stderr = run_command_safe(
        [ps_exe, "-NoProfile", "-NonInteractive", "-Command", wrapped],
        timeout=timeout,
    )
    if rc is None:
        return None, stderr or "PowerShell invocation failed"
    raw = stdout.strip()
    if not raw:
        return None, stderr.strip() or f"PowerShell exited with code {rc} and empty output"
    try:
        return json.loads(raw), None
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON from PowerShell: {exc}"
