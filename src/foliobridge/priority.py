"""Transparent 5-factor portfolio priority scorer with UKS critical-path force multipliers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .dlp import redact_user_home
from .uks import critical_path_blockers, effective_gates

DEFAULT_WEIGHTS: dict[str, float] = {
    "impact": 0.30,
    "finish_proximity": 0.25,
    "force_multiplier": 0.20,
    "health": 0.15,
    "risk_penalty": 0.10,
}


def _normalize_weights(custom: dict[str, float] | None) -> dict[str, float]:
    merged = dict(DEFAULT_WEIGHTS)
    if isinstance(custom, dict):
        for k in DEFAULT_WEIGHTS:
            if k in custom and isinstance(custom[k], (int, float)) and custom[k] >= 0:
                merged[k] = float(custom[k])
    total = sum(merged.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {k: v / total for k, v in merged.items()}


def _compute_finish_proximity(project: dict[str, Any]) -> float:
    status = str(project.get("status") or "").lower()
    if any(tok in status for tok in ("consolidated", "integrated", "archived", "merged")):
        return 10.0
    score = 45.0
    if any(tok in status for tok in ("production", "shipped", "release-ready", "candidate")):
        score = 92.0
    elif any(tok in status for tok in ("beta", "pre-release", "flagship")):
        score = 82.0
    elif any(tok in status for tok in ("active", "operational")):
        score = 68.0
    elif any(tok in status for tok in ("r&d", "prototype", "scaffold", "blueprint")):
        score = 38.0

    tests = int(project.get("tests") or 0)
    if tests >= 40:
        score += 6.0
    elif tests >= 10:
        score += 3.0
    if project.get("has_ci"):
        score += 2.0
    if project.get("has_speckit"):
        score += 2.0
    return min(100.0, score)


def _classify_tier(project: dict[str, Any], total_score: float) -> str:
    status = str(project.get("status") or "").lower()
    if status.startswith(("consolidated", "integrated", "merged", "archived")):
        return "merged"
    if total_score >= 76.0:
        return "priority"
    if total_score >= 60.0:
        return "core"
    return "rd"


def _build_handoff_prompt(
    name: str,
    status: str,
    health: float,
    tests: int,
    alerts: int,
    steps: list[str],
    gates: list[str],
) -> str:
    step_lines = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps[:3]))
    gate_line = f"Inherited UKS Release Gates (non-overridable): {', '.join(gates)}." if gates else ""
    parts = [
        f'Act as a Principal Engineer working on "{name}" ({status}).',
        f"Verified snapshot: Health {health:.0f}/100 | Tests: {tests} | Open Security Alerts: {alerts}.",
    ]
    if gate_line:
        parts.append(gate_line)
    parts.append("Execute these next steps in order:")
    parts.append(step_lines)
    parts.append(
        "Start with Step 1: inspect the repo, propose a crisp step-by-step plan, implement safely with automated "
        "tests, confirm zero secret/path leaks, and summarize changes plus our next move."
    )
    return redact_user_home("\n".join(parts))


def rank_portfolio_projects(
    snapshot: dict[str, Any],
    *,
    db_path: Path | None = None,
    weights: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Score and rank every project transparently using 5 factors + UKS critical-path telemetry."""
    w = _normalize_weights(weights)
    projects = (snapshot or {}).get("projects") or {}
    ranked: list[dict[str, Any]] = []

    for key, proj in projects.items():
        if not isinstance(proj, dict):
            continue
        name = str(proj.get("name") or key)
        scores = proj.get("scores") or {}
        health = float(scores.get("pm_health") if scores.get("pm_health") is not None else 70.0)
        impact = float(scores.get("market_readiness") if scores.get("market_readiness") is not None else health)
        finish_prox = _compute_finish_proximity(proj)
        tests = int(proj.get("tests") or 0)
        alerts = int(proj.get("security_alerts") or 0)

        downstream_deps: list[str] = []
        upstream_blockers: list[str] = []
        gate_labels: list[str] = []
        if db_path is not None and db_path.exists():
            p_node = f"project:{key}"
            cp = critical_path_blockers(db_path, p_node)
            downstream_deps = cp["downstream_dependents"]
            upstream_blockers = cp["upstream_blockers"]
            g_res = effective_gates(db_path, p_node)
            gate_labels = [g["label"] for g in g_res["gates"]]

        # Force multiplier scales cleanly with real UKS downstream dependents (base 40 -> up to 100)
        force_mult = min(100.0, 40.0 + len(downstream_deps) * 25.0)
        # Risk/blocker posture: higher score when clean; open alerts or upstream blockers apply clear pressure
        cleanliness_score = max(0.0, 100.0 - alerts * 22.0 - len(upstream_blockers) * 10.0)

        weighted_score = round(
            w["impact"] * impact
            + w["finish_proximity"] * finish_prox
            + w["force_multiplier"] * force_mult
            + w["health"] * health
            + w["risk_penalty"] * cleanliness_score,
            2,
        )

        tier = _classify_tier(proj, weighted_score)
        if tier == "merged":
            weighted_score = round(min(weighted_score, 39.9), 2)

        steps = list(proj.get("pm_recommendations") or [])
        if alerts > 0 and not any("security" in s.lower() or "alert" in s.lower() for s in steps):
            steps.insert(0, f"Resolve {alerts} open security alert(s) before release.")
        if not steps:
            steps.append(f"Run automated tests and periodic audit gate for {name}.")

        reasons: list[str] = []
        if finish_prox >= 80:
            reasons.append(f"Near finish line ({finish_prox:.0f}/100 proximity)")
        if downstream_deps:
            reasons.append(f"Force multiplier unblocking {len(downstream_deps)} downstream item(s)")
        if alerts > 0:
            reasons.append(f"{alerts} open security alert(s) requiring attention")
        if upstream_blockers:
            reasons.append(f"Depends on {len(upstream_blockers)} upstream node(s)")
        if not reasons:
            reasons.append(f"Balanced steady build ({health:.0f}/100 health, {tests} tests)")

        ranked.append(
            {
                "key": key,
                "name": name,
                "tier": tier,
                "priority_score": weighted_score,
                "status": str(proj.get("status") or "Active"),
                "tests": tests,
                "security_alerts": alerts,
                "factors": {
                    "impact": round(impact, 1),
                    "finish_proximity": round(finish_prox, 1),
                    "force_multiplier": round(force_mult, 1),
                    "health": round(health, 1),
                    "cleanliness": round(cleanliness_score, 1),
                },
                "uks": {
                    "downstream_dependents": downstream_deps,
                    "upstream_blockers": upstream_blockers,
                    "effective_gates": gate_labels,
                },
                "why_ranked_here": reasons,
                "next_steps": steps,
                "suggested_prompt": _build_handoff_prompt(
                    name, str(proj.get("status") or "Active"), health, tests, alerts, steps, gate_labels
                ),
            }
        )

    tier_order = {"priority": 0, "core": 1, "rd": 2, "merged": 3}
    ranked.sort(key=lambda r: (tier_order.get(r["tier"], 9), -r["priority_score"], r["name"].lower()))
    for idx, item in enumerate(ranked, 1):
        item["rank"] = idx
    return ranked
