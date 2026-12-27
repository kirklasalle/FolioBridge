"""Property, safety, performance, and CLI tests for Zero-VRAM UKS and 5-Factor Priority Scorer."""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from foliobridge import priority, uks
from foliobridge.cli import main as cli_main
from foliobridge.scanner import init_demo_workspace


def test_uks_anti_poisoning_and_proposal_lifecycle(tmp_path: Path) -> None:
    db = tmp_path / "foliobridge.db"
    uks.init_uks_db(db)

    # Direct writes from LLMs or MCP agents MUST fail closed
    with pytest.raises(PermissionError, match="Anti-poisoning"):
        uks.upsert_node(db, node_id="project:X", node_type="project", label="X", source="llm:meridian")
    with pytest.raises(PermissionError, match="Anti-poisoning"):
        uks.upsert_node(db, node_id="project:X", node_type="project", label="X", source="mcp:cursor")

    # Verifier/operator writes succeed
    uks.upsert_node(db, node_id="project:A", node_type="project", label="Alpha", source="verifier:scanner")
    uks.upsert_node(db, node_id="project:B", node_type="project", label="Beta", source="verifier:scanner")

    with pytest.raises(PermissionError, match="Anti-poisoning"):
        uks.upsert_edge(db, source_id="project:A", target_id="project:B", relation="depends_on", source="meridian")

    # LLM/MCP proposals stay quarantined in uks_proposals until operator approves
    prop = uks.propose_link(
        db,
        proposed_by="mcp:claude-code",
        source_id="project:A",
        target_id="project:B",
        relation="depends_on",
        rationale="Alpha imports Beta SDK",
    )
    assert prop["status"] == "pending"
    assert uks.uks_stats(db)["edges"] == 0
    assert uks.uks_stats(db)["pending_proposals"] == 1

    # Approve promotes cleanly into active uks_edges
    resolved = uks.resolve_proposal(db, prop["proposal_id"], approve=True, resolved_by="operator")
    assert resolved["proposal"]["status"] == "approved"
    assert resolved["applied"]["relation"] == "depends_on"
    assert uks.uks_stats(db)["edges"] == 1
    assert uks.uks_stats(db)["pending_proposals"] == 0

    # Rejecting a second proposal leaves active graph untouched
    prop2 = uks.propose_node(
        db,
        proposed_by="llm:meridian",
        node_id="project:Hallucinated",
        node_type="project",
        label="Fake",
    )
    rej = uks.resolve_proposal(db, prop2["proposal_id"], approve=False, resolved_by="operator")
    assert rej["proposal"]["status"] == "rejected"
    assert uks.query_graph(db, "project:Hallucinated")["found"] is False


def test_uks_monotonic_safety_gate_inheritance_beats_overrides(tmp_path: Path) -> None:
    db = tmp_path / "foliobridge.db"
    uks.upsert_node(db, node_id="class:Base", node_type="project", label="Base", source="verifier:scanner")
    uks.upsert_node(db, node_id="class:Public", node_type="project", label="Public", source="verifier:scanner")
    uks.upsert_node(db, node_id="project:MyApp", node_type="project", label="MyApp", source="verifier:scanner")
    uks.upsert_node(db, node_id="gate:ZeroSecrets", node_type="gate", label="Zero Secrets", source="verifier:scanner")
    uks.upsert_node(db, node_id="gate:AuditGO", node_type="gate", label="Periodic Audit GO", source="verifier:scanner")

    uks.upsert_edge(db, source_id="class:Public", target_id="class:Base", relation="is_a", source="verifier:scanner")
    uks.upsert_edge(db, source_id="project:MyApp", target_id="class:Public", relation="is_a", source="verifier:scanner")
    uks.upsert_edge(
        db,
        source_id="class:Base",
        target_id="gate:ZeroSecrets",
        relation="requires_gate",
        source="verifier:scanner",
    )
    uks.upsert_edge(
        db,
        source_id="class:Public",
        target_id="gate:AuditGO",
        relation="requires_gate",
        source="verifier:scanner",
    )
    # Child attempts to override an inherited monotonic safety gate -> MUST be blocked/ignored!
    uks.upsert_edge(
        db,
        source_id="project:MyApp",
        target_id="gate:ZeroSecrets",
        relation="overrides",
        source="operator",
    )

    eff = uks.effective_gates(db, "project:MyApp", max_hops=3)
    gate_ids = {g["gate_id"] for g in eff["gates"]}
    assert gate_ids == {"gate:ZeroSecrets", "gate:AuditGO"}
    assert len(eff["blocked_override_warnings"]) == 1
    assert "ZeroSecrets" in eff["blocked_override_warnings"][0]

    # Compact LLM subgraph stays within 40-100 token envelope (~<=520 chars)
    sub = uks.format_llm_subgraph(db, "project:MyApp")
    assert "Zero Secrets" in sub
    assert len(sub) <= 520


def test_uks_dlp_guard_decay_and_500_node_latency(tmp_path: Path) -> None:
    db = tmp_path / "foliobridge.db"
    uks.init_uks_db(db)

    with pytest.raises(ValueError, match="DLP"):
        uks.upsert_node(db, node_id="project:Bad", node_type="project", label="ghp_" + "A" * 36, source="operator")
    with pytest.raises(ValueError, match="DLP"):
        uks.propose_link(
            db,
            proposed_by="meridian",
            source_id="project:A",
            target_id="project:B",
            relation="blocks",
            rationale="Found in /home/alice/secret.txt",
        )

    # Confidence time-decay verification
    now = datetime.now(UTC)
    old_ts = (now - timedelta(days=90)).isoformat()
    assert uks.decayed_weight(1.0, old_ts, source="operator", half_life_days=90.0, now_utc=now) == pytest.approx(
        0.5, abs=0.01
    )
    assert uks.decayed_weight(1.0, old_ts, source="verifier:scanner", half_life_days=90.0, now_utc=now) > 0.7

    # 500-node + 750-edge synthetic graph: verify 3-hop query stays blazingly fast (< 50 ms)
    now_iso = now.isoformat(timespec="seconds")
    with sqlite3.connect(str(db)) as conn:
        conn.executemany(
            "INSERT INTO uks_nodes VALUES (?, 'project', ?, '{}', 'verifier:bench', 1.0, ?, ?)",
            [(f"project:n{i}", f"Node {i}", now_iso, now_iso) for i in range(500)],
        )
        edges = []
        for i in range(499):
            edges.append(
                (f"project:n{i}", f"project:n{i + 1}", "depends_on", 0.9, 0, "", "verifier:bench", now_iso, now_iso)
            )
        for i in range(0, 490, 2):
            edges.append(
                (f"project:n{i}", f"project:n{i + 3}", "blocks", 0.8, 0, "", "verifier:bench", now_iso, now_iso)
            )
        conn.executemany(
            "INSERT OR IGNORE INTO uks_edges "
            "(source_id, target_id, relation, weight, monotonic_safe, evidence, source, created_utc, verified_utc) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            edges,
        )
        conn.commit()

    t0 = time.perf_counter()
    q = uks.query_graph(db, "project:n0", max_hops=3, max_nodes=40)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert q["found"] is True
    assert len(q["nodes"]) >= 4
    assert elapsed_ms < 50.0, f"3-hop query too slow: {elapsed_ms:.2f} ms"


def test_five_factor_priority_uses_uks_force_multiplier_and_cli(tmp_path: Path, capsys) -> None:
    demo_dir = tmp_path / "demo_ws"
    res = init_demo_workspace(demo_dir, force=True)
    assert res["uks"]["nodes"] >= 10
    assert res["uks"]["edges"] >= 10

    snap = json.loads((demo_dir / "portfolio_snapshot.json").read_text(encoding="utf-8"))
    ranked = priority.rank_portfolio_projects(snap, db_path=demo_dir / "foliobridge.db")
    assert ranked[0]["key"] == "AtlasAPI"
    # AtlasAPI has 3 downstream dependents via UKS (OrbitSDK, BeaconDocs, and transitive PulseCLI)
    assert len(ranked[0]["uks"]["downstream_dependents"]) >= 2
    assert ranked[0]["factors"]["force_multiplier"] >= 90.0
    assert "Zero Secrets" in " ".join(ranked[0]["uks"]["effective_gates"])
    assert "Act as a Principal Engineer" in ranked[0]["suggested_prompt"]

    # CLI end-to-end checks for `priority` and `uks`
    assert cli_main(["--workspace", str(demo_dir), "priority", "--tier", "priority"]) == 0
    pri_out = json.loads(capsys.readouterr().out)
    assert pri_out["count"] >= 1
    assert pri_out["projects"][0]["key"] == "AtlasAPI"

    assert cli_main(["--workspace", str(demo_dir), "uks", "gates", "AtlasAPI"]) == 0
    gates_out = json.loads(capsys.readouterr().out)
    assert len(gates_out["gates"]) >= 4

    assert cli_main(
        [
            "--workspace",
            str(demo_dir),
            "uks",
            "propose",
            "project:SynthLab",
            "depends_on",
            "project:AtlasAPI",
            "--rationale",
            "Benchmarks read AtlasAPI metrics",
        ]
    ) == 0
    prop_out = json.loads(capsys.readouterr().out)
    pid = prop_out["proposal_id"]

    assert cli_main(["--workspace", str(demo_dir), "uks", "approve", str(pid)]) == 0
    app_out = json.loads(capsys.readouterr().out)
    assert app_out["proposal"]["status"] == "approved"

    # Audit regression CORR-M2-01: double-approving a resolved proposal raises ValueError cleanly
    with pytest.raises(ValueError, match="already"):
        uks.resolve_proposal(demo_dir / "foliobridge.db", pid, approve=True)

    # Audit regression CORR-M2-01: approving an edge to a nonexistent node rolls back & keeps proposal pending
    bad_prop = uks.propose_link(
        demo_dir / "foliobridge.db",
        proposed_by="mcp:test",
        source_id="project:AtlasAPI",
        target_id="project:DoesNotExist",
        relation="depends_on",
    )
    with pytest.raises(KeyError):
        uks.resolve_proposal(demo_dir / "foliobridge.db", bad_prop["proposal_id"], approve=True)
    pending_ids = [p["proposal_id"] for p in uks.list_proposals(demo_dir / "foliobridge.db", status="pending")]
    assert bad_prop["proposal_id"] in pending_ids

    # Audit regression CORR-M2-02: idempotent demo re-init preserves exact UKS edge count
    res_again = init_demo_workspace(demo_dir, force=False)
    assert res_again["uks"]["edges"] == uks.uks_stats(demo_dir / "foliobridge.db")["edges"]


def test_uks_blocks_intermediate_ancestor_override_on_monotonic_gate(tmp_path: Path) -> None:
    """Audit regression CORR-M2-03: intermediate class overrides cannot weaken ancestor requires_gate."""
    db = tmp_path / "foliobridge.db"
    uks.upsert_node(db, node_id="class:Root", node_type="project", label="Root", source="verifier:scanner")
    uks.upsert_node(db, node_id="class:Mid", node_type="project", label="Mid", source="verifier:scanner")
    uks.upsert_node(db, node_id="project:Leaf", node_type="project", label="Leaf", source="verifier:scanner")
    uks.upsert_node(db, node_id="gate:DLP", node_type="gate", label="Sixth-Law DLP", source="verifier:scanner")

    uks.upsert_edge(
        db, source_id="class:Root", target_id="gate:DLP", relation="requires_gate", source="verifier:scanner"
    )
    uks.upsert_edge(db, source_id="class:Mid", target_id="class:Root", relation="is_a", source="verifier:scanner")
    uks.upsert_edge(db, source_id="project:Leaf", target_id="class:Mid", relation="is_a", source="verifier:scanner")
    uks.upsert_edge(db, source_id="class:Mid", target_id="gate:DLP", relation="overrides", source="operator")

    eff = uks.effective_gates(db, "project:Leaf", max_hops=3)
    assert {g["gate_id"] for g in eff["gates"]} == {"gate:DLP"}
    assert len(eff["blocked_override_warnings"]) == 1
    assert "class:Mid" in eff["blocked_override_warnings"][0]
