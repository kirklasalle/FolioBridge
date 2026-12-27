"""Tier-1 Local llama.cpp HTTP/SSE adapter with dynamic keyfile auth bridge."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ..dlp import redact_user_home


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        raise urllib.error.HTTPError(
            req.full_url, code, f"Refusing HTTP {code} redirect on loopback llama-server", headers, fp
        )


# Lazy loopback opener: avoids touching ssl.SSLContext at module import time.
_LOOPBACK_OPENER: urllib.request.OpenerDirector | None = None


def _get_loopback_opener() -> urllib.request.OpenerDirector:
    global _LOOPBACK_OPENER
    if _LOOPBACK_OPENER is None:
        _LOOPBACK_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    return _LOOPBACK_OPENER


def resolve_llamacpp_api_key(
    api_key: str | None = None,
    *,
    key_file: Path | None = None,
) -> str | None:
    """Resolve loopback llama-server API key from explicit arg, env var, or gitignored keyfile."""
    if api_key is not None:
        return api_key or None
    for env_name in ("FOLIOBRIDGE_LLAMA_API_KEY", "PM_LLAMA_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    if key_file and key_file.is_file():
        try:
            file_key = key_file.read_text(encoding="utf-8-sig").strip()
            if file_key:
                return file_key
        except OSError:
            return None
    return None


def check_llamacpp_health(
    *,
    port: int = 8090,
    api_key: str | None = None,
    key_file: Path | None = None,
    timeout: float = 2.0,
) -> dict[str, Any]:
    """Probe loopback llama-server /v1/models cleanly without leaking keys."""
    resolved = resolve_llamacpp_api_key(api_key, key_file=key_file)
    headers: dict[str, str] = {}
    if resolved:
        headers["Authorization"] = f"Bearer {resolved}"
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/models", headers=headers, method="GET")
    try:
        with _get_loopback_opener().open(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        models = [str(item["id"]) for item in body.get("data", []) if isinstance(item, dict) and item.get("id")]
        return {"running": True, "auth_error": False, "port": port, "loaded_models": models, "error": None}
    except urllib.error.HTTPError as exc:
        return {
            "running": exc.code in (401, 403),
            "auth_error": exc.code in (401, 403),
            "port": port,
            "loaded_models": [],
            "error": f"HTTP {exc.code}",
        }
    except Exception as exc:
        err_msg = redact_user_home(f"{type(exc).__name__}: {exc}")
        if resolved:
            err_msg = err_msg.replace(resolved, "<REDACTED_KEY>")
        return {
            "running": False,
            "auth_error": False,
            "port": port,
            "loaded_models": [],
            "error": err_msg,
        }


def stream_llamacpp_chat(
    messages: list[dict[str, str]],
    *,
    port: int = 8090,
    api_key: str | None = None,
    key_file: Path | None = None,
    max_tokens: int = 384,
    temperature: float = 0.25,
    timeout: float = 45.0,
) -> Iterator[str]:
    """Yield token deltas from a live loopback llama-server OpenAI SSE stream."""
    resolved = resolve_llamacpp_api_key(api_key, key_file=key_file)
    payload = json.dumps(
        {"messages": messages, "max_tokens": max_tokens, "temperature": temperature, "stream": True}
    ).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if resolved:
        headers["Authorization"] = f"Bearer {resolved}"
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=payload,
        headers=headers,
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


def chat_llamacpp(
    messages: list[dict[str, str]],
    *,
    port: int = 8090,
    api_key: str | None = None,
    key_file: Path | None = None,
    max_tokens: int = 384,
    temperature: float = 0.25,
    timeout: float = 45.0,
) -> str:
    """Collect a complete response from a live loopback llama-server."""
    return "".join(
        stream_llamacpp_chat(
            messages,
            port=port,
            api_key=api_key,
            key_file=key_file,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )
    ).strip()
