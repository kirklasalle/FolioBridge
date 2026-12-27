"""Memory subsystem (GlobalMemoryStatusEx + DIMM/channel/ECC/bandwidth) and storage physics probe."""

from __future__ import annotations

import ctypes
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from .models import as_list, run_command_safe, safe_int, safe_str

_SMBIOS_MEM_TYPE: dict[int, str] = {
    20: "DDR",
    21: "DDR2",
    22: "DDR2 FB-DIMM",
    24: "DDR3",
    26: "DDR4",
    27: "LPDDR",
    28: "LPDDR2",
    29: "LPDDR3",
    30: "LPDDR4",
    34: "DDR5",
    35: "LPDDR5",
}

_DISK_MEDIA_TYPE: dict[int, str] = {
    0: "Unspecified",
    3: "HDD",
    4: "SSD",
    5: "SCM",
}

_DISK_BUS_TYPE: dict[int, str] = {
    0: "Unknown",
    1: "SCSI",
    2: "ATAPI",
    3: "ATA",
    4: "1394",
    5: "SSA",
    6: "FibreChannel",
    7: "USB",
    8: "RAID",
    9: "iSCSI",
    10: "SAS",
    11: "SATA",
    12: "SD",
    13: "MMC",
    14: "Virtual",
    15: "FileBackedVirtual",
    16: "Spaces",
    17: "NVMe",
    18: "SCM",
    19: "UFS",
}

_DISK_HEALTH: dict[int, str] = {
    0: "Healthy",
    1: "Warning",
    2: "Unhealthy",
    5: "Unknown",
}


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def derive_win32_commit_and_pagefile(
    total_phys: int,
    total_pagefile_commit: int,
    avail_pagefile_commit: int,
) -> dict[str, float | None]:
    """Separate Win32 MEMORYSTATUSEX commit limit (RAM + pagefile) from actual pagefile size (CORR-01)."""
    gib = 1024**3
    pagefile_bytes = max(0, total_pagefile_commit - total_phys)
    return {
        "commit_limit_gib": round(total_pagefile_commit / gib, 2),
        "commit_available_gib": round(avail_pagefile_commit / gib, 2),
        "pagefile_total_gib": round(pagefile_bytes / gib, 2),
        # GlobalMemoryStatusEx reports combined commit available, not pagefile-only free bytes.
        "pagefile_available_gib": 0.0 if pagefile_bytes == 0 else None,
    }


def _win32_memory_status() -> dict[str, Any]:
    if sys.platform != "win32":
        return {}
    stat = _MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
    try:
        kernel32 = ctypes.WinDLL("kernel32")
        ok = kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        if not ok:
            return {}
        gib = 1024**3
        total_phys = int(stat.ullTotalPhys)
        avail_phys = int(stat.ullAvailPhys)
        status: dict[str, Any] = {
            "total_bytes": total_phys,
            "available_bytes": avail_phys,
            "total_gib": round(total_phys / gib, 2),
            "available_gib": round(avail_phys / gib, 2),
            "used_gib": round((total_phys - avail_phys) / gib, 2),
            "memory_load_pct": int(stat.dwMemoryLoad),
        }
        status.update(
            derive_win32_commit_and_pagefile(
                total_phys,
                int(stat.ullTotalPageFile),
                int(stat.ullAvailPageFile),
            )
        )
        return status
    except OSError:
        return {}


def _linux_memory_status() -> dict[str, Any]:
    mem: dict[str, int] = {}
    try:
        with open("/proc/meminfo", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    key = parts[0].rstrip(":")
                    val = safe_int(parts[1])
                    if val is not None:
                        mem[key] = val * 1024
    except OSError:
        return {}
    total = mem.get("MemTotal")
    avail = mem.get("MemAvailable", mem.get("MemFree"))
    if not total:
        return {}
    gib = 1024**3
    return {
        "total_bytes": total,
        "available_bytes": avail,
        "total_gib": round(total / gib, 2),
        "available_gib": round(avail / gib, 2) if avail is not None else None,
        "used_gib": round((total - avail) / gib, 2) if avail is not None else None,
        "memory_load_pct": round(((total - avail) / total) * 100, 1) if avail is not None else None,
        "pagefile_total_gib": round(mem.get("SwapTotal", 0) / gib, 2),
        "pagefile_available_gib": round(mem.get("SwapFree", 0) / gib, 2),
    }


def _darwin_memory_status() -> dict[str, Any]:
    rc, out, _ = run_command_safe(["sysctl", "-n", "hw.memsize"], timeout=5)
    total = safe_int(out) if rc == 0 else None
    if not total:
        return {}
    gib = 1024**3
    return {
        "total_bytes": total,
        "available_bytes": None,
        "total_gib": round(total / gib, 2),
        "available_gib": None,
        "used_gib": None,
        "memory_load_pct": None,
    }


def _infer_channel_token(locator: str | None, bank_label: str | None) -> str | None:
    """Extract logical memory channel (ChannelA/DIMM_A1) without misreading 4-DIMM BANK 0..3 as 4 channels."""
    text = f"{locator or ''} {bank_label or ''}"
    m = re.search(r"channel[\s_-]*([a-h])", text, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    m_dimm = re.search(r"dimm[\s_-]*([a-h])\d*", text, re.IGNORECASE)
    if m_dimm:
        return m_dimm.group(1).upper()
    return None


def _estimate_memory_bandwidth_gbs(
    dimms: list[dict[str, Any]],
    channels: set[str],
    configured_speed_mts: int | None,
) -> tuple[int, float | None]:
    """Estimate channel count and peak bandwidth respecting DIMM DataWidth (CORR-05)."""
    ch_count = len(channels) if channels else (2 if len(dimms) in {2, 4} else (len(dimms) if dimms else 1))
    if not configured_speed_mts:
        return ch_count, None
    widths = [int(d["data_width_bits"]) for d in dimms if d.get("data_width_bits")]
    bus_bytes = (min(widths) // 8) if widths and min(widths) >= 8 else 8
    bw = ch_count * bus_bytes * configured_speed_mts / 1000.0
    return ch_count, round(bw, 1)


def probe_memory(cim_bundle: dict[str, Any] | None = None) -> dict[str, Any]:
    """Collect RAM capacity, availability, DIMM layout, DDR generation, ECC, channels, and peak bandwidth."""
    result: dict[str, Any] = {
        "total_bytes": None,
        "available_bytes": None,
        "total_gib": None,
        "available_gib": None,
        "used_gib": None,
        "memory_load_pct": None,
        "commit_limit_gib": None,
        "commit_available_gib": None,
        "pagefile_total_gib": None,
        "pagefile_available_gib": None,
        "ddr_generation": None,
        "configured_speed_mts": None,
        "estimated_channels": None,
        "estimated_peak_bandwidth_gbs": None,
        "ecc_detected": None,
        "dimms": [],
        "sources": [],
    }

    if sys.platform == "win32":
        status = _win32_memory_status()
        if status:
            result.update(status)
            result["sources"].append("win32:GlobalMemoryStatusEx")
    elif sys.platform.startswith("linux"):
        status = _linux_memory_status()
        if status:
            result.update(status)
            result["sources"].append("/proc/meminfo")
    elif sys.platform == "darwin":
        status = _darwin_memory_status()
        if status:
            result.update(status)
            result["sources"].append("sysctl:hw.memsize")

    if cim_bundle:
        raw_dimms = as_list(cim_bundle.get("memory_dimms"))
        dimms: list[dict[str, Any]] = []
        channels: set[str] = set()
        speeds: list[int] = []
        ddr_types: set[str] = set()
        ecc_flags: list[bool] = []
        for d in raw_dimms:
            cap_bytes = safe_int(d.get("Capacity"))
            speed = safe_int(d.get("ConfiguredClockSpeed")) or safe_int(d.get("Speed"))
            smbios_raw = safe_int(d.get("SMBIOSMemoryType"))
            legacy_raw = safe_int(d.get("MemoryType"))
            smbios = (
                smbios_raw
                if (smbios_raw and smbios_raw > 0)
                else (legacy_raw if (legacy_raw and legacy_raw > 0) else None)
            )
            ddr = _SMBIOS_MEM_TYPE.get(smbios, f"Type-{smbios}" if smbios is not None else "Unknown")
            data_w = safe_int(d.get("DataWidth"))
            total_w = safe_int(d.get("TotalWidth"))
            is_ecc = bool(data_w and total_w and total_w > data_w)
            locator = safe_str(d.get("DeviceLocator"))
            bank = safe_str(d.get("BankLabel"))
            ch = _infer_channel_token(locator, bank)
            if ch:
                channels.add(ch)
            if speed:
                speeds.append(speed)
            if ddr != "Unknown":
                ddr_types.add(ddr)
            if data_w and total_w:
                ecc_flags.append(is_ecc)

            dimms.append(
                {
                    "manufacturer": safe_str(d.get("Manufacturer")),
                    "capacity_gib": round(cap_bytes / (1024**3), 2) if cap_bytes else None,
                    "speed_mts": speed,
                    "ddr_type": ddr,
                    "locator": locator,
                    "data_width_bits": data_w,
                    "total_width_bits": total_w,
                    "ecc": is_ecc if (data_w and total_w) else None,
                }
            )

        if dimms:
            result["dimms"] = dimms
            result["sources"].append("cim:Win32_PhysicalMemory")
            if ddr_types:
                result["ddr_generation"] = ", ".join(sorted(ddr_types))
            if speeds:
                result["configured_speed_mts"] = min(speeds)
            if ecc_flags:
                result["ecc_detected"] = any(ecc_flags)
            ch_count, bw = _estimate_memory_bandwidth_gbs(dimms, channels, result["configured_speed_mts"])
            result["estimated_channels"] = ch_count
            result["estimated_peak_bandwidth_gbs"] = bw

    return result


def probe_storage(cim_bundle: dict[str, Any] | None = None) -> dict[str, Any]:
    """Collect physical storage media/bus physics (NVMe/SATA/HDD/USB) and logical volume headroom."""
    result: dict[str, Any] = {
        "physical_disks": [],
        "volumes": [],
        "has_nvme": False,
        "has_ssd": False,
        "sources": [],
    }

    if cim_bundle:
        disks = as_list(cim_bundle.get("physical_disks"))
        for d in disks:
            media_code = safe_int(d.get("MediaType"))
            bus_code = safe_int(d.get("BusType"))
            health_code = safe_int(d.get("HealthStatus"))
            size_bytes = safe_int(d.get("Size"))
            media = _DISK_MEDIA_TYPE.get(media_code, f"Code-{media_code}" if media_code is not None else "Unknown")
            bus = _DISK_BUS_TYPE.get(bus_code, f"Code-{bus_code}" if bus_code is not None else "Unknown")
            health = _DISK_HEALTH.get(health_code, f"Code-{health_code}" if health_code is not None else "Unknown")
            if bus == "NVMe":
                result["has_nvme"] = True
            if media == "SSD":
                result["has_ssd"] = True
            result["physical_disks"].append(
                {
                    "name": safe_str(d.get("FriendlyName")),
                    "media_type": media,
                    "bus_type": bus,
                    "size_gib": round(size_bytes / (1024**3), 1) if size_bytes else None,
                    "health": health,
                }
            )
        if disks:
            result["sources"].append("cim:MSFT_PhysicalDisk")

        vols = as_list(cim_bundle.get("logical_disks"))
        gib = 1024**3
        for v in vols:
            size_b = safe_int(v.get("Size"))
            free_b = safe_int(v.get("FreeSpace"))
            drive = safe_str(v.get("DeviceID"))
            if not drive or not size_b:
                continue
            result["volumes"].append(
                {
                    "mount": drive,
                    "filesystem": safe_str(v.get("FileSystem")),
                    "total_gib": round(size_b / gib, 1),
                    "free_gib": round(free_b / gib, 1) if free_b is not None else None,
                    "used_pct": round(((size_b - free_b) / size_b) * 100, 1) if free_b is not None else None,
                }
            )
        if vols:
            result["sources"].append("cim:Win32_LogicalDisk")
    elif sys.platform.startswith("linux"):
        sys_block = Path("/sys/block")
        if sys_block.is_dir():
            for blk in sorted(sys_block.iterdir()):
                name = blk.name
                if name.startswith(("loop", "ram", "dm-", "sr")):
                    continue
                is_nvme = name.startswith("nvme")
                rot_file = blk / "queue" / "rotational"
                rot_val = None
                try:
                    rot_val = rot_file.read_text(encoding="utf-8").strip()
                except OSError:
                    pass
                media = "SSD" if (is_nvme or rot_val == "0") else ("HDD" if rot_val == "1" else "Unspecified")
                bus = "NVMe" if is_nvme else "SATA/Block"
                if is_nvme:
                    result["has_nvme"] = True
                if media == "SSD":
                    result["has_ssd"] = True
                result["physical_disks"].append(
                    {"name": name, "media_type": media, "bus_type": bus, "size_gib": None, "health": "Unknown"}
                )
            if result["physical_disks"]:
                result["sources"].append("/sys/block")

    if not result["volumes"]:
        gib = 1024**3
        candidates = [os.getcwd()]
        if sys.platform != "win32":
            candidates.append("/")
        seen: set[str] = set()
        for path in candidates:
            root = os.path.splitdrive(path)[0] + os.sep if sys.platform == "win32" else path
            if root in seen:
                continue
            seen.add(root)
            try:
                usage = shutil.disk_usage(root)
                result["volumes"].append(
                    {
                        "mount": root,
                        "filesystem": None,
                        "total_gib": round(usage.total / gib, 1),
                        "free_gib": round(usage.free / gib, 1),
                        "used_pct": round((usage.used / usage.total) * 100, 1) if usage.total else None,
                    }
                )
            except OSError:
                continue
        if result["volumes"]:
            result["sources"].append("stdlib:shutil.disk_usage")

    return result
