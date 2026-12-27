"""Workspace-agnostic, cross-platform configuration resolver for FolioBridge."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_WEB_PORT = 8765
DEFAULT_LLAMA_PORT = 8090
DEFAULT_OLLAMA_PORT = 11434
DEFAULT_WIP_LIMIT = 3
COUNCIL_AGENTS: tuple[str, ...] = ("meridian", "ariadne", "mercury", "athena")

PACKAGE_ROOT = Path(__file__).resolve().parent
COUNCIL_DIR = PACKAGE_ROOT / "council"
UI_DIR = PACKAGE_ROOT / "ui"


def find_repo_root() -> Path:
    """Locate the FolioBridge repository root when running from a source checkout."""
    candidate = PACKAGE_ROOT.parent.parent
    if (candidate / "demos" / "sample_portfolio").is_dir():
        return candidate
    return PACKAGE_ROOT


def get_demo_fixture_dir() -> Path:
    """Return the bundled 5-project synthetic demo portfolio directory."""
    return find_repo_root() / "demos" / "sample_portfolio"


@dataclass
class WorkspaceConfig:
    """Resolved runtime paths and preferences for a FolioBridge workspace."""

    data_dir: Path
    projects_root: Path | None = None
    workspace_name: str = "My Portfolio"
    operator_name: str = "Operator"
    wip_limit: int = DEFAULT_WIP_LIMIT
    web_port: int = DEFAULT_WEB_PORT
    llama_port: int = DEFAULT_LLAMA_PORT
    ollama_port: int = DEFAULT_OLLAMA_PORT
    demo_mode: bool = False
    model_dirs: list[str] = field(default_factory=list)
    priority_weights: dict[str, float] = field(
        default_factory=lambda: {
            "impact": 0.30,
            "finish_proximity": 0.25,
            "force_multiplier": 0.20,
            "health": 0.15,
            "risk_penalty": 0.10,
        }
    )

    @property
    def config_file(self) -> Path:
        return self.data_dir / "workspace.json"

    @property
    def tasks_path(self) -> Path:
        return self.data_dir / "tasks.json"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "foliobridge.db"

    @property
    def snapshot_path(self) -> Path:
        return self.data_dir / "portfolio_snapshot.json"

    @property
    def briefs_dir(self) -> Path:
        return self.data_dir / "briefs"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def llama_api_key_file(self) -> Path:
        return self.data_dir / ".llama_api_key"

    @property
    def remote_llm_config_file(self) -> Path:
        return self.data_dir / "remote_llm.json"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.briefs_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_name": self.workspace_name,
            "operator_name": self.operator_name,
            "projects_root": str(self.projects_root) if self.projects_root else None,
            "wip_limit": self.wip_limit,
            "web_port": self.web_port,
            "llama_port": self.llama_port,
            "ollama_port": self.ollama_port,
            "demo_mode": self.demo_mode,
            "model_dirs": list(self.model_dirs),
            "priority_weights": dict(self.priority_weights),
        }

    def save(self) -> None:
        self.ensure_dirs()
        self.config_file.write_text(
            json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def resolve_workspace_dir(explicit: str | Path | None = None) -> Path:
    """Resolve the active FolioBridge private data directory without hardcoding OS paths."""
    if explicit is not None and str(explicit).strip():
        raw = Path(explicit).expanduser().resolve()
        # Allow passing either the project root (containing .foliobridge) or the data dir directly
        if raw.name.startswith(".foliobridge") or (raw / "workspace.json").is_file():
            return raw
        return raw / ".foliobridge"

    env_home = os.environ.get("FOLIOBRIDGE_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve()

    cwd = Path.cwd().resolve()
    for candidate in (cwd / ".foliobridge", cwd / ".foliobridge-demo"):
        if (candidate / "workspace.json").is_file():
            return candidate

    return (Path.home() / ".foliobridge").resolve()


def load_workspace_config(explicit: str | Path | None = None) -> WorkspaceConfig:
    """Load WorkspaceConfig from disk if present, otherwise return clean defaults."""
    data_dir = resolve_workspace_dir(explicit)
    cfg = WorkspaceConfig(data_dir=data_dir)
    if cfg.config_file.is_file():
        raw = json.loads(cfg.config_file.read_text(encoding="utf-8-sig"))
        if isinstance(raw, dict):
            if raw.get("workspace_name"):
                cfg.workspace_name = str(raw["workspace_name"])
            if raw.get("operator_name"):
                cfg.operator_name = str(raw["operator_name"])
            if raw.get("projects_root"):
                cfg.projects_root = Path(str(raw["projects_root"])).expanduser().resolve()
            if isinstance(raw.get("wip_limit"), int) and raw["wip_limit"] >= 1:
                cfg.wip_limit = raw["wip_limit"]
            if isinstance(raw.get("web_port"), int):
                cfg.web_port = raw["web_port"]
            if isinstance(raw.get("llama_port"), int):
                cfg.llama_port = raw["llama_port"]
            if isinstance(raw.get("ollama_port"), int):
                cfg.ollama_port = raw["ollama_port"]
            cfg.demo_mode = bool(raw.get("demo_mode", False))
            if isinstance(raw.get("model_dirs"), list):
                cfg.model_dirs = [str(m) for m in raw["model_dirs"] if str(m).strip()]
            if isinstance(raw.get("priority_weights"), dict):
                cfg.priority_weights.update(
                    {k: float(v) for k, v in raw["priority_weights"].items() if isinstance(v, (int, float))}
                )
    return cfg
