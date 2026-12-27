"""Unified 4-Tier AI Engine Router (Grounded -> llama.cpp -> Ollama -> BYOK Remote)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ..config import WorkspaceConfig
from ..dlp import assert_dlp_clean, redact_user_home
from ..memory import evaluate_pm_response, record_briefing
from .grounded import build_conductor_system_prompt, extract_task_proposal, run_grounded_briefing
from .llamacpp import chat_llamacpp, check_llamacpp_health, stream_llamacpp_chat
from .ollama import chat_ollama, check_dual_vram_conflict, check_ollama_health, stream_ollama_chat
from .remote import chat_remote, check_remote_health, stream_remote_chat

VALID_MODES: tuple[str, ...] = ("auto", "grounded", "llamacpp", "ollama", "remote")


def engine_status(cfg: WorkspaceConfig, *, vram_total_mib: int | None = None) -> dict[str, Any]:
    """Return live status across all 4 pluggable AI inference tiers."""
    llama = check_llamacpp_health(port=cfg.llama_port, key_file=cfg.llama_api_key_file)
    ollama = check_ollama_health(port=cfg.ollama_port)
    remote = check_remote_health(config_file=cfg.remote_llm_config_file)
    vram_guard = check_dual_vram_conflict(llama, ollama, vram_total_mib=vram_total_mib)

    if llama["running"] and not llama["auth_error"]:
        active_tier = "llamacpp"
    elif ollama["running"] and ollama["installed_models"]:
        active_tier = "ollama"
    elif remote["connected"]:
        active_tier = "remote"
    else:
        active_tier = "grounded"

    return {
        "active_tier": active_tier,
        "grounded": {"ready": True, "vram_mib": 0},
        "llamacpp": llama,
        "ollama": ollama,
        "remote": remote,
        "dual_vram_guard": vram_guard,
    }


def meridian_chat(
    cfg: WorkspaceConfig,
    message: str,
    *,
    agent: str = "meridian",
    mode: str = "auto",
    model: str | None = None,
    project: str | None = None,
    save_briefing: bool = False,
) -> dict[str, Any]:
    """Route a PM prompt through the selected AI tier with automatic safe Grounded fallback."""
    clean_msg = str(message or "").strip()
    if not clean_msg:
        raise ValueError("Chat message cannot be empty")
    assert_dlp_clean(clean_msg)
    req_mode = str(mode or "auto").strip().lower()
    if req_mode not in VALID_MODES:
        raise ValueError(f"Unsupported engine mode {mode!r}; allowed: {VALID_MODES}")

    sys_prompt, ctx = build_conductor_system_prompt(cfg, agent=agent, query=clean_msg, project=project)
    messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": clean_msg}]
    proposal = extract_task_proposal(clean_msg, project=project)

    reply_text = ""
    used_backend = "grounded-deterministic"
    used_model = "grounded"
    fallback_reason: str | None = None

    order: list[str]
    if req_mode == "auto":
        order = ["llamacpp", "ollama", "remote", "grounded"]
    elif req_mode == "grounded":
        order = ["grounded"]
    else:
        order = [req_mode, "grounded"]

    for tier in order:
        if tier == "grounded":
            res = run_grounded_briefing(cfg, clean_msg, agent=agent, project=project, context=ctx)
            reply_text = res["reply"]
            used_backend = res["backend"]
            used_model = res["model"]
            break
        if tier == "llamacpp":
            h = check_llamacpp_health(port=cfg.llama_port, key_file=cfg.llama_api_key_file)
            if h["running"] and not h["auth_error"]:
                try:
                    reply_text = chat_llamacpp(messages, port=cfg.llama_port, key_file=cfg.llama_api_key_file)
                    if reply_text:
                        used_backend = f"llamacpp:{cfg.llama_port}"
                        used_model = (h["loaded_models"][0] if h["loaded_models"] else model) or "local-gguf"
                        break
                except Exception as exc:
                    fallback_reason = f"llamacpp error: {exc}"
            else:
                fallback_reason = h.get("error") or "llamacpp idle"
        elif tier == "ollama":
            oh = check_ollama_health(port=cfg.ollama_port)
            target_m = model or (oh["installed_models"][0] if oh["installed_models"] else "")
            if oh["running"] and target_m:
                try:
                    reply_text = chat_ollama(messages, model=target_m, port=cfg.ollama_port)
                    if reply_text:
                        used_backend = f"ollama:{cfg.ollama_port}"
                        used_model = target_m
                        break
                except Exception as exc:
                    fallback_reason = f"ollama error: {exc}"
            else:
                fallback_reason = oh.get("error") or "ollama idle"
        elif tier == "remote":
            rh = check_remote_health(config_file=cfg.remote_llm_config_file)
            if rh["configured"] and rh["connected"]:
                try:
                    reply_text = chat_remote(messages, config_file=cfg.remote_llm_config_file, model=model)
                    if reply_text:
                        used_backend = f"remote:{rh['provider']}"
                        used_model = model or rh.get("model") or "remote"
                        break
                except Exception as exc:
                    fallback_reason = f"remote error: {exc}"
            else:
                fallback_reason = rh.get("error") or "remote not configured"

    reply_text = redact_user_home(reply_text)
    eval_res = evaluate_pm_response(reply_text)
    if save_briefing and eval_res["checks"]["dlp_clean"]:
        record_briefing(
            cfg.db_path,
            agent=agent,
            model=used_model,
            summary_text=reply_text,
            metrics=ctx["telemetry"]["tasks"],
        )

    out: dict[str, Any] = {
        "agent": agent,
        "backend": used_backend,
        "model": used_model,
        "reply": reply_text,
        "eval": eval_res,
        "proposed_action": proposal,
    }
    if fallback_reason and used_backend == "grounded-deterministic" and req_mode != "grounded":
        out["fallback_reason"] = redact_user_home(fallback_reason)
    return out


def stream_meridian_chat(
    cfg: WorkspaceConfig,
    message: str,
    *,
    agent: str = "meridian",
    mode: str = "auto",
    model: str | None = None,
    project: str | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield incremental streaming events ('meta', 'token', 'done') across all 4 AI tiers."""
    clean_msg = str(message or "").strip()
    if not clean_msg:
        raise ValueError("Chat message cannot be empty")
    assert_dlp_clean(clean_msg)
    req_mode = str(mode or "auto").strip().lower()
    if req_mode not in VALID_MODES:
        raise ValueError(f"Unsupported engine mode {mode!r}")

    sys_prompt, ctx = build_conductor_system_prompt(cfg, agent=agent, query=clean_msg, project=project)
    messages = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": clean_msg}]
    proposal = extract_task_proposal(clean_msg, project=project)

    def _open_tier_stream(tier: str) -> tuple[str, str, Iterator[str]] | None:
        if tier == "llamacpp":
            h = check_llamacpp_health(port=cfg.llama_port, key_file=cfg.llama_api_key_file)
            if not (h["running"] and not h["auth_error"]):
                return None
            b_name = f"llamacpp:{cfg.llama_port}"
            m_name = (h["loaded_models"][0] if h["loaded_models"] else model) or "local-gguf"
            return b_name, m_name, stream_llamacpp_chat(messages, port=cfg.llama_port, key_file=cfg.llama_api_key_file)
        if tier == "ollama":
            oh = check_ollama_health(port=cfg.ollama_port)
            target_m = model or (oh["installed_models"][0] if oh["installed_models"] else "")
            if not (oh["running"] and target_m):
                return None
            return f"ollama:{cfg.ollama_port}", target_m, stream_ollama_chat(
                messages, model=target_m, port=cfg.ollama_port
            )
        if tier == "remote":
            rh = check_remote_health(config_file=cfg.remote_llm_config_file)
            if not (rh["configured"] and rh["connected"]):
                return None
            m_name = model or rh.get("model") or "remote"
            return f"remote:{rh['provider']}", m_name, stream_remote_chat(
                messages, config_file=cfg.remote_llm_config_file, model=model
            )
        return None

    order = ["llamacpp", "ollama", "remote"] if req_mode == "auto" else ([] if req_mode == "grounded" else [req_mode])
    live_handle: tuple[str, str, str, Iterator[str]] | None = None
    fallback_reason: str | None = None

    # Probe tiers until we receive the very first live token (zero buffering of remaining tokens).
    for tier in order:
        try:
            opened = _open_tier_stream(tier)
            if opened is None:
                continue
            b_name, m_name, token_iter = opened
            first_tok = next(token_iter, None)
            if first_tok:
                live_handle = (b_name, m_name, first_tok, token_iter)
                break
        except Exception as exc:
            fallback_reason = redact_user_home(f"{tier} stream error: {exc}")
            continue

    interrupted = False
    if live_handle is not None:
        backend, used_model, first_tok, token_iter = live_handle
        collected: list[str] = []
        yield {"event": "meta", "data": {"agent": agent, "backend": backend, "model": used_model}}
        clean_first = redact_user_home(first_tok)
        collected.append(clean_first)
        yield {"event": "token", "data": {"delta": clean_first}}
        try:
            for tok in token_iter:
                clean_tok = redact_user_home(tok)
                collected.append(clean_tok)
                yield {"event": "token", "data": {"delta": clean_tok}}
        except Exception as exc:
            interrupted = True
            fallback_reason = redact_user_home(f"stream interrupted: {exc}")
        full = redact_user_home("".join(collected).strip())
    else:
        res = run_grounded_briefing(cfg, clean_msg, agent=agent, project=project, context=ctx)
        backend = res["backend"]
        used_model = res["model"]
        full = res["reply"]
        yield {"event": "meta", "data": {"agent": agent, "backend": backend, "model": used_model}}
        for line in full.splitlines(keepends=True):
            yield {"event": "token", "data": {"delta": line}}

    eval_res = evaluate_pm_response(full)
    done_payload: dict[str, Any] = {
        "agent": agent,
        "backend": backend,
        "model": used_model,
        "reply": full,
        "eval": eval_res,
        "proposed_action": proposal,
        "interrupted": interrupted,
    }
    if fallback_reason:
        done_payload["fallback_reason"] = fallback_reason
    yield {"event": "done", "data": done_payload}
