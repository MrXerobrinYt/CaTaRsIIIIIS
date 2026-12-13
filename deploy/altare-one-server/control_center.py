"""Lightweight in-process monitoring for the CATARSIS Altare container."""
from __future__ import annotations

import collections
import os
import shutil
import sys
import threading
import time


class _Tee:
    def __init__(self, original, owner):
        self.original = original
        self.owner = owner

    def write(self, value):
        result = self.original.write(value)
        self.owner._append(value)
        return result

    def flush(self):
        return self.original.flush()

    def isatty(self):
        return getattr(self.original, "isatty", lambda: False)()

    @property
    def encoding(self):
        return getattr(self.original, "encoding", "utf-8")


class ControlCenter:
    """Keeps a bounded log tail and reads Linux container resource metrics."""

    def __init__(self, max_lines: int = 1000):
        self._lines = collections.deque(maxlen=max_lines)
        self._lock = threading.Lock()
        self._partial = ""
        self._installed = False
        self._stdout = None
        self._stderr = None
        self._cpu_previous = None

    def install(self):
        if self._installed:
            return
        self._stdout, self._stderr = sys.stdout, sys.stderr
        sys.stdout = _Tee(sys.stdout, self)
        sys.stderr = _Tee(sys.stderr, self)
        self._installed = True
        print("[CATARSIS][MONITOR] In-process log buffer enabled", flush=True)

    def _append(self, chunk: str):
        if not chunk:
            return
        with self._lock:
            data = self._partial + chunk
            pieces = data.splitlines(keepends=True)
            self._partial = ""
            if pieces and not pieces[-1].endswith(("\n", "\r")):
                self._partial = pieces.pop()
            for piece in pieces:
                line = piece.rstrip("\r\n")
                if line:
                    self._lines.append({"time": time.time(), "message": line[:4000]})

    def tail(self, limit: int = 200):
        with self._lock:
            values = list(self._lines)[-limit:]
            if self._partial:
                values.append({"time": time.time(), "message": self._partial[:4000]})
            return values

    def system_snapshot(self):
        result = {"cpu_percent": None, "memory_used_mb": None,
                  "memory_total_mb": None, "memory_percent": None,
                  "disk_used_gb": None, "disk_total_gb": None,
                  "disk_percent": None}
        # Prefer cgroup v2: /proc/meminfo and /proc/stat can describe the host,
        # not this container's quota.
        try:
            with open("/sys/fs/cgroup/memory.max", "r", encoding="ascii") as f:
                limit_raw = f.read().strip()
            with open("/sys/fs/cgroup/memory.current", "r", encoding="ascii") as f:
                current = int(f.read().strip())
            if limit_raw != "max":
                limit = int(limit_raw)
                if limit > 0:
                    result.update(memory_total_mb=round(limit / (1024 ** 2), 1),
                                  memory_used_mb=round(current / (1024 ** 2), 1),
                                  memory_percent=round(current * 100 / limit, 1))
        except (OSError, ValueError):
            try:
                values = {}
                with open("/proc/meminfo", "r", encoding="ascii") as f:
                    for line in f:
                        key, value = line.split(":", 1)
                        values[key] = int(value.strip().split()[0])
                total = values.get("MemTotal", 0)
                available = values.get("MemAvailable", values.get("MemFree", 0))
                if total:
                    used = total - available
                    result.update(memory_total_mb=round(total / 1024, 1),
                                  memory_used_mb=round(used / 1024, 1),
                                  memory_percent=round(used * 100 / total, 1))
            except (OSError, ValueError, IndexError):
                pass
        try:
            with open("/sys/fs/cgroup/cpu.stat", "r", encoding="ascii") as f:
                cpu_values = dict(line.split() for line in f if len(line.split()) == 2)
            usage = int(cpu_values["usage_usec"])
            quota, period = open("/sys/fs/cgroup/cpu.max", "r", encoding="ascii").read().split()
            if quota != "max":
                quota_cores = int(quota) / int(period)
                now = time.monotonic()
                previous = self._cpu_previous
                if previous:
                    elapsed = now - previous[1]
                    delta = usage - previous[0]
                    if elapsed > 0 and quota_cores > 0:
                        result["cpu_percent"] = round(max(0, min(100, delta / 1_000_000 / elapsed / quota_cores * 100)), 1)
                self._cpu_previous = (usage, now)
        except (OSError, ValueError, KeyError, ZeroDivisionError):
            pass
        try:
            usage = shutil.disk_usage("/app")
            result.update(disk_used_gb=round(usage.used / (1024 ** 3), 2),
                          disk_total_gb=round(usage.total / (1024 ** 3), 2),
                          disk_percent=round(usage.used * 100 / usage.total, 1))
        except OSError:
            pass
        return result
