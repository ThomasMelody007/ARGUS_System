"""Real system metrics. Unavailable sources remain None, never synthetic values."""
from __future__ import annotations
import csv
import io
import json
import os
import platform
import re
import shutil
import subprocess
import time
from collections import defaultdict
import psutil

def command(args, timeout=8):
    try:
        p = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None

def ps(script, timeout=10):
    if os.name != "nt":
        return None
    result = command(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
        '$ErrorActionPreference="Stop"; @(' + script + ') | ConvertTo-Json -Depth 5 -Compress'], timeout)
    try:
        data = json.loads(result) if result else []
        return data if isinstance(data, list) else [data]
    except (ValueError, TypeError):
        return []

def number(value):
    try:
        result = float(value)
        return result if result == result and abs(result) != float("inf") else None
    except (TypeError, ValueError):
        return None

def clamp_percent(value):
    value = number(value)
    return None if value is None else max(0, min(100, value))

def bytes_text(value):
    if value is None:
        return "Unavailable"
    size = float(value)
    for suffix in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if abs(size) < 1024 or suffix == "PiB":
            return f"{size:.1f} {suffix}"
        size /= 1024

def parse_nvidia(raw):
    output = []
    for row in csv.reader(io.StringIO(raw or ""), skipinitialspace=True):
        if len(row) != 6:
            continue
        name, load, used, total, temp, driver = row
        output.append({"name": name, "load": clamp_percent(load),
            "vram_used": number(used), "vram_total": number(total),
            "temperature": number(temp), "driver": driver, "source": "NVIDIA SMI"})
    return output

def parse_gpu_engines(rows):
    # Concurrent engines must not be summed into a misleading >100% GPU load.
    # Sum processes sharing a physical engine, then use the busiest engine.
    engines = defaultdict(float)
    for row in rows or []:
        name = str(row.get("Name", ""))
        match = re.search(r"luid_([^_]+_[^_]+)_phys_(\d+)_eng_(\d+)_engtype_", name, re.I)
        value = number(row.get("UtilizationPercentage"))
        if match and value is not None:
            engines[match.groups()] += max(0, value)
    return max((min(100, x) for x in engines.values()), default=None)

def slow_snapshot():
    gpus = []
    sensors = []
    nv = shutil.which("nvidia-smi") or (r"C:\Windows\System32\nvidia-smi.exe" if os.name == "nt" and os.path.isfile(r"C:\Windows\System32\nvidia-smi.exe") else None)
    if nv:
        gpus = parse_nvidia(command([nv, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,driver_version", "--format=csv,noheader,nounits"]))
    windows_load = None
    if os.name == "nt":
        result = ps('Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion')
        for item in result or []:
            name = str(item.get("Name", "Unknown adapter"))
            if not any(g["name"].casefold() == name.casefold() for g in gpus):
                gpus.append({"name": name, "load": None, "driver": item.get("DriverVersion"), "source": "Windows CIM"})
        windows_load = parse_gpu_engines(ps('Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine | Select-Object Name,UtilizationPercentage'))
        for namespace in ("root/LibreHardwareMonitor", "root/OpenHardwareMonitor"):
            for item in ps(f'Get-CimInstance -Namespace {namespace} -ClassName Sensor | Where-Object {{$_.SensorType -eq "Temperature"}} | Select-Object Name,Value,Identifier') or []:
                value = number(item.get("Value"))
                if value is not None and -30 <= value <= 200:
                    sensors.append((str(item.get("Name", "Sensor")), value, namespace.split("/")[-1]))
            if sensors:
                break
    else:
        try:
            for group, readings in psutil.sensors_temperatures().items():
                for item in readings:
                    sensors.append((item.label or group, item.current, group))
        except (AttributeError, OSError):
            pass
    for g in gpus:
        if g.get("temperature") is not None:
            sensors.append((g["name"], g["temperature"], "NVIDIA SMI"))
    loads = [g["load"] for g in gpus if g.get("load") is not None]
    if windows_load is not None:
        loads.append(windows_load)
    return {"time": time.time(), "gpus": gpus, "gpu_load": max(loads, default=None), "sensors": sensors,
            "gpu_source": "NVIDIA / Windows GPU engines" if windows_load is not None else "NVIDIA SMI" if loads else "Unavailable"}

def fast_snapshot():
    memory = psutil.virtual_memory()
    cpu_per_core = psutil.cpu_percent(interval=0.15, percpu=True)
    freq = psutil.cpu_freq()
    drives = []
    for partition in psutil.disk_partitions(all=False):
        try:
            u = psutil.disk_usage(partition.mountpoint)
            drives.append((partition.mountpoint, u.used, u.total, u.percent))
        except OSError:
            pass
    return {"time": time.time(), "cpu": sum(cpu_per_core)/len(cpu_per_core) if cpu_per_core else None, "cpu_per_core": cpu_per_core,
            "ram": memory.percent, "ram_used": memory.used, "ram_total": memory.total,
            "clock": freq.current if freq else None, "drives": drives,
            "cores": psutil.cpu_count(logical=True), "machine": platform.node(),
            "os": platform.platform(), "uptime": max(0, time.time()-psutil.boot_time())}

def drivers():
    return ps("Get-CimInstance Win32_PnPSignedDriver | Where-Object {$_.DeviceName} | Select-Object DeviceName,DriverVersion,DriverProviderName,DriverDate", 25) or []
