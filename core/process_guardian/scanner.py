"""Process scanner — Phase 1 psutil adapter."""
from __future__ import annotations

import time
from typing import List, Optional

import psutil

from core.process_guardian.intelligence import ProcessIntelligence
from core.process_guardian.models import ProcessInfo, ProcessSnapshot, SystemStats


class ProcessScanner:
    """Reads live process and system metrics from Linux via psutil."""

    def __init__(self, intelligence: Optional[ProcessIntelligence] = None) -> None:
        self._intel = intelligence or ProcessIntelligence()
        self._boot_time = psutil.boot_time()

    def snapshot(self, limit: int = 200) -> ProcessSnapshot:
        system = self._system_stats()
        processes = self._list_processes(limit)
        system.process_count = len(processes)
        return ProcessSnapshot(system=system, processes=processes)

    def _system_stats(self) -> SystemStats:
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        battery_impact = "unknown"
        battery_pct: Optional[float] = None

        try:
            bat = psutil.sensors_battery()
            if bat is not None:
                battery_pct = float(bat.percent)
                if bat.power_plugged:
                    battery_impact = "low"
                elif bat.percent < 20:
                    battery_impact = "high"
                elif bat.percent < 50:
                    battery_impact = "medium"
                else:
                    battery_impact = "low"
        except Exception:
            pass

        return SystemStats(
            cpu_percent=round(psutil.cpu_percent(interval=None), 1),
            ram_used_mb=round(mem.used / 1024 / 1024, 1),
            ram_total_mb=round(mem.total / 1024 / 1024, 1),
            disk_percent=round(disk.percent, 1),
            battery_percent=battery_pct,
            battery_impact=battery_impact,
        )

    def _list_processes(self, limit: int) -> List[ProcessInfo]:
        rows: List[ProcessInfo] = []
        child_map: dict[int, List[int]] = {}

        for proc in psutil.process_iter(
            ["pid", "ppid", "name", "cpu_percent", "memory_info", "username", "status", "create_time"]
        ):
            try:
                info = proc.info
                pid = int(info["pid"])
                ppid = int(info["ppid"] or 0)
                child_map.setdefault(ppid, []).append(pid)

                mem = info.get("memory_info")
                ram_mb = round(mem.rss / 1024 / 1024, 1) if mem else 0.0
                create_time = float(info.get("create_time") or time.time())
                uptime_s = max(0.0, time.time() - create_time)

                comm = ""
                exe = ""
                try:
                    comm = proc.name() or info.get("name") or ""
                except Exception:
                    comm = info.get("name") or ""
                try:
                    exe = proc.exe() or ""
                except (psutil.AccessDenied, psutil.NoSuchProcess):
                    exe = ""

                name = info.get("name") or comm or "?"
                pinfo = ProcessInfo(
                    pid=pid,
                    name=name,
                    cpu_percent=float(info.get("cpu_percent") or 0.0),
                    ram_mb=ram_mb,
                    user=info.get("username") or "",
                    status=info.get("status") or "",
                    comm=comm,
                    exe=exe,
                    ppid=ppid,
                    uptime_s=uptime_s,
                )
                rows.append(pinfo)
            except (psutil.NoSuchProcess, psutil.ZombieProcess, psutil.AccessDenied):
                continue

        for proc in rows:
            proc.children = child_map.get(proc.pid, [])
            self._intel.enrich(proc)

        rows.sort(key=lambda p: (p.cpu_percent, p.ram_mb), reverse=True)
        return rows[:limit]
