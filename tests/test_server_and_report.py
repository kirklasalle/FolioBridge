"""Milestone 4 test suite: Loopback-hardened HTTP/SSE server, Dual-Surface UI, CSRF/CSP, and HTML report."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from foliobridge.cli import main as cli_main
from foliobridge.config import load_workspace_config
from foliobridge.memory import record_lesson
from foliobridge.report import generate_project_status_report_html
from foliobridge.scanner import init_demo_workspace
from foliobridge.server import create_server, validate_loopback_host
from foliobridge.uks import query_graph

_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _req(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    hdrs = dict(headers or {})
    data: bytes | None = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with _NO_PROXY.open(req, timeout=10.0) as resp:
            return int(resp.status), {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as exc:
        return int(exc.code), {k.lower(): v for k, v in exc.headers.items()}, exc.read()


def test_loopback_sovereignty_host_validation() -> None:
    assert validate_loopback_host("127.0.0.1") == "127.0.0.1"
    assert validate_loopback_host("localhost") == "localhost"
    assert validate_loopback_host("::1") == "::1"
    wildcard = ".".join(["0", "0", "0", "0"])
    for bad in (wildcard, "192.168.1.50", "10.0.0.5", "example.com"):
        with pytest.raises(ValueError, match="Loopback Sovereignty"):
            validate_loopback_host(bad)


def test_standalone_html_report_zero_cdn_and_xss_escaped(tmp_path: Path) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)

    # Inject XSS probe into workspace_name and verify strict HTML escaping
    cfg.workspace_name = 'Studio <script>alert("xss")</script>'
    cfg.save()

    html_doc = generate_project_status_report_html(cfg)
    assert "<!doctype html>" in html_doc.lower()
    assert "Priority Projects (Start Here)" in html_doc
    assert "Suggested Handoff Prompt" in html_doc
    assert "AtlasAPI" in html_doc
    # Zero external CDN references
    assert "cdn.jsdelivr.net" not in html_doc
    assert "fonts.googleapis.com" not in html_doc
    assert "https://" not in html_doc
    # Strict XSS escaping & zero inline onclick attributes (SEC-M4-03)
    assert '<script>alert("xss")</script>' not in html_doc
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_doc
    assert 'onclick="' not in html_doc

    # Verify CLI `foliobridge report --out` writes cleanly
    out_html = tmp_path / "out_report.html"
    assert cli_main(["report", "--workspace", str(ws), "--out", str(out_html)]) == 0
    assert out_html.is_file() and out_html.stat().st_size > 2000


def test_dual_surface_server_security_crud_sse_and_quarantine(tmp_path: Path) -> None:
    ws = tmp_path / "demo"
    init_demo_workspace(ws)
    cfg = load_workspace_config(ws)
    cfg.llama_port = 1
    cfg.ollama_port = 1
    # Seed 1 quarantined lesson to verify UI quarantine API end-to-end
    quarantined = record_lesson(
        cfg.db_path,
        guidance="Quarantined MCP lesson for UI review test.",
        project="AtlasAPI",
        category="security",
        agent="mcp",
        approved=False,
    )

    srv = create_server(cfg, host="127.0.0.1", port=0)
    port = int(srv.server_address[1])
    base = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()

    try:
        # 1. Dual-Surface static HTML, JS, CSS, SVG favicon + Zero-CDN strict CSP
        for route, expected_mime in (
            ("/", "text/html"),
            ("/control/", "text/html"),
            ("/overview/", "text/html"),
            ("/assets/styles.css", "text/css"),
            ("/assets/control.js", "application/javascript"),
            ("/assets/overview.js", "application/javascript"),
            ("/favicon.ico", "image/svg+xml"),
        ):
            code, hdrs, body = _req(f"{base}{route}")
            assert code == 200, f"{route} failed with {code}"
            assert expected_mime in hdrs.get("content-type", "")
            assert "default-src 'self'" in hdrs.get("content-security-policy", "")
            assert hdrs.get("x-frame-options") == "DENY"
            assert hdrs.get("x-content-type-options") == "nosniff"
            if route in {"/", "/overview/"}:
                txt = body.decode("utf-8")
                assert "cdn.jsdelivr.net" not in txt
                assert "unpkg.com" not in txt
                assert "fonts.googleapis.com" not in txt

        # 2. Path traversal blocked strictly
        code, _, _ = _req(f"{base}/assets/../../pyproject.toml")
        assert code == 404

        # 3. SEC-M4-01: Cross-origin & wrong-port localhost CSRF blocked on mutations
        for bad_hdrs in (
            {"Origin": "https://evil.example"},
            {"Origin": "http://localhost:3000"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            code, _, _ = _req(
                f"{base}/api/tasks",
                method="POST",
                payload={"title": "CSRF attempt"},
                headers=bad_hdrs,
            )
            assert code == 403, f"Expected 403 for {bad_hdrs}, got {code}"

        # Valid same-port loopback Origin succeeds
        code, _, raw = _req(
            f"{base}/api/tasks",
            method="POST",
            payload={"title": "Verify M4 Control Center API", "project": "AtlasAPI", "status": "queued"},
            headers={"Origin": f"http://127.0.0.1:{port}", "Sec-Fetch-Site": "same-origin"},
        )
        assert code == 201
        created_id = json.loads(raw)["task"]["id"]

        # 4. SEC-M4-02: Marking Done with evidence syncs verified UKS outcome + project link
        code, _, raw = _req(
            f"{base}/api/tasks/{created_id}",
            method="PATCH",
            payload={"status": "done", "evidence": "commit cafe1234 | M4 UI tests pass"},
        )
        assert code == 200
        patched = json.loads(raw)
        assert patched["task"]["status"] == "done"
        assert patched["uks_outcome_recorded"] == f"milestone:verified-{created_id}"
        g = query_graph(cfg.db_path, "project:AtlasAPI", max_hops=2)
        assert any(n["node_id"] == f"task:{created_id}" for n in g["nodes"])

        # Sixth-Law DLP blocks secrets via HTTP API with 400
        code, _, raw = _req(
            f"{base}/api/tasks",
            method="POST",
            payload={"title": "Leak ghp_" + "Q" * 36},
        )
        assert code == 400
        assert "DLP" in json.loads(raw)["error"]

        # Delete task succeeds
        code, _, _ = _req(f"{base}/api/tasks/{created_id}", method="DELETE")
        assert code == 200

        # 5. Live SSE Streaming endpoint (/api/meridian/stream) emits meta, token, done + proposed_action
        code, hdrs, raw = _req(
            f"{base}/api/meridian/stream",
            method="POST",
            payload={"message": "Add task: Audit M4 release", "agent": "meridian", "mode": "grounded"},
        )
        assert code == 200
        assert "text/event-stream" in hdrs.get("content-type", "")
        sse_text = raw.decode("utf-8")
        assert "event: meta\n" in sse_text
        assert "event: token\n" in sse_text
        assert "event: done\n" in sse_text
        assert "Audit M4 release" in sse_text

        # Invalid council agent rejected cleanly (CORR-M4-01)
        code, _, _ = _req(
            f"{base}/api/meridian/stream",
            method="POST",
            payload={"message": "Hello", "agent": "unknown_agent", "mode": "grounded"},
        )
        assert code == 400

        # 6. UKS proposal quarantine -> approve round-trip via API
        code, _, raw = _req(
            f"{base}/api/uks/propose",
            method="POST",
            payload={
                "source_id": "project:PulseCLI",
                "relation": "depends_on",
                "target_id": "project:AtlasAPI",
                "rationale": "UI proposal test",
            },
        )
        assert code == 201
        pid = json.loads(raw)["proposal"]["proposal_id"]
        code, _, raw = _req(f"{base}/api/uks/proposals/{pid}/approve", method="POST", payload={})
        assert code == 200
        assert json.loads(raw)["proposal"]["status"] == "approved"

        # 7. Playbook Memory quarantined MCP lesson -> approve round-trip via API
        code, _, raw = _req(f"{base}/api/memory")
        assert code == 200
        mem_data = json.loads(raw)
        assert mem_data["pending_lessons"] == 1
        code, _, raw = _req(f"{base}/api/memory/pending/{quarantined['id']}/approve", method="POST", payload={})
        assert code == 200
        assert json.loads(raw)["action"] == "approved"

        # 8. Preflight + Standalone HTML Report download endpoint
        code, _, raw = _req(f"{base}/api/preflight?project=AtlasAPI")
        assert code == 200 and json.loads(raw)["ok"] is True

        code, hdrs, raw = _req(f"{base}/api/report/html?download=1")
        assert code == 200
        assert "attachment;" in hdrs.get("content-disposition", "")
        assert "FolioBridge_Project_Report_" in hdrs.get("content-disposition", "")
        assert b"Priority Projects (Start Here)" in raw
    finally:
        srv.shutdown()
        srv.server_close()
