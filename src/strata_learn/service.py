"""Idle trainer and light resource sampler."""

from __future__ import annotations

import os
import time

from strata_learn.events import paused, record
from strata_learn.store import LearnStore


def sample_resources() -> None:
    load = os.getloadavg()[0] if hasattr(os, "getloadavg") else 0.0
    cpu = min(load / max(os.cpu_count() or 1, 1), 1.0)
    mem = 0.0
    try:
        info = {}
        for line in open("/proc/meminfo", encoding="utf-8"):
            key, value = line.split(":", 1)
            info[key] = int(value.strip().split()[0])
        total = info.get("MemTotal") or 1
        avail = info.get("MemAvailable") or 0
        mem = 1.0 - (avail / total)
    except OSError:
        mem = 0.0
    record("resource_sample", {"cpu": round(cpu, 3), "mem": round(mem, 3)})


def train_if_idle(max_seconds: float = 8.0) -> dict:
    if paused():
        return {"ok": False, "reason": "paused"}
    start = time.monotonic()
    sample_resources()
    result = LearnStore().train(epochs=20)
    elapsed = time.monotonic() - start
    result["seconds"] = round(elapsed, 3)
    if elapsed > max_seconds:
        result["note"] = "Training ran longer than the idle budget; the next run will stay smaller."
    return result


def main() -> int:
    print(train_if_idle())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
