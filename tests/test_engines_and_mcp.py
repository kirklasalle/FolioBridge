"""Milestone 3 test suite: 4-tier AI engine router, DLP/SSRF guards, preflight, and live MCP 2025-11-25 stdio."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from foliobridge.config import load_workspace_config
from foliobridge.engines import engine_status, meridian_chat, stream_meridian_chat
from foliobridge.engines.llamacpp import check_llamacpp_health
from foliobridge.engines.ollama import check_dual_vram_conflict, check_ollama_health
from foliobridge.engines.remote import chat_remote, check_remote_health, validate_remote_base_url
from foliobridge.memory import list_pending_lessons, memory_stats, resolve_pending_lesson, search_lessons
from foliobridge.preflight import run_workspace_preflight
from foliobridge.scanner import init_demo_workspace
from foliobridge.uks import uks_stats


def _start_mock_server(handler_cls: type[BaseHTTPRequestHandler]) -> tuple[ThreadingHTTPServer, int]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_grounded_briefing_proposal_and_eval(tmp_path: Path) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)

    res = meridian_chat(
        cfg,
        "Add task: Verify M3 release checklist",
        agent="meridian",
        mode="grounded",
        project="AtlasAPI",
        save_briefing=True,
    )
    assert res["backend"] == "grounded-deterministic"
    assert res["model"] == "grounded"
    assert res["eval"]["passed"] is True
    assert res["eval"]["score"] == 100.0
    assert res["proposed_action"] is not None
    assert res["proposed_action"]["requires_confirmation"] is True
    assert res["proposed_action"]["payload"]["title"] == "Verify M3 release checklist"
    assert memory_stats(cfg.db_path)["recorded_briefings"] == 1

    # Sixth-Law DLP blocks secrets in chat prompts immediately
    fake_secret = "ghp_" + "A" * 36
    with pytest.raises(ValueError, match="Sixth-Law DLP"):
        meridian_chat(cfg, f"Analyze token {fake_secret}", mode="grounded")


def test_llamacpp_auth_bridge_and_true_incremental_streaming(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)
    monkeypatch.delenv("FOLIOBRIDGE_LLAMA_API_KEY", raising=False)
    monkeypatch.delenv("PM_LLAMA_API_KEY", raising=False)

    expected_key = "test-ephemeral-loopback-key-99"
    token_gate = threading.Event()
    first_token_sent = threading.Event()

    class MockLlamaHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _authorized(self) -> bool:
            return self.headers.get("Authorization") == f"Bearer {expected_key}"

        def do_GET(self) -> None:
            if not self._authorized():
                self.send_response(401)
                self.end_headers()
                self.wfile.write(b'{"error":"unauthorized"}')
                return
            body = json.dumps({"data": [{"id": "qwen2.5-3b-instruct-q4_k_m.gguf"}]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            if not self._authorized():
                self.send_response(401)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length") or "0")
            _ = self.rfile.read(length)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            c1 = b'data: {"choices":[{"delta":{"content":"Verified win: tests pass. "}}]}\n\n'
            first_token_sent.set()
            self.wfile.write(c1)
            self.wfile.flush()
            # Wait until test asserts it already received token 1 (proves incremental streaming!)
            token_gate.wait(timeout=5.0)
            c2 = b'data: {"choices":[{"delta":{"content":"Next move: 1. Ship AtlasAPI."}}]}\n\n'
            self.wfile.write(c2)
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

    server, port = _start_mock_server(MockLlamaHandler)
    try:
        cfg.llama_port = port
        # Missing key -> auth_error True
        h_fail = check_llamacpp_health(port=port, key_file=cfg.llama_api_key_file)
        assert h_fail["running"] is True
        assert h_fail["auth_error"] is True

        # Write keyfile bridge -> healthy & key never returned
        cfg.llama_api_key_file.write_text(expected_key, encoding="utf-8")
        h_ok = check_llamacpp_health(port=port, key_file=cfg.llama_api_key_file)
        assert h_ok["running"] is True
        assert h_ok["auth_error"] is False
        assert h_ok["loaded_models"] == ["qwen2.5-3b-instruct-q4_k_m.gguf"]
        assert expected_key not in json.dumps(h_ok)

        # CORR-M3-01 regression: stream_meridian_chat MUST emit meta + token #1 BEFORE server emits token #2
        gen = stream_meridian_chat(cfg, "What is our top priority?", mode="llamacpp")
        ev_meta = next(gen)
        assert ev_meta["event"] == "meta"
        assert ev_meta["data"]["backend"] == f"llamacpp:{port}"
        ev_tok1 = next(gen)
        assert ev_tok1["event"] == "token"
        assert "Verified win" in ev_tok1["data"]["delta"]
        assert first_token_sent.is_set()
        assert not token_gate.is_set()  # Still gated — token 2 has not even been written yet!

        token_gate.set()
        rest = list(gen)
        assert any(e["event"] == "token" and "Next move" in e["data"]["delta"] for e in rest)
        done_ev = rest[-1]
        assert done_ev["event"] == "done"
        assert done_ev["data"]["interrupted"] is False
        assert done_ev["data"]["eval"]["passed"] is True
    finally:
        token_gate.set()
        server.shutdown()
        server.server_close()


def test_ollama_adapter_and_dual_vram_guard(tmp_path: Path) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)

    class MockOllamaHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:
            if self.path == "/api/tags":
                body = json.dumps({"models": [{"name": "qwen2.5:3b"}]}).encode("utf-8")
            elif self.path == "/api/ps":
                body = json.dumps({"models": [{"name": "qwen2.5:3b"}]}).encode("utf-8")
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or "0")
            _ = self.rfile.read(length)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(
                b'data: {"choices":[{"delta":{"content":"Ollama ready. Next step: run preflight."}}]}\n\n'
            )
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

    server, port = _start_mock_server(MockOllamaHandler)
    try:
        cfg.ollama_port = port
        oh = check_ollama_health(port=port)
        assert oh["running"] is True
        assert oh["installed_models"] == ["qwen2.5:3b"]
        assert oh["active_vram_models"] == ["qwen2.5:3b"]

        # Dual-VRAM guard on <= 6 GB GPU vs 12 GB GPU
        fake_llama_on = {"running": True, "auth_error": False}
        guard_4gb = check_dual_vram_conflict(fake_llama_on, oh, vram_total_mib=4096)
        assert guard_4gb["conflict"] is True
        assert guard_4gb["warning"] is not None

        guard_12gb = check_dual_vram_conflict(fake_llama_on, oh, vram_total_mib=12288)
        assert guard_12gb["conflict"] is False

        res = meridian_chat(cfg, "Give me a quick status", mode="ollama")
        assert res["backend"] == f"ollama:{port}"
        assert res["model"] == "qwen2.5:3b"
        assert "Next step" in res["reply"]
    finally:
        server.shutdown()
        server.server_close()


def test_remote_https_ssrf_redirect_and_outbound_dlp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOLIOBRIDGE_REMOTE_URL", raising=False)
    monkeypatch.delenv("PM_REMOTE_LLM_URL", raising=False)

    # Plaintext public HTTP rejected
    with pytest.raises(ValueError, match="plaintext HTTP"):
        validate_remote_base_url("http://api.openai.com/v1")

    # SEC-M3-01 regression: cloud IMDS link-local & unspecified IPs rejected even over https or IPv4-mapped IPv6
    for bad_url in (
        "http://169.254.169.254/latest/meta-data",
        "https://169.254.169.254/v1",
        "http://[::ffff:169.254.169.254]/v1",
        "http://0.0.0.0/v1",
    ):
        with pytest.raises(ValueError, match="SSRF protection"):
            validate_remote_base_url(bad_url)

    assert validate_remote_base_url("https://api.openai.com/v1") == "https://api.openai.com/v1"
    assert validate_remote_base_url("http://127.0.0.1:9999/v1") == "http://127.0.0.1:9999/v1"

    hits = {"post_count": 0}
    mock_bearer = "remote-mock-bearer-" + "987654"

    class MockRemoteHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:
            if self.path == "/redirect/models":
                self.send_response(302)
                self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                self.end_headers()
                return
            if self.path == "/v1/models":
                body = json.dumps({"data": [{"id": "frontier-pm-1"}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self) -> None:
            hits["post_count"] += 1
            length = int(self.headers.get("Content-Length") or "0")
            _ = self.rfile.read(length)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b'data: {"choices":[{"delta":{"content":"Remote advice: 1. Ship cleanly."}}]}\n\n')
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()

    server, port = _start_mock_server(MockRemoteHandler)
    try:
        # SEC-M3-01 regression: HTTP 302 redirect MUST be refused cleanly
        redir_cfg = tmp_path / "remote_redir.json"
        redir_cfg.write_text(
            json.dumps({"provider": "Redir", "base_url": f"http://127.0.0.1:{port}/redirect", "model": "x"}),
            encoding="utf-8",
        )
        rh_redir = check_remote_health(config_file=redir_cfg)
        assert rh_redir["connected"] is False
        assert "redirect" in (rh_redir["error"] or "").lower()

        # CORR-M3-03 regression: base_url ending in /chat/completions still probes /v1/models cleanly
        ok_cfg = tmp_path / "remote_ok.json"
        ok_cfg.write_text(
            json.dumps(
                {
                    "provider": "MockBYOK",
                    "base_url": f"http://127.0.0.1:{port}/v1/chat/completions",
                    "model": "frontier-pm-1",
                    "api_key": mock_bearer,
                }
            ),
            encoding="utf-8",
        )
        rh_ok = check_remote_health(config_file=ok_cfg)
        assert rh_ok["connected"] is True
        assert rh_ok["model"] == "frontier-pm-1"
        assert mock_bearer not in json.dumps(rh_ok)

        # Mandatory outbound Sixth-Law DLP blocks BEFORE any HTTP POST occurs
        leaked_tok = "sk-proj-" + "Z" * 24
        with pytest.raises(ValueError, match="Sixth-Law DLP"):
            chat_remote([{"role": "user", "content": f"Here is {leaked_tok}"}], config_file=ok_cfg)
        assert hits["post_count"] == 0

        # Clean outbound prompt succeeds
        reply = chat_remote([{"role": "user", "content": "Give top 1 priority"}], config_file=ok_cfg)
        assert "Ship cleanly" in reply
        assert hits["post_count"] == 1
    finally:
        server.shutdown()
        server.server_close()


def test_engine_status_and_workspace_preflight(tmp_path: Path) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)
    cfg.llama_port = 1
    cfg.ollama_port = 1

    st = engine_status(cfg)
    assert st["active_tier"] == "grounded"
    assert st["grounded"]["ready"] is True

    pf_all = run_workspace_preflight(cfg)
    assert pf_all["ok"] is True

    pf_atlas = run_workspace_preflight(cfg, project="AtlasAPI")
    assert pf_atlas["ok"] is True
    assert len(pf_atlas["project_gates"]) >= 2

    # OrbitSDK has 1 open security alert in demo fixture -> project gate fails
    pf_orbit = run_workspace_preflight(cfg, project="OrbitSDK")
    assert pf_orbit["ok"] is False

    # Injecting a secret into a brief causes DLP preflight check to fail
    (cfg.briefs_dir / "leak.md").write_text("Token: ghp_" + "X" * 36 + "\n", encoding="utf-8")
    pf_leak = run_workspace_preflight(cfg)
    assert pf_leak["ok"] is False
    dlp_check = next(c for c in pf_leak["checks"] if c["gate"] == "sixth_law_dlp_clean")
    assert dlp_check["passed"] is False


def test_mcp_stdio_live_subprocess_all_12_tools_and_gates(tmp_path: Path) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)
    edges_before = uks_stats(cfg.db_path)["edges"]

    env = os.environ.copy()
    src_dir = str(Path(__file__).resolve().parents[1] / "src")
    env["PYTHONPATH"] = src_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    # Invoke with `mcp --workspace <ws>` to match all 5 configs/mcp-clients/*.json templates!
    proc = subprocess.Popen(
        [sys.executable, "-B", "-m", "foliobridge", "mcp", "--workspace", str(ws)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        env=env,
    )
    assert proc.stdin is not None and proc.stdout is not None

    def send_and_recv(payload: dict[str, Any] | str) -> dict[str, Any]:
        line = payload if isinstance(payload, str) else json.dumps(payload)
        proc.stdin.write(line + "\n")
        proc.stdin.flush()
        raw = proc.stdout.readline()
        assert raw, f"MCP server exited prematurely; stderr={proc.stderr.read() if proc.stderr else ''}"
        return json.loads(raw)

    try:
        # 1. Initialize handshake
        r_init = send_and_recv({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert r_init["result"]["protocolVersion"] == "2025-11-25"
        assert r_init["result"]["serverInfo"]["name"] == "foliobridge"

        # 2. Notification MUST NOT produce a response; follow immediately with ping id=2
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        r_ping = send_and_recv({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        assert r_ping["id"] == 2
        assert r_ping["result"] == {}

        # 3. tools/list returns all 12 tools
        r_list = send_and_recv({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
        tool_names = [t["name"] for t in r_list["result"]["tools"]]
        assert len(tool_names) == 12
        assert set(tool_names) == {
            "folio_portfolio_summary",
            "folio_get_next_prompt",
            "folio_list_tasks",
            "folio_propose_task",
            "folio_log_exit_evidence",
            "folio_run_preflight",
            "folio_hardware_profile",
            "uks_query_graph",
            "uks_check_gates",
            "uks_propose_link",
            "memory_search_lessons",
            "memory_record_lesson",
        }

        def call_tool(req_id: int, name: str, arguments: dict[str, Any] | None = None) -> tuple[bool, dict[str, Any]]:
            resp = send_and_recv(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments if arguments is not None else {}},
                }
            )
            res = resp["result"]
            return bool(res["isError"]), json.loads(res["content"][0]["text"])

        # 4. Positive calls across all 12 tools
        is_err, summary = call_tool(4, "folio_portfolio_summary", {"tier": "all"})
        assert not is_err and len(summary["projects"]) == 5

        is_err, prompt_res = call_tool(5, "folio_get_next_prompt", {"project": "AtlasAPI"})
        assert not is_err and prompt_res["key"] == "AtlasAPI" and "suggested_prompt" in prompt_res

        is_err, tasks_res = call_tool(6, "folio_list_tasks", {})
        assert not is_err and tasks_res["metrics"]["total"] >= 1

        is_err, created = call_tool(
            7,
            "folio_propose_task",
            {"title": "Verify M3 MCP stdio contract", "project": "AtlasAPI", "status": "queued"},
        )
        assert not is_err
        created_id = created["task"]["id"]

        # Log exit evidence -> marks done, creates UKS caused_outcome + part_of project:AtlasAPI edge
        is_err, logged = call_tool(
            8,
            "folio_log_exit_evidence",
            {"task_id": created_id, "evidence": "commit deadbeef | pytest 25/25 pass", "mark_done": True},
        )
        assert not is_err
        assert logged["task"]["status"] == "done"
        assert logged["uks_outcome_recorded"] == f"milestone:verified-{created_id}"

        is_err, pf_res = call_tool(9, "folio_run_preflight", {"project": "AtlasAPI"})
        assert not is_err and pf_res["ok"] is True

        is_err, hw_res = call_tool(10, "folio_hardware_profile", {})
        assert not is_err and "local_llm_recommendation" in hw_res["compute_advisory"]

        is_err, g_res = call_tool(11, "uks_query_graph", {"node_id": "project:AtlasAPI", "max_hops": 2})
        assert not is_err and g_res["found"] is True
        assert any(n["node_id"] == f"task:{created_id}" for n in g_res["nodes"])

        is_err, gates_res = call_tool(12, "uks_check_gates", {"project": "AtlasAPI"})
        assert not is_err and len(gates_res["gates"]) >= 2

        edges_mid = uks_stats(cfg.db_path)["edges"]
        is_err, prop_res = call_tool(
            13,
            "uks_propose_link",
            {
                "source_id": "project:PulseCLI",
                "target_id": "project:AtlasAPI",
                "relation": "depends_on",
                "rationale": "Candidate CLI dependency link",
            },
        )
        assert not is_err and prop_res["status"] == "pending"
        # Anti-poisoning: active UKS edges did NOT change from uks_propose_link!
        assert uks_stats(cfg.db_path)["edges"] == edges_mid
        assert edges_mid > edges_before

        is_err, mem_hits = call_tool(14, "memory_search_lessons", {"query": "WIP", "limit": 5})
        assert not is_err and mem_hits["count"] >= 1

        # SEC-M3-02 regression: memory_record_lesson ALWAYS quarantines (ignores any auto_approve attempt)
        is_err, mem_rec = call_tool(
            15,
            "memory_record_lesson",
            {
                "guidance": "Quarantined unique_token_xyz987 lesson from external agent.",
                "project": "AtlasAPI",
                "category": "security",
                "auto_approve": True,
            },
        )
        assert not is_err
        assert mem_rec["quarantined"] is True
        assert mem_rec["lesson"]["approved"] == 0
        # Must NOT appear in active FTS5 search until operator explicitly approves!
        pre_hits = search_lessons(cfg.db_path, "unique_token_xyz987")
        assert not any("unique_token_xyz987" in x["guidance"] for x in pre_hits)
        assert len(list_pending_lessons(cfg.db_path)) == 1
        resolve_pending_lesson(cfg.db_path, int(mem_rec["lesson"]["id"]), approve=True)
        post_hits = search_lessons(cfg.db_path, "unique_token_xyz987")
        assert any("unique_token_xyz987" in x["guidance"] for x in post_hits)

        # 5. Negative security & contract gates
        # DLP block
        is_err, err_dlp = call_tool(16, "folio_propose_task", {"title": "Leak ghp_" + "B" * 36})
        assert is_err and "DLP" in err_dlp["error"]

        # SEC-M3-03: status='done' blocked on folio_propose_task
        is_err, err_done = call_tool(17, "folio_propose_task", {"title": "Skip evidence", "status": "done"})
        assert is_err and "folio_log_exit_evidence" in err_done["error"]

        # WIP guard overflow block (demo fixture starts at 2/3; add 1 more -> 3/3, then 4th fails)
        is_err, _ = call_tool(18, "folio_propose_task", {"title": "Third active slot", "status": "in_progress"})
        assert not is_err
        is_err, err_wip = call_tool(
            19, "folio_propose_task", {"title": "Fourth overflows WIP", "status": "in_progress"}
        )
        assert is_err and "WIP" in err_wip["error"]

        # SEC-M3-03: bool & zero rejected for bounded int params
        is_err, _ = call_tool(20, "uks_query_graph", {"node_id": "project:AtlasAPI", "max_hops": True})
        assert is_err
        is_err, _ = call_tool(21, "uks_query_graph", {"node_id": "project:AtlasAPI", "max_hops": 0})
        assert is_err

        # Unknown tool -> isError True
        is_err, err_unk = call_tool(22, "nonexistent_tool", {})
        assert is_err and "Unknown MCP tool" in err_unk["error"]

        # Non-dict arguments -> JSON-RPC -32602
        r_bad_args = send_and_recv(
            {
                "jsonrpc": "2.0",
                "id": 23,
                "method": "tools/call",
                "params": {"name": "folio_list_tasks", "arguments": "bad"},
            }
        )
        assert r_bad_args["error"]["code"] == -32602

        # Malformed JSON -> JSON-RPC -32700
        r_parse = send_and_recv("{not valid json")
        assert r_parse["error"]["code"] == -32700
    finally:
        proc.stdin.close()
        proc.wait(timeout=5)
        assert proc.returncode == 0
