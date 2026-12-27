"""Zero-VRAM Universal Knowledge Store (UKS) graph engine backed by SQLite WAL.

Core invariants:
1. Zero VRAM & zero external dependencies: runs inside the shared foliobridge.db SQLite file.
2. Anti-poisoning write gate: only deterministic verifiers (`verifier:*`) or explicit operator
   actions (`operator`) may write active nodes/edges. LLMs and MCP agents submit quarantined
   proposals into `uks_proposals`.
3. Monotonic safety inheritance: `requires_gate` edges bubble down `is_a` / `part_of` hierarchies
   and cannot be weakened or disabled by `overrides` edges at any level.
4. Atomic single-transaction writes (`resolve_proposal`, `sync_workspace_to_uks`) and Sixth-Law DLP.
"""

from __future__ import annotations

import json
import math
import sqlite3
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .dlp import assert_dlp_clean

VALID_NODE_TYPES: tuple[str, ...] = (
    "project",
    "task",
    "gate",
    "lesson",
    "resource",
    "milestone",
)

VALID_RELATIONS: tuple[str, ...] = (
    "is_a",
    "part_of",
    "depends_on",
    "blocks",
    "requires_gate",
    "caused_outcome",
    "uses_runtime",
    "overrides",
)

MONOTONIC_SAFETY_RELATIONS: frozenset[str] = frozenset({"requires_gate"})
INHERITANCE_RELATIONS: frozenset[str] = frozenset({"is_a", "part_of"})

_UKS_LOCK = threading.Lock()
_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS uks_nodes (
    node_id         TEXT PRIMARY KEY,
    node_type       TEXT NOT NULL CHECK (node_type IN (
                      'project', 'task', 'gate', 'lesson', 'resource', 'milestone'
                    )),
    label           TEXT NOT NULL,
    attributes_json TEXT NOT NULL DEFAULT '{}',
    source          TEXT NOT NULL,
    confidence      REAL NOT NULL DEFAULT 1.0 CHECK (confidence >= 0.0 AND confidence <= 1.0),
    created_utc     TEXT NOT NULL,
    verified_utc    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS uks_edges (
    edge_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id       TEXT NOT NULL REFERENCES uks_nodes(node_id) ON DELETE CASCADE,
    target_id       TEXT NOT NULL REFERENCES uks_nodes(node_id) ON DELETE CASCADE,
    relation        TEXT NOT NULL CHECK (relation IN (
                      'is_a', 'part_of', 'depends_on', 'blocks',
                      'requires_gate', 'caused_outcome', 'uses_runtime', 'overrides'
                    )),
    weight          REAL NOT NULL DEFAULT 1.0 CHECK (weight >= 0.0 AND weight <= 1.0),
    monotonic_safe  INTEGER NOT NULL DEFAULT 0,
    evidence        TEXT NOT NULL DEFAULT '',
    source          TEXT NOT NULL,
    created_utc     TEXT NOT NULL,
    verified_utc    TEXT NOT NULL,
    UNIQUE(source_id, target_id, relation)
);

CREATE INDEX IF NOT EXISTS idx_uks_edges_src ON uks_edges(source_id, relation);
CREATE INDEX IF NOT EXISTS idx_uks_edges_tgt ON uks_edges(target_id, relation);

CREATE TABLE IF NOT EXISTS uks_proposals (
    proposal_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    proposed_by     TEXT NOT NULL,
    action_type     TEXT NOT NULL CHECK (action_type IN ('upsert_node', 'upsert_edge')),
    payload_json    TEXT NOT NULL,
    rationale       TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'pending'
                      CHECK (status IN ('pending', 'approved', 'rejected')),
    created_utc     TEXT NOT NULL,
    resolved_utc    TEXT
);
"""


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
    finally:
        conn.close()


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA_SQL)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _assert_authorized_writer(source: str) -> str:
    clean = str(source or "").strip()
    if clean == "operator" or clean.startswith("verifier:"):
        return clean
    raise PermissionError(
        f"Anti-poisoning UKS guard: unauthorized direct writer {clean!r}. "
        "LLMs and external MCP agents must use propose_node()/propose_link(); "
        "only 'operator' or 'verifier:*' may mutate active UKS tables."
    )


def _validate_node_id(node_id: str) -> str:
    clean = str(node_id or "").strip()
    if not clean or len(clean) > 160:
        raise ValueError(f"Invalid UKS node_id {node_id!r}")
    assert_dlp_clean(clean)
    return clean


def init_uks_db(db_path: Path) -> None:
    """Create Zero-VRAM UKS tables and indexes inside SQLite WAL database."""
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            conn.commit()


def decayed_weight(
    weight: float,
    verified_utc: str,
    *,
    source: str = "operator",
    half_life_days: float = 90.0,
    now_utc: datetime | None = None,
) -> float:
    """Apply gentle exponential decay to unrefreshed edges; verifier edges decay more slowly."""
    clamped = max(0.0, min(1.0, float(weight)))
    if not verified_utc or half_life_days <= 0:
        return round(clamped, 4)
    try:
        ts = datetime.fromisoformat(verified_utc.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=UTC)
    except ValueError:
        return round(clamped, 4)
    ref = now_utc or datetime.now(UTC)
    age_days = max(0.0, (ref - ts).total_seconds() / 86400.0)
    effective_half_life = half_life_days * 2.0 if source.startswith("verifier:") else half_life_days
    decayed = clamped * math.pow(0.5, age_days / effective_half_life)
    return round(max(0.05, min(1.0, decayed)), 4)


def _upsert_node_conn(
    conn: sqlite3.Connection,
    *,
    node_id: str,
    node_type: str,
    label: str,
    attributes: dict[str, Any] | None = None,
    source: str = "operator",
    confidence: float = 1.0,
) -> dict[str, Any]:
    clean_source = _assert_authorized_writer(source)
    clean_id = _validate_node_id(node_id)
    clean_type = str(node_type or "").strip().lower()
    if clean_type not in VALID_NODE_TYPES:
        raise ValueError(f"Invalid UKS node_type {node_type!r}; allowed: {VALID_NODE_TYPES}")
    clean_label = str(label or "").strip()
    if not clean_label:
        raise ValueError("UKS node 'label' is required")
    conf = max(0.0, min(1.0, float(confidence)))
    attrs = attributes if isinstance(attributes, dict) else {}
    attrs_json = json.dumps(attrs, ensure_ascii=False, sort_keys=True)
    assert_dlp_clean(clean_label, attrs_json, clean_source)

    now = _now_iso()
    conn.execute(
        """
        INSERT INTO uks_nodes (
            node_id, node_type, label, attributes_json, source, confidence, created_utc, verified_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(node_id) DO UPDATE SET
            node_type = excluded.node_type,
            label = excluded.label,
            attributes_json = excluded.attributes_json,
            source = excluded.source,
            confidence = excluded.confidence,
            verified_utc = excluded.verified_utc
        """,
        (clean_id, clean_type, clean_label, attrs_json, clean_source, conf, now, now),
    )
    row = conn.execute("SELECT * FROM uks_nodes WHERE node_id = ?", (clean_id,)).fetchone()
    return _row_to_node(row)


def _upsert_edge_conn(
    conn: sqlite3.Connection,
    *,
    source_id: str,
    target_id: str,
    relation: str,
    weight: float = 1.0,
    evidence: str = "",
    source: str = "operator",
    monotonic_safe: bool | None = None,
) -> dict[str, Any]:
    clean_source = _assert_authorized_writer(source)
    src = _validate_node_id(source_id)
    tgt = _validate_node_id(target_id)
    if src == tgt:
        raise ValueError("Self-loop UKS edges are not permitted")
    rel = str(relation or "").strip().lower()
    if rel not in VALID_RELATIONS:
        raise ValueError(f"Invalid UKS relation {relation!r}; allowed: {VALID_RELATIONS}")
    clean_weight = max(0.0, min(1.0, float(weight)))
    clean_evidence = str(evidence or "").strip()
    assert_dlp_clean(clean_evidence, clean_source)

    is_monotonic = 1 if (rel in MONOTONIC_SAFETY_RELATIONS or monotonic_safe) else 0

    for nid in (src, tgt):
        exists = conn.execute("SELECT 1 FROM uks_nodes WHERE node_id = ?", (nid,)).fetchone()
        if not exists:
            raise KeyError(f"UKS node does not exist: {nid!r}")

    now = _now_iso()
    conn.execute(
        """
        INSERT INTO uks_edges (
            source_id, target_id, relation, weight, monotonic_safe,
            evidence, source, created_utc, verified_utc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id, target_id, relation) DO UPDATE SET
            weight = excluded.weight,
            monotonic_safe = MAX(uks_edges.monotonic_safe, excluded.monotonic_safe),
            evidence = excluded.evidence,
            source = excluded.source,
            verified_utc = excluded.verified_utc
        """,
        (src, tgt, rel, clean_weight, is_monotonic, clean_evidence, clean_source, now, now),
    )
    row = conn.execute(
        "SELECT * FROM uks_edges WHERE source_id = ? AND target_id = ? AND relation = ?",
        (src, tgt, rel),
    ).fetchone()
    return dict(row)


def upsert_node(
    db_path: Path,
    *,
    node_id: str,
    node_type: str,
    label: str,
    attributes: dict[str, Any] | None = None,
    source: str = "operator",
    confidence: float = 1.0,
) -> dict[str, Any]:
    """Insert or update an active UKS node (authorized writers: 'operator' or 'verifier:*')."""
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            node = _upsert_node_conn(
                conn,
                node_id=node_id,
                node_type=node_type,
                label=label,
                attributes=attributes,
                source=source,
                confidence=confidence,
            )
            conn.commit()
    return node


def upsert_edge(
    db_path: Path,
    *,
    source_id: str,
    target_id: str,
    relation: str,
    weight: float = 1.0,
    evidence: str = "",
    source: str = "operator",
    monotonic_safe: bool | None = None,
) -> dict[str, Any]:
    """Insert or update an active typed weighted UKS edge (authorized writers only)."""
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            edge = _upsert_edge_conn(
                conn,
                source_id=source_id,
                target_id=target_id,
                relation=relation,
                weight=weight,
                evidence=evidence,
                source=source,
                monotonic_safe=monotonic_safe,
            )
            conn.commit()
    return edge


def propose_node(
    db_path: Path,
    *,
    proposed_by: str,
    node_id: str,
    node_type: str,
    label: str,
    attributes: dict[str, Any] | None = None,
    rationale: str = "",
) -> dict[str, Any]:
    """Queue a quarantined UKS node proposal from an LLM or external MCP agent."""
    clean_by = str(proposed_by or "").strip()
    if not clean_by:
        raise ValueError("'proposed_by' is required")
    clean_id = _validate_node_id(node_id)
    clean_type = str(node_type or "").strip().lower()
    if clean_type not in VALID_NODE_TYPES:
        raise ValueError(f"Invalid UKS node_type {node_type!r}")
    clean_label = str(label or "").strip()
    if not clean_label:
        raise ValueError("Proposal 'label' is required")
    payload = {
        "node_id": clean_id,
        "node_type": clean_type,
        "label": clean_label,
        "attributes": attributes if isinstance(attributes, dict) else {},
    }
    payload_str = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    clean_rat = str(rationale or "").strip()
    assert_dlp_clean(clean_by, payload_str, clean_rat)

    now = _now_iso()
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            cur = conn.execute(
                """
                INSERT INTO uks_proposals (proposed_by, action_type, payload_json, rationale, status, created_utc)
                VALUES (?, 'upsert_node', ?, ?, 'pending', ?)
                """,
                (clean_by, payload_str, clean_rat, now),
            )
            pid = int(cur.lastrowid or 0)
            conn.commit()
            row = conn.execute("SELECT * FROM uks_proposals WHERE proposal_id = ?", (pid,)).fetchone()
    return _row_to_proposal(row)


def propose_link(
    db_path: Path,
    *,
    proposed_by: str,
    source_id: str,
    target_id: str,
    relation: str,
    weight: float = 0.85,
    rationale: str = "",
) -> dict[str, Any]:
    """Queue a quarantined UKS edge proposal from an LLM or external MCP agent."""
    clean_by = str(proposed_by or "").strip()
    if not clean_by:
        raise ValueError("'proposed_by' is required")
    src = _validate_node_id(source_id)
    tgt = _validate_node_id(target_id)
    if src == tgt:
        raise ValueError("Self-loop UKS proposals are not permitted")
    rel = str(relation or "").strip().lower()
    if rel not in VALID_RELATIONS:
        raise ValueError(f"Invalid UKS relation {relation!r}")
    payload = {
        "source_id": src,
        "target_id": tgt,
        "relation": rel,
        "weight": max(0.0, min(1.0, float(weight))),
    }
    payload_str = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    clean_rat = str(rationale or "").strip()
    assert_dlp_clean(clean_by, payload_str, clean_rat)

    now = _now_iso()
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            cur = conn.execute(
                """
                INSERT INTO uks_proposals (proposed_by, action_type, payload_json, rationale, status, created_utc)
                VALUES (?, 'upsert_edge', ?, ?, 'pending', ?)
                """,
                (clean_by, payload_str, clean_rat, now),
            )
            pid = int(cur.lastrowid or 0)
            conn.commit()
            row = conn.execute("SELECT * FROM uks_proposals WHERE proposal_id = ?", (pid,)).fetchone()
    return _row_to_proposal(row)


def list_proposals(db_path: Path, *, status: str = "pending") -> list[dict[str, Any]]:
    """List UKS proposals filtered by status ('pending', 'approved', 'rejected', or 'all')."""
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            if status == "all":
                rows = conn.execute("SELECT * FROM uks_proposals ORDER BY proposal_id DESC LIMIT 100").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM uks_proposals WHERE status = ? ORDER BY proposal_id DESC LIMIT 100",
                    (status,),
                ).fetchall()
    return [_row_to_proposal(r) for r in rows]


def resolve_proposal(
    db_path: Path,
    proposal_id: int,
    *,
    approve: bool,
    resolved_by: str = "operator",
) -> dict[str, Any]:
    """Atomically approve or reject a quarantined UKS proposal in one SQLite transaction."""
    clean_resolver = _assert_authorized_writer(resolved_by)
    pid = int(proposal_id)
    now = _now_iso()
    new_status = "approved" if approve else "rejected"

    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            row = conn.execute("SELECT * FROM uks_proposals WHERE proposal_id = ?", (pid,)).fetchone()
            if not row:
                raise KeyError(f"UKS proposal not found: {pid}")
            if row["status"] != "pending":
                raise ValueError(f"UKS proposal {pid} is already {row['status']!r}")
            prop = _row_to_proposal(row)

            applied: dict[str, Any] | None = None
            if approve:
                payload = prop["payload"]
                if prop["action_type"] == "upsert_node":
                    applied = _upsert_node_conn(
                        conn,
                        node_id=payload["node_id"],
                        node_type=payload["node_type"],
                        label=payload["label"],
                        attributes=payload.get("attributes"),
                        source=clean_resolver,
                    )
                elif prop["action_type"] == "upsert_edge":
                    applied = _upsert_edge_conn(
                        conn,
                        source_id=payload["source_id"],
                        target_id=payload["target_id"],
                        relation=payload["relation"],
                        weight=payload.get("weight", 0.85),
                        evidence=f"Approved proposal #{pid} from {prop['proposed_by']}: {prop['rationale']}",
                        source=clean_resolver,
                    )

            cur = conn.execute(
                "UPDATE uks_proposals SET status = ?, resolved_utc = ? WHERE proposal_id = ? AND status = 'pending'",
                (new_status, now, pid),
            )
            if cur.rowcount != 1:
                conn.rollback()
                raise ValueError(f"Concurrent resolution detected for UKS proposal {pid}")
            conn.commit()
            updated = conn.execute("SELECT * FROM uks_proposals WHERE proposal_id = ?", (pid,)).fetchone()
    return {"proposal": _row_to_proposal(updated), "applied": applied}


def _effective_gates_conn(conn: sqlite3.Connection, clean_id: str, hops_cap: int) -> dict[str, Any]:
    ancestors: dict[str, int] = {clean_id: 0}
    queue: deque[tuple[str, int]] = deque([(clean_id, 0)])
    while queue:
        cur, depth = queue.popleft()
        if depth >= hops_cap:
            continue
        rows = conn.execute(
            "SELECT target_id FROM uks_edges WHERE source_id = ? AND relation IN ('is_a', 'part_of')",
            (cur,),
        ).fetchall()
        for r in rows:
            nxt = r["target_id"]
            if nxt not in ancestors:
                ancestors[nxt] = depth + 1
                queue.append((nxt, depth + 1))

    ancestor_ids = list(ancestors.keys())
    gate_rows: list[sqlite3.Row] = []
    override_attempts: dict[str, str] = {}
    for anc_id in ancestor_ids:
        gate_rows.extend(
            conn.execute(
                """
                SELECT e.*, n.label AS gate_label, n.attributes_json AS gate_attrs
                FROM uks_edges e
                JOIN uks_nodes n ON n.node_id = e.target_id
                WHERE e.source_id = ?
                  AND e.relation = 'requires_gate'
                ORDER BY e.edge_id ASC
                """,
                (anc_id,),
            ).fetchall()
        )
        for ov in conn.execute(
            "SELECT target_id FROM uks_edges WHERE source_id = ? AND relation = 'overrides'",
            (anc_id,),
        ).fetchall():
            override_attempts.setdefault(ov["target_id"], anc_id)

    gates_by_id: dict[str, dict[str, Any]] = {}
    blocked_override_warnings: list[str] = []
    warned_pairs: set[tuple[str, str]] = set()

    for r in gate_rows:
        gid = r["target_id"]
        hop_dist = ancestors.get(r["source_id"], 0)
        entry = {
            "gate_id": gid,
            "label": r["gate_label"],
            "inherited_from": r["source_id"],
            "hop_distance": hop_dist,
            "monotonic_safe": bool(r["monotonic_safe"]),
            "weight": decayed_weight(r["weight"], r["verified_utc"], source=r["source"]),
            "evidence": r["evidence"],
            "attributes": _safe_json_loads(r["gate_attrs"]),
        }
        if gid in override_attempts and r["monotonic_safe"]:
            offender = override_attempts[gid]
            if (offender, gid) not in warned_pairs:
                warned_pairs.add((offender, gid))
                blocked_override_warnings.append(
                    f"Blocked non-compliant override attempt on monotonic safety gate {gid!r} from {offender!r}."
                )
        if gid not in gates_by_id or hop_dist < gates_by_id[gid]["hop_distance"]:
            gates_by_id[gid] = entry

    return {
        "node_id": clean_id,
        "ancestors_checked": ancestor_ids,
        "gates": list(gates_by_id.values()),
        "blocked_override_warnings": blocked_override_warnings,
    }


def effective_gates(db_path: Path, node_id: str, *, max_hops: int = 3) -> dict[str, Any]:
    """Resolve all direct and inherited monotonic `requires_gate` edges up to max_hops.

    Any `overrides` link targeting a monotonic safety gate along the inheritance chain is ignored & flagged.
    """
    clean_id = _validate_node_id(node_id)
    hops_cap = max(1, min(int(max_hops), 5))
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            return _effective_gates_conn(conn, clean_id, hops_cap)


def critical_path_blockers(db_path: Path, node_id: str, *, max_hops: int = 3) -> dict[str, Any]:
    """Find downstream nodes that depend on or are blocked by node_id (Force Multiplier signal)."""
    clean_id = _validate_node_id(node_id)
    hops_cap = max(1, min(int(max_hops), 4))

    dependents: dict[str, int] = {}
    upstream_blockers: list[str] = []
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            visited = {clean_id}
            queue: deque[tuple[str, int]] = deque([(clean_id, 0)])
            while queue:
                cur, depth = queue.popleft()
                if depth >= hops_cap:
                    continue
                down_rows = conn.execute(
                    """
                    SELECT target_id AS dep_id FROM uks_edges WHERE source_id = ? AND relation = 'blocks'
                    UNION
                    SELECT source_id AS dep_id FROM uks_edges WHERE target_id = ? AND relation = 'depends_on'
                    """,
                    (cur, cur),
                ).fetchall()
                for r in down_rows:
                    dep = r["dep_id"]
                    if dep not in visited:
                        visited.add(dep)
                        dependents[dep] = depth + 1
                        queue.append((dep, depth + 1))

            up_rows = conn.execute(
                """
                SELECT target_id AS blk_id FROM uks_edges WHERE source_id = ? AND relation = 'depends_on'
                UNION
                SELECT source_id AS blk_id FROM uks_edges WHERE target_id = ? AND relation = 'blocks'
                """,
                (clean_id, clean_id),
            ).fetchall()
            upstream_blockers = sorted({r["blk_id"] for r in up_rows if r["blk_id"] != clean_id})

    return {
        "node_id": clean_id,
        "downstream_dependents": sorted(dependents.keys()),
        "downstream_count": len(dependents),
        "upstream_blockers": upstream_blockers,
        "upstream_count": len(upstream_blockers),
    }


def query_graph(
    db_path: Path,
    node_id: str,
    *,
    max_hops: int = 2,
    relation: str | None = None,
    max_nodes: int = 40,
) -> dict[str, Any]:
    """Perform a fast, cycle-safe BFS traversal from node_id up to max_hops in one SQLite connection."""
    t0 = time.perf_counter()
    clean_id = _validate_node_id(node_id)
    hops_cap = max(1, min(int(max_hops), 3))
    node_cap = max(1, min(int(max_nodes), 200))
    rel_filter = str(relation).strip().lower() if relation else None
    if rel_filter and rel_filter not in VALID_RELATIONS:
        raise ValueError(f"Invalid relation filter {relation!r}")

    visited_nodes: dict[str, dict[str, Any]] = {}
    collected_edges: list[dict[str, Any]] = []
    seen_edge_ids: set[int] = set()

    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            root_row = conn.execute("SELECT * FROM uks_nodes WHERE node_id = ?", (clean_id,)).fetchone()
            if not root_row:
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
                return {
                    "found": False,
                    "node_id": clean_id,
                    "nodes": [],
                    "edges": [],
                    "effective_gates": [],
                    "blocked_override_warnings": [],
                    "elapsed_ms": elapsed_ms,
                }
            visited_nodes[clean_id] = _row_to_node(root_row)
            queue: deque[tuple[str, int]] = deque([(clean_id, 0)])

            while queue and len(visited_nodes) < node_cap:
                cur, depth = queue.popleft()
                if depth >= hops_cap:
                    continue
                if rel_filter:
                    edge_rows = conn.execute(
                        """
                        SELECT * FROM uks_edges
                        WHERE (source_id = ? OR target_id = ?) AND relation = ?
                        ORDER BY weight DESC, edge_id ASC
                        """,
                        (cur, cur, rel_filter),
                    ).fetchall()
                else:
                    edge_rows = conn.execute(
                        """
                        SELECT * FROM uks_edges
                        WHERE source_id = ? OR target_id = ?
                        ORDER BY weight DESC, edge_id ASC
                        """,
                        (cur, cur),
                    ).fetchall()

                for er in edge_rows:
                    eid = int(er["edge_id"])
                    if eid not in seen_edge_ids:
                        seen_edge_ids.add(eid)
                        e_dict = dict(er)
                        e_dict["effective_weight"] = decayed_weight(
                            er["weight"], er["verified_utc"], source=er["source"]
                        )
                        collected_edges.append(e_dict)
                    neighbor = er["target_id"] if er["source_id"] == cur else er["source_id"]
                    if neighbor not in visited_nodes and len(visited_nodes) < node_cap:
                        nrow = conn.execute("SELECT * FROM uks_nodes WHERE node_id = ?", (neighbor,)).fetchone()
                        if nrow:
                            visited_nodes[neighbor] = _row_to_node(nrow)
                            queue.append((neighbor, depth + 1))

            gates_res = _effective_gates_conn(conn, clean_id, hops_cap)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return {
        "found": True,
        "node_id": clean_id,
        "nodes": list(visited_nodes.values()),
        "edges": collected_edges,
        "effective_gates": gates_res["gates"],
        "blocked_override_warnings": gates_res["blocked_override_warnings"],
        "elapsed_ms": elapsed_ms,
    }


def format_llm_subgraph(db_path: Path, node_id: str, *, max_hops: int = 2, max_chars: int = 520) -> str:
    """Compile a compact 40-100 token verified UKS summary block for LLM prompt grounding."""
    res = query_graph(db_path, node_id, max_hops=max_hops, max_nodes=12)
    if not res["found"]:
        return ""
    lines: list[str] = [f"Node: {node_id}"]
    if res["effective_gates"]:
        g_labels = ", ".join(g["label"] for g in res["effective_gates"][:6])
        lines.append(f"Inherited Safety Gates (non-overridable): {g_labels}")
    for edge in res["edges"][:8]:
        lines.append(
            f"- {edge['source_id']} --{edge['relation']}--> {edge['target_id']} (w={edge['effective_weight']})"
        )
    return "\n".join(lines)[:max_chars]


def _stats_conn(conn: sqlite3.Connection) -> dict[str, Any]:
    nodes = int(conn.execute("SELECT COUNT(*) FROM uks_nodes").fetchone()[0])
    edges = int(conn.execute("SELECT COUNT(*) FROM uks_edges").fetchone()[0])
    pending = int(conn.execute("SELECT COUNT(*) FROM uks_proposals WHERE status = 'pending'").fetchone()[0])
    by_type = {
        r["node_type"]: int(r["cnt"])
        for r in conn.execute("SELECT node_type, COUNT(*) AS cnt FROM uks_nodes GROUP BY node_type").fetchall()
    }
    by_rel = {
        r["relation"]: int(r["cnt"])
        for r in conn.execute("SELECT relation, COUNT(*) AS cnt FROM uks_edges GROUP BY relation").fetchall()
    }
    return {
        "nodes": nodes,
        "edges": edges,
        "pending_proposals": pending,
        "nodes_by_type": by_type,
        "edges_by_relation": by_rel,
    }


def uks_stats(db_path: Path) -> dict[str, Any]:
    """Return node, edge, and pending proposal counts for the UKS graph."""
    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            return _stats_conn(conn)


def sync_workspace_to_uks(
    db_path: Path,
    *,
    snapshot: dict[str, Any] | None = None,
    tasks: list[dict[str, Any]] | None = None,
    host_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Atomically sync verified workspace state into Zero-VRAM UKS in a single SQLite transaction."""
    projects = (snapshot or {}).get("projects") or {}
    project_count = 0
    task_count = 0

    with _UKS_LOCK:
        with _connect(db_path) as conn:
            _ensure_schema(conn)
            # 1. Core taxonomy & non-overridable safety gates
            _upsert_node_conn(
                conn,
                node_id="class:SoftwareProject",
                node_type="project",
                label="Software Project",
                source="verifier:scanner",
            )
            _upsert_node_conn(
                conn,
                node_id="class:PublicReleaseProject",
                node_type="project",
                label="Public Release Project",
                source="verifier:scanner",
            )
            _upsert_node_conn(
                conn,
                node_id="gate:ZeroSecretsDLP",
                node_type="gate",
                label="Sixth-Law DLP Zero Secrets & User Paths",
                attributes={"severity": "CRITICAL"},
                source="verifier:scanner",
            )
            _upsert_node_conn(
                conn,
                node_id="gate:AutomatedTests",
                node_type="gate",
                label="Automated Test Coverage Verified",
                attributes={"severity": "HIGH"},
                source="verifier:scanner",
            )
            _upsert_node_conn(
                conn,
                node_id="gate:ZeroSecurityAlerts",
                node_type="gate",
                label="Zero Open Security Alerts Before Tag",
                attributes={"severity": "CRITICAL"},
                source="verifier:scanner",
            )
            _upsert_node_conn(
                conn,
                node_id="gate:PeriodicAuditGO",
                node_type="gate",
                label="Periodic Audit Verdict GO (Begin -> Build -> Audit -> Repeat)",
                attributes={"severity": "HIGH"},
                source="verifier:scanner",
            )

            for src, tgt, rel in (
                ("class:PublicReleaseProject", "class:SoftwareProject", "is_a"),
                ("class:SoftwareProject", "gate:ZeroSecretsDLP", "requires_gate"),
                ("class:SoftwareProject", "gate:AutomatedTests", "requires_gate"),
                ("class:PublicReleaseProject", "gate:ZeroSecurityAlerts", "requires_gate"),
                ("class:PublicReleaseProject", "gate:PeriodicAuditGO", "requires_gate"),
            ):
                _upsert_edge_conn(conn, source_id=src, target_id=tgt, relation=rel, source="verifier:scanner")

            # 2. Sync discovered projects
            known_project_nodes: set[str] = set()
            for key, p in projects.items():
                if not isinstance(p, dict):
                    continue
                p_node = f"project:{key}"
                known_project_nodes.add(p_node)
                scores = p.get("scores") or {}
                _upsert_node_conn(
                    conn,
                    node_id=p_node,
                    node_type="project",
                    label=str(p.get("name") or key),
                    attributes={
                        "status": p.get("status", ""),
                        "primary_language": p.get("primary_language", ""),
                        "loc": int(p.get("loc") or 0),
                        "tests": int(p.get("tests") or 0),
                        "security_alerts": int(p.get("security_alerts") or 0),
                        "pm_health": scores.get("pm_health"),
                        "market_readiness": scores.get("market_readiness"),
                        "has_speckit": bool(p.get("has_speckit", False)),
                    },
                    source="verifier:scanner",
                )
                parent_cls = (
                    "class:PublicReleaseProject"
                    if (p.get("github_repo") or "release" in str(p.get("status", "")).lower())
                    else "class:SoftwareProject"
                )
                _upsert_edge_conn(
                    conn,
                    source_id=p_node,
                    target_id=parent_cls,
                    relation="is_a",
                    source="verifier:scanner",
                )
                project_count += 1

            # 3. Sync tasks linked to projects
            for t in tasks or []:
                if not isinstance(t, dict) or not t.get("id"):
                    continue
                t_node = f"task:{t['id']}"
                _upsert_node_conn(
                    conn,
                    node_id=t_node,
                    node_type="task",
                    label=str(t.get("title") or t["id"]),
                    attributes={
                        "status": t.get("status", "queued"),
                        "quadrant": t.get("quadrant", ""),
                        "has_evidence": bool(t.get("evidence")),
                    },
                    source="verifier:tasks",
                )
                proj = str(t.get("project") or "").strip()
                if proj and f"project:{proj}" in known_project_nodes:
                    _upsert_edge_conn(
                        conn,
                        source_id=t_node,
                        target_id=f"project:{proj}",
                        relation="part_of",
                        source="verifier:tasks",
                    )
                task_count += 1

            # 4. Optional host silicon resource node
            if isinstance(host_profile, dict):
                adv = host_profile.get("compute_advisory") or {}
                g_env = adv.get("local_gpu_envelope") or {}
                llm_rec = adv.get("local_llm_recommendation") or {}
                _upsert_node_conn(
                    conn,
                    node_id="resource:host_silicon",
                    node_type="resource",
                    label=str(g_env.get("primary_gpu") or "CPU-Only Host"),
                    attributes={
                        "vram_safe_active_mib": g_env.get("vram_safe_active_mib"),
                        "llm_tier": llm_rec.get("tier"),
                        "recommended_params": llm_rec.get("recommended_params"),
                    },
                    source="verifier:probe",
                )

            conn.commit()
            stats = _stats_conn(conn)

    stats["synced_projects"] = project_count
    stats["synced_tasks"] = task_count
    return stats


def _safe_json_loads(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _row_to_node(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "node_id": row["node_id"],
        "node_type": row["node_type"],
        "label": row["label"],
        "attributes": _safe_json_loads(row["attributes_json"]),
        "source": row["source"],
        "confidence": float(row["confidence"]),
        "created_utc": row["created_utc"],
        "verified_utc": row["verified_utc"],
    }


def _row_to_proposal(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "proposal_id": int(row["proposal_id"]),
        "proposed_by": row["proposed_by"],
        "action_type": row["action_type"],
        "payload": _safe_json_loads(row["payload_json"]),
        "rationale": row["rationale"],
        "status": row["status"],
        "created_utc": row["created_utc"],
        "resolved_utc": row["resolved_utc"],
    }
