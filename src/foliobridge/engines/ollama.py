"""Tier-2 Local Ollama HTTP/SSE adapter with dual-VRAM collision guard."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Iterator
from typing import Any

from ..dlp import redact_user_home


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        raise urllib.error.HTTPError(
            req.full_url, code, f"Refusing HTTP {code} redirect on loopback Ollama", headers, fp
        )


# Lazy loopback opener: avoids touching ssl.SSLContext at module import time.
_LOOPBACK_OPENER: urllib.request.OpenerDirector | None = None


def _get_loopback_opener() -> urllib.request.OpenerDirector:
    global _LOOPBACK_OPENER
    if _LOOPBACK_OPENER is None:
        _LOOPBACK_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    return _LOOPBACK_OPENER


def check_ollama_health(*, port: int = 11434, timeout: float = 2.0) -> dict[str, Any]:
    """Probe local Ollama daemon (/api/tags and /api/ps) over loopback."""
    base = f"http://127.0.0.1:{port}"
    try:
        with _get_loopback_opener().open(f"{base}/api/tags", timeout=timeout) as resp:
            tags_body = json.loads(resp.read().decode("utf-8"))
        installed = [str(m["name"]) for m in tags_body.get("models", []) if isinstance(m, dict) and m.get("name")]
    except Exception as exc:
        return {
            "running": False,
            "port": port,
            "installed_models": [],
            "active_vram_models": [],
            "error": redact_user_home(f"{type(exc).__name__}: {exc}"),
        }

    active: list[str] = []
    try:
        with _get_loopback_opener().open(f"{base}/api/ps", timeout=timeout) as resp:
            ps_body = json.loads(resp.read().decode("utf-8"))
        active = [str(m["name"]) for m in ps_body.get("models", []) if isinstance(m, dict) and m.get("name")]
    except Exception:
        active = []

    return {
        "running": True,
        "port": port,
        "installed_models": installed,
        "active_vram_models": active,
        "error": None,
    }


def check_dual_vram_conflict(
    llama_health: dict[str, Any],
    ollama_health: dict[str, Any],
    *,
    vram_total_mib: int | None = None,
) -> dict[str, Any]:
    """Warn if both llama.cpp and Ollama hold active GPU models simultaneously on <= 6 GB GPUs."""
    both_active = bool(llama_health.get("running") and not llama_health.get("auth_error")) and bool(
        ollama_health.get("active_vram_models")
    )
    constrained = vram_total_mib is not None and vram_total_mib <= 6144
    conflict = both_active and constrained
    warning = (
        f"Dual-VRAM collision risk: both llama.cpp and Ollama hold active GPU models on a {vram_total_mib} MiB GPU. "
        "Unload one engine to keep VRAM stable."
        if conflict
        else None
    )
    return {"conflict": conflict, "both_active": both_active, "warning": warning}


def stream_ollama_chat(
    messages: list[dict[str, str]],
    *,
    model: str,
    port: int = 11434,
    max_tokens: int = 384,
    temperature: float = 0.25,
    timeout: float = 45.0,
) -> Iterator[str]:
    """Stream token deltas from Ollama's local OpenAI-compatible SSE endpoint."""
    payload = json.dumps(
        {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
        method="POST",
    )
    with _get_loopback_opener().open(req, timeout=timeout) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = (choices[0].get("delta") or {}).get("content")
            if delta:
                yield str(delta)


def chat_ollama(
    messages: list[dict[str, str]],
    *,
    model: str,
    port: int = 11434,
    max_tokens: int = 384,
    temperature: float = 0.25,
    timeout: float = 45.0,
) -> str:
    return "".join(
        stream_ollama_chat(
            messages,
            model=model,
            port=port,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )
    ).strip()
