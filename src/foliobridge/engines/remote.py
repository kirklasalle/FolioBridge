"""Tier-3 BYOK Cloud / Remote OpenAI-compatible adapter with mandatory outbound Sixth-Law DLP."""

from __future__ import annotations

import ipaddress
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from ..dlp import assert_dlp_clean, redact_user_home


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Block automatic HTTP 3xx redirects to prevent HTTPS downgrade or SSRF pivot."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            f"Refusing automatic HTTP {code} redirect on remote LLM endpoint",
            headers,
            fp,
        )


def _normalize_ip(hostname: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    low = hostname.strip().lower().strip("[]")
    try:
        ip = ipaddress.ip_address(low)
    except ValueError:
        return None
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _is_forbidden_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Reject link-local (IMDS 169.254.169.254 / fe80::), unspecified, and multicast targets."""
    return bool(ip.is_link_local or ip.is_unspecified or ip.is_multicast or ip.is_reserved)


def _is_loopback_or_lan_host(hostname: str) -> bool:
    low = hostname.strip().lower().strip("[]")
    if low in {"localhost", "127.0.0.1", "::1"}:
        return True
    ip = _normalize_ip(low)
    if ip is None or _is_forbidden_ip(ip):
        return False
    return bool(ip.is_loopback or ip.is_private)


def validate_remote_base_url(base_url: str) -> str:
    """Enforce HTTPS for public remote hosts; allow HTTP only on loopback or RFC-1918 LAN IPs."""
    clean = str(base_url or "").strip().rstrip("/")
    parsed = urllib.parse.urlparse(clean)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"Invalid remote LLM base_url: {base_url!r}")
    ip = _normalize_ip(parsed.hostname)
    if ip is not None and _is_forbidden_ip(ip):
        raise ValueError(
            f"Refusing link-local/unspecified/reserved remote host {parsed.hostname!r} (SSRF protection)."
        )
    if parsed.scheme == "http" and not _is_loopback_or_lan_host(parsed.hostname):
        raise ValueError(
            f"Refusing plaintext HTTP for public remote host {parsed.hostname!r}; use https:// instead."
        )
    return clean


def _sanitize_error(exc: Exception, *, api_key: str = "") -> str:
    msg = redact_user_home(f"{type(exc).__name__}: {exc}")
    if api_key:
        msg = msg.replace(api_key, "<REDACTED_KEY>")
    return msg


def load_remote_config(config_file: Path | None = None) -> dict[str, str] | None:
    """Load optional BYOK remote config from env vars or gitignored local remote_llm.json."""
    env_url = os.environ.get("FOLIOBRIDGE_REMOTE_URL", "").strip() or os.environ.get("PM_REMOTE_LLM_URL", "").strip()
    if env_url:
        return {
            "provider": os.environ.get("FOLIOBRIDGE_REMOTE_PROVIDER", "Remote LLM").strip() or "Remote LLM",
            "base_url": validate_remote_base_url(env_url),
            "model": os.environ.get("FOLIOBRIDGE_REMOTE_MODEL", "").strip(),
            "api_key": (
                os.environ.get("FOLIOBRIDGE_REMOTE_API_KEY", "").strip()
                or os.environ.get("PM_REMOTE_LLM_API_KEY", "").strip()
            ),
            "source": "environment",
        }
    if config_file and config_file.is_file():
        try:
            raw = json.loads(config_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            return None
        if isinstance(raw, dict) and raw.get("base_url"):
            return {
                "provider": str(raw.get("provider") or "Remote LLM").strip(),
                "base_url": validate_remote_base_url(str(raw["base_url"])),
                "model": str(raw.get("model") or "").strip(),
                "api_key": str(raw.get("api_key") or "").strip(),
                "source": "remote_llm.json",
            }
    return None


def _opener_for_url(base_url: str) -> urllib.request.OpenerDirector:
    host = urllib.parse.urlparse(base_url).hostname or ""
    if _is_loopback_or_lan_host(host):
        return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())
    return urllib.request.build_opener(_NoRedirectHandler())


def _derive_models_probe_url(base_url: str) -> str:
    clean = base_url.rstrip("/")
    if clean.endswith("/models"):
        return clean
    if clean.endswith("/chat/completions"):
        return clean[: -len("/chat/completions")] + "/models"
    return f"{clean}/models"


def check_remote_health(config_file: Path | None = None, *, timeout: float = 3.0) -> dict[str, Any]:
    """Verify reachability of configured BYOK remote/cloud endpoint without ever returning api_key."""
    try:
        cfg = load_remote_config(config_file)
    except ValueError as exc:
        return {"configured": True, "connected": False, "provider": None, "base_url": None, "error": str(exc)}
    if not cfg:
        return {"configured": False, "connected": False, "provider": None, "base_url": None, "error": None}

    probe_url = _derive_models_probe_url(cfg["base_url"])
    headers = {"Accept": "application/json"}
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    req = urllib.request.Request(probe_url, headers=headers, method="GET")
    try:
        with _opener_for_url(cfg["base_url"]).open(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        models = [str(m["id"]) for m in body.get("data", []) if isinstance(m, dict) and m.get("id")]
        return {
            "configured": True,
            "connected": True,
            "provider": cfg["provider"],
            "base_url": cfg["base_url"],
            "model": cfg["model"] or (models[0] if models else ""),
            "model_count": len(models),
            "error": None,
        }
    except Exception as exc:
        return {
            "configured": True,
            "connected": False,
            "provider": cfg["provider"],
            "base_url": cfg["base_url"],
            "model": cfg["model"],
            "error": _sanitize_error(exc, api_key=cfg["api_key"]),
        }


def sanitize_outbound_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Enforce mandatory Sixth-Law DLP + user-home redaction before any outbound remote LLM call."""
    cleaned: list[dict[str, str]] = []
    for msg in messages:
        role = str(msg.get("role") or "user")
        content = redact_user_home(str(msg.get("content") or ""))
        assert_dlp_clean(content)
        cleaned.append({"role": role, "content": content})
    return cleaned


def stream_remote_chat(
    messages: list[dict[str, str]],
    *,
    config_file: Path | None = None,
    model: str | None = None,
    max_tokens: int = 384,
    temperature: float = 0.25,
    timeout: float = 45.0,
) -> Iterator[str]:
    """Stream tokens from a configured BYOK OpenAI-compatible remote endpoint after DLP scrub."""
    cfg = load_remote_config(config_file)
    if not cfg:
        raise RuntimeError("No BYOK remote LLM endpoint configured.")
    safe_messages = sanitize_outbound_messages(messages)
    target_model = (model or cfg["model"]).strip()
    if not target_model:
        raise ValueError("Remote LLM call requires a configured model name.")

    url = (
        cfg["base_url"]
        if cfg["base_url"].endswith("/chat/completions")
        else f"{cfg['base_url']}/chat/completions"
    )
    payload = json.dumps(
        {
            "model": target_model,
            "messages": safe_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
        }
    ).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with _opener_for_url(cfg["base_url"]).open(req, timeout=timeout) as resp:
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


def chat_remote(
    messages: list[dict[str, str]],
    *,
    config_file: Path | None = None,
    model: str | None = None,
    max_tokens: int = 384,
    temperature: float = 0.25,
    timeout: float = 45.0,
) -> str:
    return "".join(
        stream_remote_chat(
            messages,
            config_file=config_file,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )
    ).strip()
