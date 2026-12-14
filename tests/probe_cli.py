# -*- coding: utf-8 -*-
"""Измерение CLI-объёмов для зондов из tests/fixtures/probes.json + таблица атрибуции."""
import json
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
import stl_volume as sv  # noqa: E402

OUT = os.path.join(TESTS, "out")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.makedirs(OUT, exist_ok=True)
    probes = json.load(open(os.path.join(TESTS, "fixtures", "probes.json"), encoding="utf-8"))
    if isinstance(probes, str):
        probes = json.loads(probes)
    rows = []
    for p in probes:
        path = os.path.join(OUT, p["name"] + ".json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(p["json"])
        m = sv.measure_design(path)
        rows.append({"name": p["name"], "web": p["webVolR"], "cli": m["volume"]})
    base = next(r for r in rows if r["name"] == "P0_base")
    for r in rows:
        r["d_web"] = round(r["web"] - base["web"], 1)
        r["d_cli"] = round(r["cli"] - base["cli"], 1)
        r["gap"] = round(r["web"] - r["cli"], 1)
        print(f"{r['name']:12} web={r['web']:9.1f} cli={r['cli']:9.1f} gap={r['gap']:8.1f}  d_web={r['d_web']:9.1f} d_cli={r['d_cli']:9.1f}")
    with open(os.path.join(OUT, "probe_results.json"), "w") as f:
        json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
