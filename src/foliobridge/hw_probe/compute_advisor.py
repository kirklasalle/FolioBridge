"""Deterministic compute-envelope sizing & escalation advisor (Local, Colab, Cloud, IBM QPU)."""

from __future__ import annotations

from typing import Any

# Reserve 1024 MiB on single-GPU Windows desktops for WDDM compositor & display stability.
DEFAULT_WDDM_RESERVE_MIB = 1024
RAM_SAFE_FRACTION = 0.75


def max_statevector_qubits(available_bytes: int | None, bytes_per_amplitude: int) -> int:
    """Return exact max dense quantum statevector qubit count fitting in available_bytes."""
    if not available_bytes or bytes_per_amplitude <= 0 or available_bytes < bytes_per_amplitude:
        return 0
    return (available_bytes // bytes_per_amplitude).bit_length() - 1


def recommend_local_llm_tier(gpu_safe_active_mib: int, safe_ram_avail_gib: float) -> dict[str, Any]:
    """Map any host's verified GPU VRAM / RAM ceiling to a safe quantized local LLM tier."""
    if gpu_safe_active_mib >= 22000:
        return {
            "tier": "workstation-24gb+",
            "recommended_params": "14B-32B Q4_K_M",
            "suggested_models": ["qwen2.5-32b", "qwen2.5-14b", "llama3.1-8b"],
            "mode": "gpu-full-offload",
        }
    if gpu_safe_active_mib >= 10000:
        return {
            "tier": "enthusiast-12gb-16gb",
            "recommended_params": "7B-14B Q4_K_M",
            "suggested_models": ["qwen2.5-14b", "qwen2.5-7b", "llama3.1-8b"],
            "mode": "gpu-full-offload",
        }
    if gpu_safe_active_mib >= 5500:
        return {
            "tier": "midrange-8gb",
            "recommended_params": "7B-8B Q4_K_M",
            "suggested_models": ["qwen2.5-7b", "llama3.1-8b", "qwen2.5-3b"],
            "mode": "gpu-full-offload",
        }
    if gpu_safe_active_mib >= 2500:
        return {
            "tier": "compact-4gb-6gb",
            "recommended_params": "1.5B-3B Q4_K_M",
            "suggested_models": ["qwen2.5-3b", "qwen2.5-1.5b", "qwen2.5-0.5b"],
            "mode": "gpu-capped-offload",
        }
    if safe_ram_avail_gib >= 8.0:
        return {
            "tier": "cpu-only-ram",
            "recommended_params": "0.5B-3B Q4_K_M (CPU) or Grounded Mode",
            "suggested_models": ["qwen2.5-1.5b", "qwen2.5-0.5b"],
            "mode": "cpu-or-grounded",
        }
    return {
        "tier": "minimal-grounded",
        "recommended_params": "Grounded Deterministic Mode (0 MB VRAM) or BYOK Cloud",
        "suggested_models": ["grounded-deterministic"],
        "mode": "grounded-default",
    }


def _classify_local_status(
    primary_gpu: dict[str, Any] | None,
    gpu_total_mib: int,
    gpu_caps: dict[str, Any],
    ram_total_gib: float,
) -> str:
    if not primary_gpu:
        return (
            f"CPU-only host (~{ram_total_gib:.1f} GiB RAM); suitable for classical dev, audits & CPU inference/sims"
            if ram_total_gib
            else "CPU-only host; suitable for lightweight dev and static audits"
        )
    if gpu_total_mib >= 40960 and gpu_caps.get("bf16_native"):
        return (
            "High-end datacenter/workstation GPU; suitable for sustained BF16/FP8 training, "
            "large-context LLMs & GPU sims"
        )
    if gpu_total_mib >= 16384 and gpu_caps.get("tensor_cores"):
        return "Mid-to-high Tensor Core GPU; suitable for 7B-14B+ inference, LoRA fine-tuning & accelerated compute"
    if gpu_total_mib >= 8192:
        return "Mid-tier discrete GPU; suitable for 7B quantized inference, prototyping & moderate workloads"
    return "Entry/low-VRAM GPU; suitable for lightweight dev, audits, <=3B-4B quantized inference & small sims"


def _select_primary_gpu(gpu_info: dict[str, Any]) -> dict[str, Any] | None:
    nvidia = gpu_info.get("nvidia_gpus") or []
    dxgi = [a for a in (gpu_info.get("dxgi_adapters") or []) if not a.get("is_software")]
    vulkan_devs = [
        d for d in ((gpu_info.get("vulkan") or {}).get("devices") or [])
        if "CPU" not in str(d.get("deviceType") or "").upper()
    ]

    if nvidia:
        best_nv = max(nvidia, key=lambda g: g.get("vram_total_mib") or 0)
        agg_vram = sum(g.get("vram_total_mib") or 0 for g in nvidia)
        dxgi_vram = None
        nv_name = (best_nv.get("name") or "").lower()
        for a in dxgi:
            aname = (a.get("name") or "").lower()
            if nv_name and (nv_name in aname or aname in nv_name):
                dxgi_vram = a.get("dedicated_vram_mib")
                break
        total_mib = best_nv.get("vram_total_mib") or dxgi_vram or 0
        free_mib = best_nv.get("vram_free_mib")
        return {
            "name": best_nv.get("name"),
            "vendor": "NVIDIA",
            "gpu_count": len(nvidia),
            "vram_total_mib": total_mib,
            "vram_aggregate_mib": agg_vram or total_mib,
            "dxgi_vram_mib": dxgi_vram,
            "vram_free_mib": free_mib,
            "capabilities": best_nv.get("capabilities") or {},
            "pcie_gen_max": best_nv.get("pcie_gen_max"),
            "pcie_width_max": best_nv.get("pcie_width_max"),
            "power_limit_w": best_nv.get("power_limit_w"),
            "driver_max_cuda": best_nv.get("driver_max_cuda") or gpu_info.get("driver_max_cuda"),
        }

    if dxgi:
        best_dx = max(dxgi, key=lambda a: a.get("dedicated_vram_mib") or 0)
        agg_vram = sum(a.get("dedicated_vram_mib") or 0 for a in dxgi)
        return {
            "name": best_dx.get("name"),
            "vendor": best_dx.get("vendor"),
            "gpu_count": len(dxgi),
            "vram_total_mib": best_dx.get("dedicated_vram_mib") or 0,
            "vram_aggregate_mib": agg_vram,
            "dxgi_vram_mib": best_dx.get("dedicated_vram_mib") or 0,
            "vram_free_mib": None,
            "capabilities": {},
            "pcie_gen_max": None,
            "pcie_width_max": None,
            "power_limit_w": None,
            "driver_max_cuda": None,
        }

    if vulkan_devs:
        d0 = vulkan_devs[0]
        return {
            "name": d0.get("deviceName"),
            "vendor": d0.get("vendorID") or "Vulkan",
            "gpu_count": len(vulkan_devs),
            "vram_total_mib": 0,
            "vram_aggregate_mib": 0,
            "dxgi_vram_mib": None,
            "vram_free_mib": None,
            "capabilities": {},
            "pcie_gen_max": None,
            "pcie_width_max": None,
            "power_limit_w": None,
            "driver_max_cuda": None,
        }

    return None


def build_compute_advisory(profile: dict[str, Any]) -> dict[str, Any]:
    """Derive quantified local ceilings and escalation thresholds across Local/Colab/Cloud/IBM QPU."""
    cpu = profile.get("cpu") or {}
    mem = profile.get("memory") or {}
    storage = profile.get("storage") or {}
    gpu_info = profile.get("gpu") or {}
    runtimes = profile.get("runtimes") or {}
    os_system = (runtimes.get("os") or {}).get("system") or ""

    isa = cpu.get("isa_flags") or {}
    phys_cores = cpu.get("physical_cores") or 0
    logical_threads = cpu.get("logical_processors") or 0
    ram_total_bytes = mem.get("total_bytes") or 0
    ram_avail_bytes = mem.get("available_bytes") or ram_total_bytes
    safe_ram_total_bytes = int(ram_total_bytes * RAM_SAFE_FRACTION)
    safe_ram_avail_bytes = int(ram_avail_bytes * RAM_SAFE_FRACTION)

    sv_ram_c128_max = max_statevector_qubits(safe_ram_total_bytes, 16)
    sv_ram_c64_max = max_statevector_qubits(safe_ram_total_bytes, 8)
    sv_ram_c128_live = max_statevector_qubits(safe_ram_avail_bytes, 16)

    primary_gpu = _select_primary_gpu(gpu_info)
    gpu_total_mib = primary_gpu["vram_total_mib"] if primary_gpu else 0
    gpu_caps = primary_gpu.get("capabilities") or {} if primary_gpu else {}
    reserve_mib = DEFAULT_WDDM_RESERVE_MIB if (os_system == "Windows" and gpu_total_mib > 0) else 0
    gpu_safe_active_mib = max(0, gpu_total_mib - reserve_mib)
    gpu_safe_bytes = gpu_safe_active_mib * 1024 * 1024

    sv_gpu_c128 = max_statevector_qubits(gpu_safe_bytes, 16)
    sv_gpu_c64 = max_statevector_qubits(gpu_safe_bytes, 8)

    local_constraints: list[str] = []
    if primary_gpu:
        if gpu_total_mib <= 4096:
            local_constraints.append(
                f"Low VRAM ceiling ({gpu_total_mib} MiB total; ~{gpu_safe_active_mib} MiB safe active after reserve)."
            )
        if primary_gpu.get("vendor") == "NVIDIA" and not gpu_caps.get("tensor_cores"):
            local_constraints.append(
                f"No Tensor Cores ({gpu_caps.get('architecture', 'legacy')} / {gpu_caps.get('sm')}); "
                "no native BF16/FP8 or FlashAttention-2."
            )
        elif primary_gpu.get("vendor") == "NVIDIA" and not gpu_caps.get("bf16_native"):
            local_constraints.append(
                f"No native BF16/FlashAttention-2 ({gpu_caps.get('architecture')} / {gpu_caps.get('sm')})."
            )
    else:
        local_constraints.append("No discrete GPU detected; workloads are CPU-only.")

    if not isa.get("avx512f"):
        local_constraints.append("No AVX-512 support on host CPU (AVX2=" + str(bool(isa.get("avx2"))) + ").")
    if not storage.get("has_nvme"):
        local_constraints.append("No NVMe storage detected; large model/checkpoint paging limited by SATA/USB I/O.")

    needs_modern_gpu = (not primary_gpu) or (gpu_total_mib < 16384) or (not gpu_caps.get("tensor_cores"))
    needs_bf16_cloud = (not primary_gpu) or (gpu_total_mib < 24576) or (not gpu_caps.get("bf16_native"))

    pkgs = runtimes.get("python_packages") or {}
    qiskit_installed = bool(pkgs.get("qiskit") or pkgs.get("qiskit_ibm_runtime"))

    ram_total_gib = float(mem.get("total_gib") or (ram_total_bytes / (1024**3) if ram_total_bytes else 0.0))
    tiers = {
        "local_cpu_gpu": {
            "status": _classify_local_status(primary_gpu, gpu_total_mib, gpu_caps, ram_total_gib),
            "best_for": [
                f"CPU workloads fitting within {phys_cores} physical / {logical_threads} logical cores "
                f"and ~{round(safe_ram_avail_bytes / (1024**3), 1)} GiB safe free RAM",
                f"GPU inference/compute within ~{gpu_safe_active_mib} MiB safe VRAM"
                if primary_gpu
                else "Pure CPU workloads only (no discrete GPU)",
                f"Exact classical quantum statevector simulation up to {sv_ram_c128_max} qubits (complex128 RAM) "
                f"or {sv_gpu_c128} qubits (complex128 GPU)"
                if primary_gpu
                else f"Exact classical quantum statevector simulation up to {sv_ram_c128_max} qubits (complex128 RAM)",
            ],
            "constraints": local_constraints,
        },
        "colab_kaggle_gpu": {
            "recommended_when": [
                "Model/batch VRAM exceeds local safe ceiling "
                f"(>{gpu_safe_active_mib} MiB) up to 16 GB (T4 sm_75) or 24 GB (L4 sm_89)",
                "Fast prototyping requiring Tensor Cores (FP16/INT8 on T4; BF16/FP8/FA2 on L4)",
                "Short interactive runs (<4-8 hours) without persistent production SLA",
            ],
            "escalation_likely_for_modern_ml": needs_modern_gpu,
        },
        "paid_cloud_gpu": {
            "recommended_when": [
                "VRAM >24 GB (L40S 48 GB, A100 80 GB sm_80, H100 80 GB sm_90, B200)",
                "Sustained BF16/FP8 training, fine-tuning, FlashAttention-2/3, or NVLink multi-GPU",
                f"GPU statevector/tensor-network simulations exceeding {max(sv_gpu_c128, 28)} qubits "
                "(e.g., 30-32q complex128 on single 80 GB A100/H100; 33-34q complex128 via multi-GPU cuStateVec)",
            ],
            "escalation_likely_for_bf16_training": needs_bf16_cloud,
        },
        "paid_cloud_cpu_high_ram": {
            "recommended_when": [
                f"Working set exceeds host RAM (>{mem.get('total_gib') or 0} GiB)",
                "Wide parallel CPU builds, Monte Carlo, or MPS/tensor-network solvers needing 32-128+ cores "
                "or AVX-512/AMX",
            ],
        },
        "ibm_quantum_qpu": {
            "qiskit_stack_detected": qiskit_installed,
            "local_classical_statevector_ceiling": {
                "ram_complex128_qubits_total_75pct": sv_ram_c128_max,
                "ram_complex64_qubits_total_75pct": sv_ram_c64_max,
                "ram_complex128_qubits_live_avail_75pct": sv_ram_c128_live,
                "gpu_complex128_qubits_safe_vram": sv_gpu_c128,
                "gpu_complex64_qubits_safe_vram": sv_gpu_c64,
            },
            "classical_simulators_dominate_when": [
                f"Non-Clifford circuits <= {sv_ram_c128_max} qubits (exact dense statevector fits in local RAM)",
                "Clifford-dominated circuits (stabilizer simulation scales polynomially to 1000+ qubits)",
                "Shallow or low-entanglement circuits tractable with MPS/tensor-network simulators",
            ],
            "qpu_justified_when": [
                "Hardware noise characterization, readout/gate calibration, or error-mitigation validation",
                "Native heavy-hex coupling transpilation & circuit-depth benchmarking on "
                "IBM Eagle/Heron/Nighthawk QPUs",
                "High-entanglement non-Clifford circuits (~35-50+ qubits) beyond exact classical memory ceilings",
            ],
            "pre_spend_audit_checklist": [
                "Verify 2-qubit gate count & transpiled depth vs. device coherence and EPLG error budget",
                "Check qubit-ordering endianness (Qiskit little-endian) against mathematical spec",
                "Account for error-mitigation shot multiplier (TREX / ZNE / PEC) in QPU-second cost",
                "Prefer Qiskit Runtime SamplerV2/EstimatorV2 batching and set explicit QPU execution budgets",
            ],
        },
    }

    safe_ram_gib = round(safe_ram_avail_bytes / (1024**3), 2) if safe_ram_avail_bytes else 0.0
    return {
        "local_llm_recommendation": recommend_local_llm_tier(gpu_safe_active_mib, safe_ram_gib),
        "local_cpu_envelope": {
            "physical_cores": phys_cores or None,
            "logical_processors": logical_threads or None,
            "avx2": bool(isa.get("avx2")),
            "avx512f": bool(isa.get("avx512f")),
            "estimated_peak_ram_bw_gbs": mem.get("estimated_peak_bandwidth_gbs"),
            "safe_ram_avail_gib": safe_ram_gib or None,
        },
        "local_gpu_envelope": {
            "primary_gpu": primary_gpu["name"] if primary_gpu else None,
            "vendor": primary_gpu["vendor"] if primary_gpu else None,
            "gpu_count": primary_gpu.get("gpu_count", 0) if primary_gpu else 0,
            "vram_total_mib": gpu_total_mib if primary_gpu else None,
            "vram_aggregate_mib": primary_gpu.get("vram_aggregate_mib") if primary_gpu else None,
            "vram_safe_active_mib": gpu_safe_active_mib if primary_gpu else None,
            "wddm_reserve_mib": reserve_mib,
            "sm": gpu_caps.get("sm"),
            "architecture": gpu_caps.get("architecture"),
            "tensor_cores": bool(gpu_caps.get("tensor_cores")),
            "fp16_fast": bool(gpu_caps.get("fp16_fast")),
            "bf16_native": bool(gpu_caps.get("bf16_native")),
            "fp8_native": bool(gpu_caps.get("fp8_native")),
            "flash_attention_2": bool(gpu_caps.get("flash_attention_2")),
            "flash_attention_3": bool(gpu_caps.get("flash_attention_3")),
            "flash_attention_4": bool(gpu_caps.get("flash_attention_4")),
        },
        "tiers": tiers,
    }
