"""Hardened loopback-only HTTP/SSE Dual-Surface server for FolioBridge (0 pip deps)."""

from __future__ import annotations

import json
import mimetypes
import socket
import threading
import urllib.parse
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import __version__
from .config import COUNCIL_AGENTS, COUNCIL_DIR, UI_DIR, WorkspaceConfig
from .dlp import redact_user_home
from .engines import VALID_MODES, engine_status, meridian_chat, stream_meridian_chat
from .engines.grounded import load_snapshot
from .hw_probe.cli import collect_hardware_profile
from .memory import (
    export_training_jsonl,
    list_pending_lessons,
    memory_stats,
    record_lesson,
    resolve_pending_lesson,
    search_lessons,
)
from .preflight import run_workspace_preflight
from .priority import rank_portfolio_projects
from .report import generate_project_status_report_html
from .tasks import create_task, delete_task, list_tasks, update_task
from .uks import (
    effective_gates,
    list_proposals,
    propose_link,
    query_graph,
    resolve_proposal,
    uks_stats,
    upsert_edge,
    upsert_node,
)

ALLOWED_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
MAX_JSON_BODY_BYTES = 256 * 1024

_STRICT_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)

_REPORT_CSP = (
    "default-src 'none'; "
    "script-src 'unsafe-inline'; "
    "style-src 'unsafe-inline'; "
    "img-src data:; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)

_FAVICON_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    b'<rect width="64" height="64" rx="14" fill="#0b0e14"/>'
    b'<rect x="3" y="3" width="58" height="58" rx="11" fill="none" stroke="#f59e0b" stroke-width="2.5"/>'
    b'<path d="M14 44 L26 20 L34 34 L42 22 L50 44" fill="none" stroke="#10b981" '
    b'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>'
    b'<circle cx="26" cy="20" r="3.5" fill="#f59e0b"/>'
    b'<circle cx="42" cy="22" r="3.5" fill="#f59e0b"/>'
    b"</svg>"
)


def validate_loopback_host(host: str) -> str:
    clean = str(host or "127.0.0.1").strip().lower().strip("[]")
    if clean not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Loopback Sovereignty Guard: refusing non-loopback bind host {host!r}. "
            "Use '127.0.0.1', 'localhost', or '::1'."
        )
    return clean


def _load_council_roster() -> dict[str, Any]:
    roster_file = COUNCIL_DIR / "roster.json"
    if roster_file.is_file():
        try:
            return json.loads(roster_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return {"conductor": "meridian", "agents": {a: {"name": a.title()} for a in COUNCIL_AGENTS}}


class FolioBridgeHTTPServer(ThreadingHTTPServer):
    """Multi-threaded loopback HTTP/SSE server carrying WorkspaceConfig and cached hardware profile."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address: tuple[str, int], cfg: WorkspaceConfig) -> None:
        self.cfg = cfg
        self._hw_lock = threading.Lock()
        self._hw_cache: dict[str, Any] | None = None
        if ":" in str(server_address[0]):
            self.address_family = socket.AF_INET6
        super().__init__(server_address, FolioBridgeRequestHandler)

    def get_hardware_profile(self, *, refresh: bool = False) -> dict[str, Any]:
        with self._hw_lock:
            if self._hw_cache is None or refresh:
                self._hw_cache = collect_hardware_profile(redact=True)
            return self._hw_cache


class FolioBridgeRequestHandler(BaseHTTPRequestHandler):
    server: FolioBridgeHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _bound_port(self) -> int:
        return int(self.server.server_address[1])

    def _is_valid_loopback_host_header(self) -> bool:
        raw_host = (self.headers.get("Host") or "").strip().lower()
        if not raw_host:
            return True
        parsed = urllib.parse.urlparse(f"http://{raw_host}")
        host_only = (parsed.hostname or "").lower()
        if host_only not in ALLOWED_LOOPBACK_HOSTS:
            return False
        if parsed.port is not None and parsed.port != self._bound_port():
            return False
        return True

    def _is_valid_mutation_origin(self) -> bool:
        if not self._is_valid_loopback_host_header():
            return False
        sec_fetch_site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if sec_fetch_site and sec_fetch_site not in {"same-origin", "none"}:
            return False
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True
        parsed = urllib.parse.urlparse(origin)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "http" or host not in ALLOWED_LOOPBACK_HOSTS:
            return False
        return parsed.port == self._bound_port()

    def _apply_security_headers(self, *, csp: str = _STRICT_CSP, no_store: bool = False) -> None:
        self.send_header("Content-Security-Policy", csp)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        if no_store:
            self.send_header("Cache-Control", "no-store")

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        *,
        csp: str = _STRICT_CSP,
        no_store: bool = False,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self._apply_security_headers(csp=csp, no_store=no_store)
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, raw, "application/json; charset=utf-8", no_store=True)

    def _send_error_json(self, status: int, message: str) -> None:
        self._send_json(status, {"ok": False, "error": redact_user_home(str(message))})

    def _read_json_body(self) -> dict[str, Any]:
        if (self.headers.get("Transfer-Encoding") or "").strip():
            raise ValueError("Chunked Transfer-Encoding is not permitted on local JSON endpoints")
        raw_len = (self.headers.get("Content-Length") or "0").strip()
        if not raw_len.isdigit():
            raise ValueError("Invalid Content-Length header")
        length = int(raw_len)
        if length > MAX_JSON_BODY_BYTES:
            raise OverflowError(f"Request body exceeds limit ({MAX_JSON_BODY_BYTES} bytes)")
        if length == 0:
            return {}
        body = self.rfile.read(length)
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON request body must be an object")
        return data

    def _serve_ui_file(self, rel_name: str) -> None:
        ui_root = UI_DIR.resolve()
        candidate = (ui_root / rel_name).resolve()
        if not candidate.is_relative_to(ui_root) or not candidate.is_file():
            self._send_error_json(HTTPStatus.NOT_FOUND, "UI asset not found")
            return
        mime, _ = mimetypes.guess_type(str(candidate))
        if candidate.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif candidate.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif candidate.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        else:
            ctype = mime or "application/octet-stream"
        self._send_bytes(HTTPStatus.OK, candidate.read_bytes(), ctype)

    def _build_overview_payload(self) -> dict[str, Any]:
        cfg = self.server.cfg
        snap = load_snapshot(cfg)
        projects_raw = snap.get("projects") or {}
        ranked = rank_portfolio_projects(snap, db_path=cfg.db_path, weights=cfg.priority_weights)
        for item in ranked:
            meta = projects_raw.get(item["key"]) or {}
            item["tagline"] = meta.get("tagline") or ""
            item["summary"] = meta.get("summary") or meta.get("tagline") or ""
            item["loc"] = int(meta.get("loc") or 0)
            item["primary_language"] = meta.get("primary_language") or meta.get("cluster") or "Mixed"
            item["has_ci"] = bool(meta.get("has_ci", False))
            item["has_speckit"] = bool(meta.get("has_speckit", False))

        tasks_res = list_tasks(cfg.tasks_path, wip_limit=cfg.wip_limit, default_owner=cfg.operator_name)
        u_stats = uks_stats(cfg.db_path)
        m_stats = memory_stats(cfg.db_path)
        e_status = engine_status(cfg)

        return {
            "ok": True,
            "version": __version__,
            "workspace": {
                "name": cfg.workspace_name,
                "operator": cfg.operator_name,
                "wip_limit": cfg.wip_limit,
                "demo_mode": cfg.demo_mode,
            },
            "projects": ranked,
            "tasks": tasks_res["tasks"],
            "task_metrics": tasks_res["metrics"],
            "uks": u_stats,
            "memory": {
                "approved_lessons": m_stats["approved_lessons"],
                "pending_lessons": m_stats["pending_lessons"],
                "recorded_briefings": m_stats["recorded_briefings"],
                "lora_ready": m_stats["lora_ready"],
                "lora_min_recommended": m_stats["lora_min_recommended"],
            },
            "engines": e_status,
            "council": _load_council_roster(),
        }

    def do_GET(self) -> None:
        if not self._is_valid_loopback_host_header():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Refused non-loopback Host header")
            return

        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        cfg = self.server.cfg

        try:
            if path == "/favicon.ico":
                self._send_bytes(HTTPStatus.OK, _FAVICON_SVG, "image/svg+xml")
                return
            if path in {"/", "/control", "/control/"}:
                self._serve_ui_file("index.html")
                return
            if path in {"/overview", "/overview/"}:
                self._serve_ui_file("overview.html")
                return
            if path.startswith("/assets/"):
                self._serve_ui_file(path[len("/assets/") :])
                return

            if path == "/api/health":
                st = engine_status(cfg)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "version": __version__,
                        "workspace": cfg.workspace_name,
                        "demo_mode": cfg.demo_mode,
                        "active_tier": st["active_tier"],
                    },
                )
                return

            if path == "/api/overview":
                self._send_json(HTTPStatus.OK, self._build_overview_payload())
                return

            if path == "/api/tasks":
                res = list_tasks(
                    cfg.tasks_path,
                    status=(qs.get("status") or [None])[0],
                    project=(qs.get("project") or [None])[0],
                    quadrant=(qs.get("quadrant") or [None])[0],
                    wip_limit=cfg.wip_limit,
                    default_owner=cfg.operator_name,
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/uks":
                snap = load_snapshot(cfg)
                gates_by_proj: dict[str, Any] = {}
                for key in (snap.get("projects") or {}):
                    gates_by_proj[key] = effective_gates(cfg.db_path, f"project:{key}")
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "stats": uks_stats(cfg.db_path),
                        "pending_proposals": list_proposals(cfg.db_path, status="pending"),
                        "project_gates": gates_by_proj,
                    },
                )
                return

            if path == "/api/uks/query":
                node_id = (qs.get("node_id") or [""])[0].strip()
                if not node_id:
                    self._send_error_json(HTTPStatus.BAD_REQUEST, "Query parameter 'node_id' is required")
                    return
                raw_hops = (qs.get("max_hops") or ["2"])[0]
                hops = int(raw_hops) if raw_hops.isdigit() else 2
                relation = (qs.get("relation") or [None])[0]
                res = query_graph(cfg.db_path, node_id, max_hops=hops, relation=relation)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/memory":
                stats = memory_stats(cfg.db_path)
                pending = list_pending_lessons(cfg.db_path)
                self._send_json(HTTPStatus.OK, {"ok": True, **stats, "pending_items": pending})
                return

            if path == "/api/memory/search":
                q = (qs.get("q") or [""])[0]
                proj = (qs.get("project") or [None])[0]
                raw_lim = (qs.get("limit") or ["8"])[0]
                lim = int(raw_lim) if raw_lim.isdigit() else 8
                hits = search_lessons(cfg.db_path, q, project=proj, limit=lim)
                self._send_json(HTTPStatus.OK, {"ok": True, "query": q, "matches": hits})
                return

            if path == "/api/memory/export":
                exp = export_training_jsonl(cfg.db_path)
                if (qs.get("download") or ["0"])[0] == "1":
                    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
                    self._send_bytes(
                        HTTPStatus.OK,
                        exp["jsonl"].encode("utf-8"),
                        "application/x-ndjson; charset=utf-8",
                        no_store=True,
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="foliobridge_playbook_{stamp}.jsonl"'
                        },
                    )
                    return
                self._send_json(HTTPStatus.OK, {"ok": True, **exp})
                return

            if path == "/api/engines":
                self._send_json(HTTPStatus.OK, {"ok": True, **engine_status(cfg)})
                return

            if path == "/api/preflight":
                proj = (qs.get("project") or [None])[0]
                self._send_json(HTTPStatus.OK, run_workspace_preflight(cfg, project=proj))
                return

            if path == "/api/hardware":
                refresh = (qs.get("refresh") or ["0"])[0] == "1"
                prof = self.server.get_hardware_profile(refresh=refresh)
                self._send_json(HTTPStatus.OK, {"ok": True, "profile": prof})
                return

            if path == "/api/report/html":
                html_doc = generate_project_status_report_html(cfg)
                headers: dict[str, str] = {}
                if (qs.get("download") or ["0"])[0] == "1":
                    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
                    headers["Content-Disposition"] = (
                        f'attachment; filename="FolioBridge_Project_Report_{stamp}.html"'
                    )
                self._send_bytes(
                    HTTPStatus.OK,
                    html_doc.encode("utf-8"),
                    "text/html; charset=utf-8",
                    csp=_REPORT_CSP,
                    no_store=True,
                    extra_headers=headers,
                )
                return

            self._send_error_json(HTTPStatus.NOT_FOUND, f"Not found: {path}")
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
        except KeyError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))

    def _stream_sse_chat(self, body: dict[str, Any]) -> None:
        cfg = self.server.cfg
        msg = str(body.get("message") or "").strip()
        agent = str(body.get("agent") or "meridian").strip().lower()
        mode = str(body.get("mode") or "auto").strip().lower()
        model = str(body.get("model") or "").strip() or None
        project = str(body.get("project") or "").strip() or None
        if not msg:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Chat 'message' is required")
            return
        if agent not in COUNCIL_AGENTS:
            self._send_error_json(HTTPStatus.BAD_REQUEST, f"Unsupported council agent {agent!r}")
            return
        if mode not in VALID_MODES:
            self._send_error_json(HTTPStatus.BAD_REQUEST, f"Unsupported mode {mode!r}")
            return

        # Validate DLP up-front before committing SSE 200 headers
        stream_gen = stream_meridian_chat(
            cfg,
            msg,
            agent=agent,
            mode=mode,
            model=model,
            project=project,
        )
        first_event = next(stream_gen)

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self._apply_security_headers(no_store=True)
        self.end_headers()

        def _write_ev(ev: dict[str, Any]) -> None:
            frame = f"event: {ev['event']}\ndata: {json.dumps(ev['data'], ensure_ascii=False)}\n\n"
            self.wfile.write(frame.encode("utf-8"))
            self.wfile.flush()

        try:
            _write_ev(first_event)
            for ev in stream_gen:
                _write_ev(ev)
        except (BrokenPipeError, ConnectionResetError):
            return

    def do_POST(self) -> None:
        if not self._is_valid_mutation_origin():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Refused cross-origin or non-loopback POST request")
            return

        path = urllib.parse.urlparse(self.path).path
        cfg = self.server.cfg

        try:
            body = self._read_json_body()

            if path == "/api/tasks":
                res = create_task(
                    cfg.tasks_path,
                    body,
                    wip_limit=cfg.wip_limit,
                    default_owner=cfg.operator_name,
                )
                self._send_json(HTTPStatus.CREATED, {"ok": True, **res})
                return

            if path == "/api/meridian/chat":
                req_agent = str(body.get("agent") or "meridian").strip().lower()
                if req_agent not in COUNCIL_AGENTS:
                    self._send_error_json(HTTPStatus.BAD_REQUEST, f"Unsupported council agent {req_agent!r}")
                    return
                res = meridian_chat(
                    cfg,
                    str(body.get("message") or ""),
                    agent=req_agent,
                    mode=str(body.get("mode") or "auto"),
                    model=str(body.get("model") or "").strip() or None,
                    project=str(body.get("project") or "").strip() or None,
                    save_briefing=bool(body.get("save_briefing", False)),
                )
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/meridian/stream":
                self._stream_sse_chat(body)
                return

            if path == "/api/uks/propose":
                res = propose_link(
                    cfg.db_path,
                    proposed_by=str(body.get("proposed_by") or "ui:operator"),
                    source_id=str(body.get("source_id") or ""),
                    target_id=str(body.get("target_id") or ""),
                    relation=str(body.get("relation") or ""),
                    rationale=str(body.get("rationale") or ""),
                )
                self._send_json(HTTPStatus.CREATED, {"ok": True, "proposal": res})
                return

            if path.startswith("/api/uks/proposals/") and (
                path.endswith("/approve") or path.endswith("/reject")
            ):
                parts = [p for p in path.split("/") if p]
                if len(parts) != 5 or not parts[3].isdigit():
                    self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid UKS proposal ID")
                    return
                pid = int(parts[3])
                approve = parts[4] == "approve"
                res = resolve_proposal(cfg.db_path, pid, approve=approve)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            if path == "/api/memory/lessons":
                rec = record_lesson(
                    cfg.db_path,
                    guidance=str(body.get("guidance") or ""),
                    prompt_context=str(body.get("prompt_context") or ""),
                    project=str(body.get("project") or ""),
                    category=str(body.get("category") or "prosperity"),
                    outcome=str(body.get("outcome") or ""),
                    tags=body.get("tags") or "",
                    agent="operator",
                    approved=True,
                )
                self._send_json(HTTPStatus.CREATED, {"ok": True, "lesson": rec})
                return

            if path.startswith("/api/memory/pending/") and (
                path.endswith("/approve") or path.endswith("/reject")
            ):
                parts = [p for p in path.split("/") if p]
                if len(parts) != 5 or not parts[3].isdigit():
                    self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid pending lesson ID")
                    return
                lid = int(parts[3])
                approve = parts[4] == "approve"
                res = resolve_pending_lesson(cfg.db_path, lid, approve=approve)
                self._send_json(HTTPStatus.OK, {"ok": True, **res})
                return

            self._send_error_json(HTTPStatus.NOT_FOUND, f"Not found: {path}")
        except OverflowError as exc:
            self._send_error_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, str(exc))
        except PermissionError as exc:
            self._send_error_json(HTTPStatus.CONFLICT, str(exc))
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
        except KeyError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))

    def do_PATCH(self) -> None:
        if not self._is_valid_mutation_origin():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Refused cross-origin or non-loopback PATCH request")
            return

        path = urllib.parse.urlparse(self.path).path
        cfg = self.server.cfg
        if not path.startswith("/api/tasks/"):
            self._send_error_json(HTTPStatus.NOT_FOUND, f"Not found: {path}")
            return

        task_id = urllib.parse.unquote(path[len("/api/tasks/") :]).strip("/")
        if not task_id or "/" in task_id:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid task ID")
            return
        try:
            body = self._read_json_body()
            res = update_task(
                cfg.tasks_path,
                task_id,
                body,
                wip_limit=cfg.wip_limit,
                default_owner=cfg.operator_name,
            )
            # Keep Zero-VRAM UKS verified outcomes in parity with MCP folio_log_exit_evidence
            evidence = str(body.get("evidence") or "").strip()
            if evidence and len(evidence) >= 3:
                t_node = f"task:{task_id}"
                m_node = f"milestone:verified-{task_id}"
                upsert_node(
                    cfg.db_path,
                    node_id=t_node,
                    node_type="task",
                    label=res["task"]["title"],
                    attributes={"status": res["task"]["status"], "has_evidence": True},
                    source="verifier:ui_evidence",
                )
                upsert_node(
                    cfg.db_path,
                    node_id=m_node,
                    node_type="milestone",
                    label=f"Verified exit evidence for {task_id}",
                    attributes={"evidence": evidence},
                    source="verifier:ui_evidence",
                )
                upsert_edge(
                    cfg.db_path,
                    source_id=t_node,
                    target_id=m_node,
                    relation="caused_outcome",
                    evidence=evidence,
                    source="verifier:ui_evidence",
                )
                task_proj = str(res["task"].get("project") or "").strip()
                if task_proj:
                    proj_nid = task_proj if ":" in task_proj else f"project:{task_proj}"
                    if query_graph(cfg.db_path, proj_nid, max_hops=1).get("found"):
                        upsert_edge(
                            cfg.db_path,
                            source_id=t_node,
                            target_id=proj_nid,
                            relation="part_of",
                            evidence=f"Verified task belongs to {task_proj}",
                            source="verifier:ui_evidence",
                        )
                res["uks_outcome_recorded"] = m_node
            self._send_json(HTTPStatus.OK, {"ok": True, **res})
        except OverflowError as exc:
            self._send_error_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, str(exc))
        except PermissionError as exc:
            self._send_error_json(HTTPStatus.CONFLICT, str(exc))
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
        except KeyError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))

    def do_DELETE(self) -> None:
        if not self._is_valid_mutation_origin():
            self._send_error_json(HTTPStatus.FORBIDDEN, "Refused cross-origin or non-loopback DELETE request")
            return

        path = urllib.parse.urlparse(self.path).path
        cfg = self.server.cfg
        if not path.startswith("/api/tasks/"):
            self._send_error_json(HTTPStatus.NOT_FOUND, f"Not found: {path}")
            return

        task_id = urllib.parse.unquote(path[len("/api/tasks/") :]).strip("/")
        if not task_id or "/" in task_id:
            self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid task ID")
            return
        try:
            res = delete_task(
                cfg.tasks_path,
                task_id,
                wip_limit=cfg.wip_limit,
                default_owner=cfg.operator_name,
            )
            self._send_json(HTTPStatus.OK, {"ok": True, **res})
        except KeyError as exc:
            self._send_error_json(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))


def create_server(
    cfg: WorkspaceConfig,
    *,
    host: str = "127.0.0.1",
    port: int | None = None,
) -> FolioBridgeHTTPServer:
    """Instantiate a loopback-hardened FolioBridge Dual-Surface HTTP/SSE server."""
    safe_host = validate_loopback_host(host)
    bind_port = cfg.web_port if port is None else int(port)
    return FolioBridgeHTTPServer((safe_host, bind_port), cfg)
