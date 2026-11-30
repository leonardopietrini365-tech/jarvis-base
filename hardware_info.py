"""Diagnostica locale, senza installazioni o rete. Valori mancanti restano null."""
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path


def command(args):
    try:
        return subprocess.check_output(args, timeout=4, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def detect():
    system = platform.system()
    ram = None
    gpu = None
    if system == "Darwin":
        raw = command(["sysctl", "-n", "hw.memsize"])
        ram = int(raw) if raw and raw.isdigit() else None
        raw = command(["system_profiler", "SPDisplaysDataType", "-json"])
        try:
            gpu = json.loads(raw)["SPDisplaysDataType"] if raw else None
        except (ValueError, KeyError):
            pass
    elif system == "Linux":
        try:
            ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        except (ValueError, OSError):
            pass
    elif system == "Windows":
        raw = command(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"])
        ram = int(raw) if raw and raw.isdigit() else None
    nvidia = command(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    if nvidia:
        gpu = [{"name": line.rsplit(",", 1)[0].strip(), "vram_mib": line.rsplit(",", 1)[1].strip()} for line in nvidia.splitlines() if "," in line]
    elif system == "Windows":
        raw = command(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM | ConvertTo-Json -Compress"])
        try:
            gpu = json.loads(raw) if raw else None
        except ValueError:
            pass
    elif system == "Linux":
        gpu = command(["lspci", "-nn"])
        if gpu:
            gpu = [line for line in gpu.splitlines() if "VGA" in line or "3D controller" in line]
    disk = shutil.disk_usage(Path(__file__).resolve().parent).free
    recommended = None
    if ram and ram >= 24 * 1024**3 and disk >= 20 * 1024**3:
        recommended = "gpt-oss:20b"
    elif ram and ram >= 8 * 1024**3 and disk >= 5 * 1024**3:
        recommended = "qwen3:4b-instruct-2507-q4_K_M"
    return {"os": system, "architecture": platform.machine(), "cpu": platform.processor() or None,
            "logical_cpus": os.cpu_count(), "ram_bytes": ram, "gpu": gpu, "free_disk_bytes": disk,
            "recommended": recommended, "note": "Stima prudenziale; VRAM condivisa e prestazioni richiedono misure fisiche."}


if __name__ == "__main__":
    print(json.dumps(detect(), indent=2, ensure_ascii=False))
