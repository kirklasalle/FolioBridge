"""Installed compute, AI, HPC, virtualization & quantum runtime detection (zero heavy imports)."""

from __future__ import annotations

import concurrent.futures
import importlib.metadata
import os
import platform
import re
import sys
from pathlib import Path
from typing import Any

from .models import run_command_safe, safe_which

_CLI_PROBES: tuple[tuple[str, list[str]], ...] = (
    ("nvcc", ["nvcc", "--version"]),
    ("gcc", ["gcc", "--version"]),
    ("clang", ["clang", "--version"]),
    ("rustc", ["rustc", "--version"]),
    ("node", ["node", "--version"]),
    ("docker", ["docker", "--version"]),
    ("ollama", ["ollama", "--version"]),
    ("llama-server", ["llama-server", "--version"]),
    ("llama-cli", ["llama-cli", "--version"]),
    ("clinfo", ["clinfo", "--version"]),
)

# Logical key -> candidate PyPI distribution names (queried strictly via importlib.metadata, CORR-03).
_PACKAGE_MAP: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("psutil", ("psutil",)),
    ("numpy", ("numpy",)),
    ("scipy", ("scipy",)),
    ("torch", ("torch",)),
    ("tensorflow", ("tensorflow", "tensorflow-cpu")),
    ("jax", ("jax",)),
    ("onnxruntime", ("onnxruntime", "onnxruntime-gpu")),
    ("onnxruntime_directml", ("onnxruntime-directml",)),
    ("cupy", ("cupy", "cupy-cuda12x", "cupy-cuda11x")),
    ("numba", ("numba",)),
    ("triton", ("triton",)),
    ("qiskit", ("qiskit",)),
    ("qiskit_aer", ("qiskit-aer",)),
    ("qiskit_ibm_runtime", ("qiskit-ibm-runtime",)),
    ("pennylane", ("pennylane", "PennyLane")),
    ("cirq", ("cirq", "cirq-core")),
    ("cudaq", ("cudaq", "cuda-quantum")),
    ("cuquantum", ("cuquantum-python", "cuquantum-cu12", "cuquantum")),
    ("hid", ("hidapi", "hid")),
    ("usb", ("pyusb",)),
    ("wmi", ("WMI",)),
    ("comtypes", ("comtypes",)),
    ("cpuinfo", ("py-cpuinfo",)),
    ("pynvml", ("nvidia-ml-py", "pynvml")),
)

# Presence-only boolean checks (NEVER read or emit secret values).
_ENV_SIGNAL_KEYS: tuple[str, ...] = (
    "CUDA_PATH",
    "CUDA_HOME",
    "ROCM_PATH",
    "QISKIT_IBM_TOKEN",
    "IBM_QUANTUM_TOKEN",
    "HF_HOME",
    "VIRTUAL_ENV",
    "CONDA_PREFIX",
)


def _probe_cli_version(name: str, argv: list[str], timeout: int = 5) -> dict[str, Any]:
    binary = safe_which(argv[0])
    if not binary:
        return {"installed": False, "version": None}
    rc, stdout, stderr = run_command_safe([binary, *argv[1:]], timeout=timeout)
    combined = ((stdout or "") + "\n" + (stderr or "")).strip()
    version: str | None = None
    if rc == 0 and combined:
        if name == "nvcc":
            m = re.search(r"release\s+([0-9]+\.[0-9]+)", combined, re.IGNORECASE)
            version = m.group(1) if m else combined.splitlines()[0].strip()[:80]
        else:
            version = combined.splitlines()[0].strip()[:80]
    return {"installed": True, "version": version}


def _probe_local_llama_runtimes() -> list[dict[str, Any]]:
    runtimes: list[dict[str, Any]] = []
    # Check ProjectsManager\runtime\llama-* sibling layout (or override via PM_RUNTIME_DIR) without assuming cwd.
    env_dir = os.environ.get("PM_RUNTIME_DIR")
    pm_runtime = Path(env_dir) if env_dir else (Path(__file__).resolve().parents[2] / "runtime")
    if not pm_runtime.is_dir():
        return runtimes
    for entry in sorted(pm_runtime.iterdir()):
        if not entry.is_dir() or not entry.name.lower().startswith("llama"):
            continue
        server_exe = entry / ("llama-server.exe" if sys.platform == "win32" else "llama-server")
        fit_exe = entry / ("llama-fit-params.exe" if sys.platform == "win32" else "llama-fit-params")
        runtimes.append(
            {
                "name": entry.name,
                "has_server": server_exe.is_file(),
                "has_fit_params": fit_exe.is_file(),
            }
        )
    return runtimes


def _probe_python_packages() -> dict[str, str]:
    """Inspect installed AI/Quantum/HW distributions strictly via importlib.metadata (no module loading)."""
    found: dict[str, str] = {}
    for logical_name, dist_candidates in _PACKAGE_MAP:
        for dist_name in dist_candidates:
            try:
                found[logical_name] = importlib.metadata.version(dist_name)
                break
            except importlib.metadata.PackageNotFoundError:
                continue
    return found


def probe_runtimes() -> dict[str, Any]:
    """Detect OS, Python runtime, compilers, containers/WSL, llama.cpp, and AI/Quantum packages."""
    cli_tools: dict[str, dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_probe_cli_version, name, argv): name for name, argv in _CLI_PROBES}
        for fut in concurrent.futures.as_completed(futures):
            name = futures[fut]
            try:
                cli_tools[name] = fut.result()
            except Exception:  # noqa: BLE001
                cli_tools[name] = {"installed": False, "version": None}

    # Preserve deterministic key order
    ordered_tools = {name: cli_tools.get(name, {"installed": False, "version": None}) for name, _ in _CLI_PROBES}
    ordered_tools["vulkaninfo"] = {"installed": bool(safe_which("vulkaninfo")), "version": None}
    ordered_tools["wsl"] = {"installed": bool(safe_which("wsl")), "version": None}

    env_presence = {key: bool(os.environ.get(key)) for key in _ENV_SIGNAL_KEYS}

    return {
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "platform": platform.platform(),
        },
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
            "in_venv": sys.prefix != sys.base_prefix,
            "packages_scope": "invoking_interpreter_only",
        },
        "cli_tools": ordered_tools,
        "local_llama_runtimes": _probe_local_llama_runtimes(),
        "python_packages": _probe_python_packages(),
        "env_signals_present": env_presence,
    }
