"""Tests for cross-platform hardware probe and generalized local LLM VRAM tiering."""

from __future__ import annotations

from foliobridge.hw_probe.cli import collect_hardware_profile, render_markdown
from foliobridge.hw_probe.compute_advisor import (
    build_compute_advisory,
    max_statevector_qubits,
    recommend_local_llm_tier,
)
from foliobridge.hw_probe.probes_gpu import decode_cuda_compute_capability
from foliobridge.hw_probe.redaction import sanitize_profile


def test_recommend_local_llm_tier_covers_all_hardware_envelopes() -> None:
    assert recommend_local_llm_tier(0, 4.0)["tier"] == "minimal-grounded"
    assert recommend_local_llm_tier(0, 16.0)["tier"] == "cpu-only-ram"
    assert recommend_local_llm_tier(3072, 16.0)["tier"] == "compact-4gb-6gb"
    assert recommend_local_llm_tier(7168, 24.0)["tier"] == "midrange-8gb"
    assert recommend_local_llm_tier(15360, 32.0)["tier"] == "enthusiast-12gb-16gb"
    assert recommend_local_llm_tier(24576, 64.0)["tier"] == "workstation-24gb+"


def test_cuda_decoder_and_statevector_bounds() -> None:
    pascal = decode_cuda_compute_capability("6.1")
    assert pascal["sm"] == "sm_61"
    assert pascal["tensor_cores"] is False

    ada = decode_cuda_compute_capability("8.9")
    assert ada["sm"] == "sm_89"
    assert ada["tensor_cores"] is True
    assert ada["bf16_native"] is True

    assert max_statevector_qubits(16 * (1 << 20), 16) == 20


def test_build_compute_advisory_includes_local_llm_recommendation() -> None:
    synthetic_profile = {
        "cpu": {"physical_cores": 8, "logical_processors": 16, "isa_flags": {"avx2": True, "avx512f": False}},
        "memory": {"total_bytes": 32 * (1024**3), "available_bytes": 20 * (1024**3), "total_gib": 32.0},
        "storage": {"has_nvme": True},
        "gpu": {
            "nvidia_gpus": [
                {
                    "name": "Synthetic RTX 4070",
                    "vram_total_mib": 12288,
                    "capabilities": decode_cuda_compute_capability("8.9"),
                }
            ]
        },
        "runtimes": {"os": {"system": "Linux"}, "python_packages": {}},
    }
    adv = build_compute_advisory(synthetic_profile)
    assert adv["local_llm_recommendation"]["tier"] == "enthusiast-12gb-16gb"
    assert adv["local_gpu_envelope"]["vram_safe_active_mib"] == 12288


def test_redaction_and_live_smoke_probe() -> None:
    dirty = {"serial_number": "SN-999999", "mac_address": "AA:BB:CC:DD:EE:FF", "path": r"C:\Users\alice\repo"}
    clean = sanitize_profile(dirty, redact=True)
    assert clean["serial_number"] == "<REDACTED>"
    assert clean["mac_address"] == "<REDACTED>"
    assert "alice" not in clean["path"]

    live = collect_hardware_profile(redact=True)
    md = render_markdown(live)
    assert "local_llm_recommendation" in live["compute_advisory"]
    assert "# Hardware" in md or "##" in md
